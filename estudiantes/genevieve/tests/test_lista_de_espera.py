"""Pruebas de la lista de espera (Paso 31).

Comprueban las promesas:
    - con la lista activa, un correo nuevo NO crea cuenta (ni por enlace ni por Google);
    - a un correo sin cuenta ni lugar aprobado NO se le manda ningún correo (Paso 35),
      con la misma página que ve quien sí tiene cuenta y contando los intentos;
    - quien ya tenía cuenta sigue entrando igual;
    - pedir lugar exige los dos compromisos (artista y obra 100 % humana);
    - la respuesta es la misma exista o no la solicitud (no revela nada);
    - solo la administradora ve el panel; aprobar avisa por correo y abre la puerta;
    - rechazar borra la solicitud; borrar la cuenta borra también su solicitud;
    - en producción la lista está encendida aunque falte la variable.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_lista_de_espera.py
"""

import pytest
from cryptography.fernet import Fernet

from genevieve import auth, waitlist
from genevieve.mailer import OutboxMailer
from genevieve.web import Settings, create_app, settings_from_env

from test_web import BASE, GoogleFalso, OpenRouterFalso, _cliente, _csrf, _entrar, _ir_a_google, _pedir_enlace

ADMIN = "genevieve@ejemplo.mx"
SOLICITUD = {"email": "nueva@ejemplo.mx", "artist_name": "Lía Mar", "discipline": "musica",
             "link": "https://ejemplo.mx/lia", "statement": "Compongo canciones con guitarra y voz desde hace diez años.",
             "es_artista": "1", "obra_humana": "1"}


def _app(tmp_path, activa=True):
    settings = Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                        data_root=tmp_path / "accounts", master_key=Fernet.generate_key().decode(),
                        google=GoogleFalso(), openrouter=OpenRouterFalso(), mailer=OutboxMailer(),
                        waitlist=activa, admin_emails=frozenset({ADMIN}))
    return create_app(settings)


@pytest.fixture
def app(tmp_path):
    """Una app donde la administradora y una artista ya tenían cuenta ANTES de activar la lista."""
    previa = _app(tmp_path, activa=False)
    _entrar(_cliente(previa), ADMIN)
    _entrar(_cliente(previa), "antigua@ejemplo.mx")
    return _app(tmp_path, activa=True)


def _abrir_enlace(cliente, correo):
    token, next = _pedir_enlace(cliente, correo)
    return cliente.post("/entrar/enlace", data={"t": token, "next": next})


def _admin(app):
    cliente = _cliente(app)
    _entrar(cliente, ADMIN)
    return cliente


def _id_pendiente(app, correo="nueva@ejemplo.mx"):
    return next(r.id for r in waitlist.list_requests(app.state.engine) if r.email == correo)


# --- La puerta ------------------------------------------------------------------------------


def test_un_correo_nuevo_no_crea_cuenta(app):
    """Segunda protección: aunque alguien tuviera un enlace (p. ej. pedido antes de activar
    la lista), usarlo no crea la cuenta."""
    cliente = _cliente(app)
    token = auth.request_login_link(app.state.engine, "nueva@ejemplo.mx", "1.2.3.4")
    respuesta = cliente.post("/entrar/enlace", data={"t": token, "next": "/"})
    assert respuesta.status_code == 403 and "Pide tu lugar" in respuesta.text
    assert "set-cookie" not in respuesta.headers
    assert auth._find_identity(app.state.engine, auth.EMAIL, "nueva@ejemplo.mx") is None


def _pedir(cliente, correo):
    return cliente.post("/entrar/correo", data={"email": correo, "next": "/"})


def test_sin_acceso_no_se_manda_ningun_correo(app):
    buzon = app.state.settings.mailer.sent
    cliente = _cliente(app)
    antes = len(buzon)
    sin_acceso = _pedir(cliente, "desconocida@ejemplo.mx")
    assert len(buzon) == antes                                   # nada sale hacia ese buzón
    con_cuenta = _pedir(cliente, "antigua@ejemplo.mx")
    assert len(buzon) == antes + 1 and buzon[-1].to == "antigua@ejemplo.mx"
    # La misma página en los dos casos: nadie puede averiguar quién está registrada.
    assert sin_acceso.status_code == con_cuenta.status_code == 200
    assert sin_acceso.text == con_cuenta.text and "Pide tu lugar" in sin_acceso.text


def test_sin_acceso_los_intentos_se_cuentan_igual(app):
    cliente = _cliente(app)
    respuestas = [_pedir(cliente, "desconocida@ejemplo.mx").status_code for _ in range(auth.LINKS_PER_EMAIL + 1)]
    assert respuestas[:-1] == [200] * auth.LINKS_PER_EMAIL and respuestas[-1] == 429


def test_un_lugar_aprobado_si_recibe_su_enlace(app):
    waitlist.submit(app.state.engine, **{k: v for k, v in SOLICITUD.items() if k not in ("es_artista", "obra_humana")},
                    is_artist=True, human_work=True)
    waitlist.approve(app.state.engine, _id_pendiente(app))
    respuesta = _abrir_enlace(_cliente(app), "nueva@ejemplo.mx")
    assert respuesta.status_code == 303


def test_tampoco_por_google(app):
    cliente = _cliente(app)
    app.state.settings.google.datos = {"sub": "g-nueva", "email": "nueva@ejemplo.mx", "email_verified": True}
    estado = _ir_a_google(cliente)
    respuesta = cliente.get(f"/entrar/google/vuelta?state={estado}&code=buen-codigo")
    assert respuesta.status_code == 403 and "Pide tu lugar" in respuesta.text


def test_quien_ya_tenia_cuenta_entra_igual(app):
    assert _abrir_enlace(_cliente(app), "antigua@ejemplo.mx").status_code == 303


def test_la_pagina_de_entrar_invita_a_la_lista(app, tmp_path):
    texto = _cliente(app).get("/entrar").text
    assert 'href="/lista-de-espera"' in texto and "Entra o crea tu cuenta" not in texto
    abierta = _app(tmp_path / "abierta", activa=False)
    assert "Entra o crea tu cuenta" in _cliente(abierta).get("/entrar").text


# --- Pedir lugar ----------------------------------------------------------------------------


def test_pedir_lugar_exige_los_dos_compromisos(app):
    cliente = _cliente(app)
    for falta in ("es_artista", "obra_humana"):
        datos = {k: v for k, v in SOLICITUD.items() if k != falta}
        respuesta = cliente.post("/lista-de-espera", data=datos)
        assert respuesta.status_code == 400 and "100 % humana" in respuesta.text
    assert waitlist.list_requests(app.state.engine) == ()


@pytest.mark.parametrize("campo,valor", [("link", "http://inseguro.mx"), ("link", "javascript:alert(1)"),
                                         ("discipline", "inventada"), ("statement", "corto"), ("artist_name", " "),
                                         ("email", "no-es-correo")])
def test_datos_invalidos_se_explican_y_conservan_lo_escrito(app, campo, valor):
    respuesta = _cliente(app).post("/lista-de-espera", data={**SOLICITUD, campo: valor})
    assert respuesta.status_code == 400
    # Lo que escribió se conserva para que solo corrija el campo que falló.
    assert "ejemplo.mx/lia" in respuesta.text or campo == "link"
    assert waitlist.list_requests(app.state.engine) == ()


def test_la_respuesta_no_revela_nada(app):
    cliente = _cliente(app)
    primera = cliente.post("/lista-de-espera", data=SOLICITUD).text
    repetida = cliente.post("/lista-de-espera", data={**SOLICITUD, "artist_name": "Lía M."}).text
    de_cuenta = cliente.post("/lista-de-espera", data={**SOLICITUD, "email": "antigua@ejemplo.mx"}).text
    assert primera == repetida == de_cuenta
    # Una sola solicitud por correo; mientras está pendiente se actualiza.
    pendientes = [r for r in waitlist.list_requests(app.state.engine) if r.email == "nueva@ejemplo.mx"]
    assert [r.artist_name for r in pendientes] == ["Lía M."]


def test_limite_de_solicitudes_por_ip(app):
    cliente = _cliente(app)
    for i in range(10):
        cliente.post("/lista-de-espera", data={**SOLICITUD, "email": f"n{i}@ejemplo.mx"})
    assert cliente.post("/lista-de-espera", data=SOLICITUD).status_code == 429


# --- El panel de la creadora ----------------------------------------------------------------


def test_solo_la_administradora_ve_el_panel(app):
    _cliente(app).post("/lista-de-espera", data=SOLICITUD)
    assert _cliente(app).get("/admin/lista-de-espera").status_code == 404           # sin sesión
    otra = _cliente(app)
    _entrar(otra, "antigua@ejemplo.mx")
    assert otra.get("/admin/lista-de-espera").status_code == 404                     # otra artista
    assert otra.post(f"/admin/lista-de-espera/{_id_pendiente(app)}/aprobar",
                     data={"csrf_token": _csrf(otra)}).status_code == 404
    panel = _admin(app).get("/admin/lista-de-espera")
    assert panel.status_code == 200 and "Lía Mar" in panel.text and "Compongo canciones" in panel.text


def test_aprobar_avisa_y_abre_la_puerta(app):
    _cliente(app).post("/lista-de-espera", data=SOLICITUD)
    admin = _admin(app)
    sin_token = admin.post(f"/admin/lista-de-espera/{_id_pendiente(app)}/aprobar")
    assert sin_token.status_code == 403
    assert admin.post(f"/admin/lista-de-espera/{_id_pendiente(app)}/aprobar",
                      data={"csrf_token": _csrf(admin)}).status_code == 303
    aviso = app.state.settings.mailer.sent[-1]
    assert aviso.to == "nueva@ejemplo.mx" and f"{BASE}/entrar" in aviso.body
    assert _abrir_enlace(_cliente(app), "nueva@ejemplo.mx").status_code == 303
    assert "Lía Mar" not in admin.get("/admin/lista-de-espera").text


def test_rechazar_borra_la_solicitud(app):
    _cliente(app).post("/lista-de-espera", data=SOLICITUD)
    admin = _admin(app)
    admin.post(f"/admin/lista-de-espera/{_id_pendiente(app)}/rechazar", data={"csrf_token": _csrf(admin)})
    assert waitlist.list_requests(app.state.engine) == ()
    # Rechazada: ya no le llega ningún enlace.
    antes = len(app.state.settings.mailer.sent)
    assert _pedir(_cliente(app), "nueva@ejemplo.mx").status_code == 200
    assert len(app.state.settings.mailer.sent) == antes


def test_borrar_la_cuenta_borra_su_solicitud(app):
    _cliente(app).post("/lista-de-espera", data=SOLICITUD)
    admin = _admin(app)
    admin.post(f"/admin/lista-de-espera/{_id_pendiente(app)}/aprobar", data={"csrf_token": _csrf(admin)})
    artista = _cliente(app)
    _entrar(artista, "nueva@ejemplo.mx")
    exportado = artista.get("/cuenta/exportar")
    assert exportado.status_code == 200
    artista.post("/cuenta/borrar", data={"csrf_token": _csrf(artista), "confirm": "BORRAR"})
    assert waitlist.list_requests(app.state.engine, waitlist.APPROVED) == ()


# --- Configuración --------------------------------------------------------------------------


def test_en_produccion_esta_encendida_por_omision():
    assert settings_from_env({"GENEVIEVE_ENV": "production"}).waitlist is True
    assert settings_from_env({"GENEVIEVE_ENV": "production", "GENEVIEVE_WAITLIST": "0"}).waitlist is False
    assert settings_from_env({}).waitlist is False
    assert settings_from_env({"GENEVIEVE_ADMIN_EMAILS": " A@Ejemplo.mx , b@ejemplo.mx"}).admin_emails == {
        "a@ejemplo.mx", "b@ejemplo.mx"}
