"""Pruebas de la conexión de SOLO LECTURA con Instagram (Paso 42).

No hablan con Meta: usan un Meta falso con la misma forma que MetaGraph. Comprueban:
    - sin configurar, el botón no aparece y la ruta dice que no está disponible;
    - conectar pide sesión, vuelve con state y guarda el token CIFRADO (nunca en la página);
    - al conectar se traen las publicaciones con sus métricas, validadas, como data_origin "real";
    - lo que Meta no da queda "no disponible" (no 0) y las historias no se traen;
    - otra cuenta no puede llevarse la conexión; si la artista no da permiso, no se guarda nada;
    - desconectar borra el acceso, y borrar la cuenta también;
    - la dirección para Meta lleva config_id y nunca el secreto de la app.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_instagram.py
"""

import json
from urllib.parse import parse_qs, urlsplit

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from genevieve import instagram
from genevieve.mailer import OutboxMailer
from genevieve.web import Settings, create_app, settings_from_env

from test_web import BASE, GoogleFalso, OpenRouterFalso, _cliente, _csrf, _entrar

TOKEN = "token-secreto-de-prueba"

PUBLICACIONES = [
    {"id": "1001", "caption": "Nuevo sencillo #Muelle #mar", "media_type": "VIDEO", "media_product_type": "REELS",
     "timestamp": "2026-11-01T20:15:00+0000", "like_count": 120, "comments_count": 8,
     "insights": {"reach": 900, "views": 2400, "saved": 30, "shares": 12}},
    # Una foto sin métricas de alcance: deben quedar "no disponibles", no en 0.
    {"id": "1002", "caption": None, "media_type": "IMAGE", "media_product_type": "FEED",
     "timestamp": "2026-10-28T18:00:00+0000", "like_count": 40, "comments_count": 2, "insights": {}},
    {"id": "1003", "caption": "carrusel", "media_type": "CAROUSEL_ALBUM", "media_product_type": "FEED",
     "timestamp": "2026-10-20T18:00:00+0000", "like_count": 55, "comments_count": 0, "insights": {"reach": 300}},
    # Las historias no se traen.
    {"id": "1004", "media_type": "IMAGE", "media_product_type": "STORY", "timestamp": "2026-11-02T10:00:00+0000"},
]


class MetaFalso:
    """Meta de prueba: da un token, una cuenta y publicaciones fijas."""

    def __init__(self):
        self.codes = []

    def authorization_url(self, redirect_uri, state):
        return instagram.MetaGraph("123", "secreto-app", "cfg-9").authorization_url(redirect_uri, state)

    def exchange_code(self, code, redirect_uri):
        self.codes.append((code, redirect_uri))
        if code != "buen-codigo":
            raise instagram.InstagramError("Meta respondió 400: código inválido")
        return TOKEN

    def find_account(self, token):
        assert token == TOKEN
        return instagram.Account("17841400000000000", "genn.musica")

    def recent_media(self, token, ig_user_id, limit):
        assert token == TOKEN and ig_user_id == "17841400000000000" and limit == instagram.MAX_POSTS
        return json.loads(json.dumps(PUBLICACIONES))


@pytest.fixture
def meta():
    return MetaFalso()


@pytest.fixture
def app(tmp_path, meta):
    return create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                               data_root=tmp_path / "accounts", master_key=Fernet.generate_key().decode(),
                               google=GoogleFalso(), openrouter=OpenRouterFalso(), mailer=OutboxMailer(),
                               instagram=meta))


def _conectar(cliente, code="buen-codigo", extra=""):
    ida = cliente.get("/conectar/instagram")
    assert ida.status_code == 303
    destino = urlsplit(ida.headers["location"])
    query = parse_qs(destino.query)
    assert destino.netloc == "www.facebook.com" and query["redirect_uri"] == [f"{BASE}/conectar/instagram/vuelta"]
    estado = query["state"][0]
    return cliente.get(f"/conectar/instagram/vuelta?state={estado}&code={code}{extra}"), estado


def _publicaciones(app, cliente):
    from genevieve.accounts import active_workspace
    artista = cliente.get("/").text.split("Tu cuenta:")[1].split("<")[0].strip()
    carpeta = active_workspace(app.state.engine, artista, app.state.settings.data_root)[1]
    return json.loads(carpeta.posts_path.read_text(encoding="utf-8")) if carpeta.posts_path.exists() else []


def test_la_direccion_para_meta_lleva_config_y_no_el_secreto():
    url = instagram.MetaGraph("123", "secreto-app", "cfg-9").authorization_url("https://x/vuelta", "st")
    query = parse_qs(urlsplit(url).query)
    assert query["client_id"] == ["123"] and query["config_id"] == ["cfg-9"] and query["state"] == ["st"]
    assert "secreto-app" not in url
    assert "secreto-app" not in repr(instagram.MetaGraph("123", "secreto-app"))


def test_sin_configurar_no_aparece(tmp_path):
    app = create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                              data_root=tmp_path / "accounts", master_key=Fernet.generate_key().decode(),
                              mailer=OutboxMailer()))
    cliente = _cliente(app)
    _entrar(cliente)
    assert "Conectar mi Instagram" not in cliente.get("/").text
    assert cliente.get("/conectar/instagram").status_code == 503


def test_se_configura_desde_env():
    base = {"GENEVIEVE_BASE_URL": BASE}
    assert settings_from_env(base).instagram is None
    con = settings_from_env({**base, "META_APP_ID": "123", "META_APP_SECRET": "s", "META_CONFIG_ID": "cfg"})
    assert isinstance(con.instagram, instagram.MetaGraph) and con.instagram.config_id == "cfg"


def test_conectar_pide_sesion(app):
    assert _cliente(app).get("/conectar/instagram").headers["location"] == "/entrar?next=/conectar/instagram"


def test_conectar_trae_publicaciones_reales_y_guarda_el_token_cifrado(app, meta):
    cliente = _cliente(app)
    _entrar(cliente)
    assert "Conectar mi Instagram" in cliente.get("/").text
    respuesta, _ = _conectar(cliente)
    assert respuesta.headers["location"] == "/?conectado=instagram"
    inicio = cliente.get("/?conectado=instagram").text
    assert "@genn.musica" in inicio and "quedó conectado" in inicio and TOKEN not in inicio
    # El token se guarda cifrado: en la base no aparece en texto.
    with Session(app.state.engine) as session:
        fila = session.query(instagram.InstagramConnectionRecord).one()
        assert TOKEN not in fila.ciphertext and fila.last_import_at is not None
    publicaciones = {p["id"]: p for p in _publicaciones(app, cliente)}
    assert set(publicaciones) == {"IG-1001", "IG-1002", "IG-1003"}          # sin la historia
    reel = publicaciones["IG-1001"]
    assert reel["format"] == "reel" and reel["data_origin"] == "real" and reel["hashtags"] == ["mar", "muelle"]
    assert reel["metrics"]["reach"] == 900 and reel["metrics"]["saves"] == 30 and reel["metrics"]["likes"] == 120
    # Lo que Meta no dio queda fuera ("no disponible"), nunca como 0.
    assert "reach" not in publicaciones["IG-1002"]["metrics"] and publicaciones["IG-1003"]["format"] == "carousel"


def test_actualizar_y_desconectar(app):
    cliente = _cliente(app)
    _entrar(cliente)
    _conectar(cliente)
    actualizar = cliente.post("/instagram/actualizar", data={"csrf_token": _csrf(cliente)})
    assert actualizar.headers["location"] == "/?conectado=instagram-actualizado"
    assert len(_publicaciones(app, cliente)) == 3                             # actualiza, no duplica
    assert cliente.post("/instagram/actualizar", data={"csrf_token": "x"}).status_code == 403
    cliente.post("/desconectar/instagram", data={"csrf_token": _csrf(cliente)})
    assert "Conectar mi Instagram" in cliente.get("/").text
    with Session(app.state.engine) as session:
        assert session.query(instagram.InstagramConnectionRecord).count() == 0


def test_sin_permiso_o_codigo_malo_no_guarda_nada(app):
    cliente = _cliente(app)
    _entrar(cliente)
    negado, _ = _conectar(cliente, code="", extra="&error=access_denied")
    assert negado.status_code == 400 and "no se dio el permiso" in negado.text
    malo, _ = _conectar(cliente, code="codigo-malo")
    assert malo.status_code == 400 and "código inválido" in malo.text
    with Session(app.state.engine) as session:
        assert session.query(instagram.InstagramConnectionRecord).count() == 0


def test_otra_cuenta_no_se_lleva_la_conexion(app):
    artista_a, artista_b = _cliente(app), _cliente(app)
    _entrar(artista_a, "a@ejemplo.mx")
    _entrar(artista_b, "b@ejemplo.mx")
    ida = artista_a.get("/conectar/instagram")
    estado = parse_qs(urlsplit(ida.headers["location"]).query)["state"][0]
    artista_b.cookies.set("__Host-genevieve-oauth", estado, domain="testserver.local")
    vuelta = artista_b.get(f"/conectar/instagram/vuelta?state={estado}&code=buen-codigo")
    assert vuelta.status_code == 403


def test_borrar_la_cuenta_borra_el_acceso(app):
    cliente = _cliente(app)
    _entrar(cliente)
    _conectar(cliente)
    from genevieve import privacy
    from genevieve.accounts import active_workspace
    with Session(app.state.engine) as session:
        artista = session.query(instagram.InstagramConnectionRecord).one().artist_id
    privacy.delete_account(app.state.engine, artista,
                           active_workspace(app.state.engine, artista, app.state.settings.data_root)[1])
    with Session(app.state.engine) as session:
        assert session.query(instagram.InstagramConnectionRecord).count() == 0


class _Respuesta:
    def __init__(self, status, data):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def test_metagraph_lee_metricas_y_no_filtra_el_token(monkeypatch):
    vistos = []

    def falso_get(url, params, timeout):
        vistos.append((url, dict(params)))
        if url.endswith("/me/accounts"):
            return _Respuesta(200, {"data": [{"id": "p1"}, {"id": "p2", "instagram_business_account":
                                                            {"id": "178", "username": "genn"}}]})
        if url.endswith("/178/media"):
            return _Respuesta(200, {"data": [{"id": "m1", "media_type": "VIDEO", "media_product_type": "REELS",
                                              "timestamp": "2026-11-01T20:15:00+0000"}]})
        if url.endswith("/m1/insights"):
            return _Respuesta(200, {"data": [{"name": "reach", "values": [{"value": 77}]},
                                             {"name": "views", "total_value": {"value": 150}}]})
        return _Respuesta(400, {"error": {"message": "Invalid OAuth access token"}})

    monkeypatch.setattr(instagram.httpx, "get", falso_get)
    meta = instagram.MetaGraph("123", "secreto-app", "cfg")
    assert meta.find_account(TOKEN) == instagram.Account("178", "genn")
    (item,) = meta.recent_media(TOKEN, "178", 5)
    assert item["insights"] == {"reach": 77, "views": 150}
    assert all("v24.0" in url for url, _ in vistos)
    with pytest.raises(instagram.InstagramError) as error:
        meta._get("otra/cosa", {"access_token": TOKEN})
    assert TOKEN not in str(error.value) and "Invalid OAuth" in str(error.value)


def test_con_token_de_sistema_encuentra_la_cuenta_autorizada(monkeypatch):
    # La configuración de Meta que se usa da un token de "usuario del sistema": la cuenta
    # se encuentra con debug_token (granular_scopes), sin pasar por las páginas.
    def falso_get(url, params, timeout):
        if url.endswith("/debug_token"):
            assert params["access_token"] == "123|secreto-app" and params["input_token"] == TOKEN
            return _Respuesta(200, {"data": {"granular_scopes": [
                {"scope": "ads_read", "target_ids": ["act_1"]},
                {"scope": "instagram_basic", "target_ids": ["555"]}]}})
        if url.endswith("/555"):
            return _Respuesta(200, {"id": "555", "username": "genn.musica"})
        raise AssertionError(f"no debía llamar a {url}")

    monkeypatch.setattr(instagram.httpx, "get", falso_get)
    assert instagram.MetaGraph("123", "secreto-app").find_account(TOKEN) == instagram.Account("555", "genn.musica")


def test_el_modulo_no_tiene_funciones_para_publicar():
    # Solo lectura: aunque Meta conceda más permisos, aquí no hay forma de publicar ni comentar.
    import inspect
    fuente = inspect.getsource(instagram)
    for prohibido in ("media_publish", "/comments", "/messages"):
        assert prohibido not in fuente
    # El único POST es cambiar el code por el token, en la dirección fija de Meta.
    canje = inspect.getsource(instagram._post_token)
    assert fuente.count("httpx.post") == canje.count("httpx.post") == 1
    assert "httpx.post(IG_TOKEN_URL," in canje
    assert instagram.IG_TOKEN_URL == "https://api.instagram.com/oauth/access_token"


def test_inicio_invita_a_conectar_instagram_a_la_vista(app, meta):
    # Paso 50: antes solo estaba al final, en «Tu cuenta», y la creadora no la encontraba.
    import re
    import shutil
    from genevieve import key_store
    from genevieve.paths import REPO_ROOT
    cliente = _cliente(app)
    _entrar(cliente)
    artista = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    key_store.save_model_key(app.state.engine, app.state.settings.master_key, artista, "sk-or-v1-falsa")
    shutil.copy(REPO_ROOT / "data" / "synthetic" / "artist_profile.json", app.state.settings.data_root / artista)
    inicio = cliente.get("/").text
    assert "instagram-invitacion" in inicio and "Conecta tu Instagram" in inicio
    _conectar(cliente)
    assert "instagram-invitacion" not in cliente.get("/").text   # ya conectado: no se insiste


def test_encuentra_la_cuenta_por_la_pagina_autorizada(monkeypatch):
    # Página dentro de un portafolio de negocio: no sale en me/accounts, pero sí en los
    # target_ids de pages_show_list. Se le pregunta directo a la página.
    def falso_get(url, params, timeout):
        if url.endswith("/debug_token"):
            return _Respuesta(200, {"data": {"granular_scopes": [
                {"scope": "instagram_basic"},
                {"scope": "pages_show_list", "target_ids": ["p9"]}]}})
        if url.endswith("/p9"):
            return _Respuesta(200, {"id": "p9", "instagram_business_account": {"id": "777", "username": "genn"}})
        raise AssertionError(f"no debía llamar a {url}")

    monkeypatch.setattr(instagram.httpx, "get", falso_get)
    assert instagram.MetaGraph("123", "secreto-app").find_account(TOKEN) == instagram.Account("777", "genn")


def test_sin_cuenta_explica_que_revisar_y_registra_sin_token(monkeypatch):
    def falso_get(url, params, timeout):
        if url.endswith("/debug_token"):
            return _Respuesta(200, {"data": {"granular_scopes": [{"scope": "instagram_basic"},
                                                                  {"scope": "pages_show_list"}]}})
        if url.endswith("/me/accounts"):
            return _Respuesta(200, {"data": []})
        if url.startswith("https://graph.instagram.com/"):
            return _Respuesta(400, {"error": {"message": "Invalid OAuth access token"}})
        raise AssertionError(f"no debía llamar a {url}")

    monkeypatch.setattr(instagram.httpx, "get", falso_get)
    registro = []
    monkeypatch.setattr(instagram.log, "warning", lambda msg, *args: registro.append(msg % args))
    with pytest.raises(instagram.InstagramError) as error:
        instagram.MetaGraph("123", "secreto-app").find_account(TOKEN)
    texto = "\n".join(registro)
    assert "marca tu página" in str(error.value)
    assert "pages_show_list" in texto and TOKEN not in texto and "secreto-app" not in texto


# --- Instagram Login (Paso 51): entrar con Instagram, sin Facebook ni página -----------


def test_instagram_login_se_prefiere_si_esta_configurado():
    from genevieve.web import instagram_from_env
    ambos = {"META_APP_ID": "1", "META_APP_SECRET": "s", "INSTAGRAM_APP_ID": "77", "INSTAGRAM_APP_SECRET": "ig-sec"}
    assert isinstance(instagram_from_env(ambos), instagram.InstagramLogin)
    assert isinstance(instagram_from_env({"META_APP_ID": "1", "META_APP_SECRET": "s"}), instagram.MetaGraph)
    assert instagram_from_env({"INSTAGRAM_APP_ID": "77"}) is None
    assert "ig-sec" not in repr(instagram_from_env(ambos))


def test_instagram_login_pide_solo_lectura_en_instagram_com():
    url = instagram.InstagramLogin("77", "ig-sec").authorization_url("https://x/vuelta", "st")
    assert url.startswith("https://www.instagram.com/oauth/authorize?")
    assert "client_id=77" in url and "state=st" in url and "ig-sec" not in url
    assert "scope=instagram_business_basic%2Cinstagram_business_manage_insights" in url
    assert "publish" not in url and "comments" not in url and "messages" not in url


def test_instagram_login_conecta_de_principio_a_fin(monkeypatch):
    llamadas = []

    def falso_post(url, data, timeout):
        llamadas.append(("POST", url))
        assert url == instagram.IG_TOKEN_URL and data["code"] == "abc" and data["grant_type"] == "authorization_code"
        return _Respuesta(200, {"data": [{"access_token": "corto", "user_id": "999",
                                          "permissions": "instagram_business_basic,instagram_business_manage_insights"}]})

    def falso_get(url, params, timeout):
        llamadas.append(("GET", url))
        if url.endswith("/access_token"):
            assert params["grant_type"] == "ig_exchange_token" and params["access_token"] == "corto"
            return _Respuesta(200, {"access_token": "largo", "expires_in": 5184000})
        if url.endswith("/refresh_access_token"):
            return _Respuesta(200, {"access_token": "renovado"})
        if url.endswith("/me"):
            assert params["access_token"] == "largo"
            return _Respuesta(200, {"user_id": "1784", "username": "genns.archive", "account_type": "MEDIA_CREATOR"})
        if url.endswith("/1784/media"):
            return _Respuesta(200, {"data": [{"id": "m1", "media_type": "IMAGE", "media_product_type": "FEED",
                                              "timestamp": "2026-11-01T20:15:00+0000", "like_count": 4}]})
        if url.endswith("/m1/insights"):
            return _Respuesta(200, {"data": [{"name": "reach", "values": [{"value": 30}]}]})
        raise AssertionError(f"no debía llamar a {url}")

    monkeypatch.setattr(instagram.httpx, "post", falso_post)
    monkeypatch.setattr(instagram.httpx, "get", falso_get)
    ig = instagram.InstagramLogin("77", "ig-sec")
    token = ig.exchange_code("abc#_", "https://x/vuelta")
    assert token == "largo"
    assert ig.find_account(token) == instagram.Account("1784", "genns.archive")
    (item,) = ig.recent_media(token, "1784", 5)
    assert item["insights"] == {"reach": 30}
    assert ig.refresh(token) == "renovado"
    assert all(url.startswith(("https://graph.instagram.com/", "https://api.instagram.com/")) for _, url in llamadas)


def test_instagram_login_cuenta_personal_explica_que_hacer(monkeypatch):
    monkeypatch.setattr(instagram.httpx, "get", lambda url, params, timeout: _Respuesta(
        200, {"user_id": "5", "username": "x", "account_type": "PERSONAL"}))
    with pytest.raises(instagram.InstagramError) as error:
        instagram.InstagramLogin("77", "ig-sec").find_account("t")
    assert "profesional" in str(error.value)


def test_instagram_login_sin_permiso_basico_no_conecta(monkeypatch):
    monkeypatch.setattr(instagram.httpx, "post", lambda url, data, timeout: _Respuesta(
        200, {"access_token": "t", "user_id": "5", "permissions": ["instagram_business_manage_insights"]}))
    with pytest.raises(instagram.InstagramError):
        instagram.InstagramLogin("77", "ig-sec").exchange_code("abc", "https://x/vuelta")


def test_error_de_instagram_no_filtra_el_token(monkeypatch):
    monkeypatch.setattr(instagram.httpx, "post", lambda url, data, timeout: _Respuesta(
        400, {"error_type": "OAuthException", "code": 400, "error_message": "Invalid redirect_uri"}))
    with pytest.raises(instagram.InstagramError) as error:
        instagram.InstagramLogin("77", "ig-sec").exchange_code("abc", "https://x/vuelta")
    assert "Invalid redirect_uri" in str(error.value) and "ig-sec" not in str(error.value)


def test_cada_actualizacion_renueva_el_token_cifrado(tmp_path):
    # Con Instagram Login el acceso dura 60 días; cada actualización lo renueva.
    class MetaRenovable(MetaFalso):
        def refresh(self, token):
            return "token-renovado"

        def recent_media(self, token, ig_user_id, limit):
            assert token == "token-renovado"
            return json.loads(json.dumps(PUBLICACIONES))

    app = create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                              data_root=tmp_path / "accounts", master_key=Fernet.generate_key().decode(),
                              google=GoogleFalso(), openrouter=OpenRouterFalso(), mailer=OutboxMailer(),
                              instagram=MetaRenovable()))
    cliente = _cliente(app)
    _entrar(cliente)
    respuesta, _ = _conectar(cliente)
    assert respuesta.headers["location"] == "/?conectado=instagram"
    with Session(app.state.engine) as session:
        (registro,) = session.query(instagram.InstagramConnectionRecord).all()
        assert "token-renovado" not in registro.ciphertext
    _, token = instagram._credentials(app.state.engine, app.state.settings.master_key, registro.artist_id)
    assert token == "token-renovado"


# --- Webhook (Paso 51): Meta lo pide; Genevieve verifica, responde y no guarda nada ----------


def _app_webhook(tmp_path, token="tok-verifica", secretos=("ig-sec",)):
    return create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                               data_root=tmp_path / "accounts", master_key=Fernet.generate_key().decode(),
                               google=GoogleFalso(), openrouter=OpenRouterFalso(), mailer=OutboxMailer(),
                               instagram=MetaFalso(), instagram_webhook_token=token,
                               instagram_webhook_secrets=secretos))


def test_webhook_verifica_solo_con_el_token_correcto(tmp_path):
    cliente = _cliente(_app_webhook(tmp_path))
    bien = cliente.get("/webhooks/instagram?hub.mode=subscribe&hub.verify_token=tok-verifica&hub.challenge=1158201444")
    assert bien.status_code == 200 and bien.text == "1158201444"
    assert cliente.get("/webhooks/instagram?hub.mode=subscribe&hub.verify_token=otro&hub.challenge=1").status_code == 403
    malo = "/webhooks/instagram?hub.mode=subscribe&hub.verify_token=tok-verifica&hub.challenge=<script>"
    assert cliente.get(malo).status_code == 403


def test_webhook_acepta_solo_avisos_firmados_por_meta(tmp_path):
    import hashlib
    import hmac as _hmac
    cliente = _cliente(_app_webhook(tmp_path))
    cuerpo = b'{"object":"instagram","entry":[]}'
    firma = "sha256=" + _hmac.new(b"ig-sec", cuerpo, hashlib.sha256).hexdigest()
    # Sin Origin de Genevieve (viene de Meta): se acepta por la firma, no por el origen.
    ok = cliente.post("/webhooks/instagram", content=cuerpo,
                      headers={"X-Hub-Signature-256": firma, "Content-Type": "application/json"})
    assert ok.status_code == 200
    falsa = cliente.post("/webhooks/instagram", content=cuerpo,
                         headers={"X-Hub-Signature-256": "sha256=" + "0" * 64})
    assert falsa.status_code == 403
    assert cliente.post("/webhooks/instagram", content=cuerpo).status_code == 403


def test_webhook_sin_configurar_no_existe(tmp_path):
    cliente = _cliente(_app_webhook(tmp_path, token="", secretos=()))
    assert cliente.get("/webhooks/instagram?hub.mode=subscribe&hub.verify_token=&hub.challenge=1").status_code == 404
    assert cliente.post("/webhooks/instagram", content=b"{}").status_code == 404


def test_el_webhook_se_configura_desde_env_y_no_va_a_la_celda():
    from genevieve.web import is_cell_path
    con = settings_from_env({"GENEVIEVE_BASE_URL": BASE, "INSTAGRAM_APP_ID": "7", "INSTAGRAM_APP_SECRET": "a",
                             "META_APP_ID": "1", "META_APP_SECRET": "b", "INSTAGRAM_WEBHOOK_VERIFY_TOKEN": "v"})
    assert con.instagram_webhook_token == "v" and con.instagram_webhook_secrets == ("a", "b")
    assert "'a'" not in repr(con) and not is_cell_path("/webhooks/instagram")


def test_plan_b_guarda_el_token_del_panel_cifrado(tmp_path, monkeypatch, capsys):
    from genevieve import instagram_token
    from genevieve.accounts import open_database, register_artist
    key = Fernet.generate_key().decode()
    db = f"sqlite:///{tmp_path / 'g.db'}"
    monkeypatch.setenv("GENEVIEVE_SECRET_KEY", key)
    monkeypatch.setenv("GENEVIEVE_DATABASE_URL", db)
    monkeypatch.setenv("GENEVIEVE_DATA_ROOT", str(tmp_path / "accounts"))
    monkeypatch.setenv("GENEVIEVE_BASE_URL", BASE)
    engine = open_database(db)
    artista = register_artist(engine, "MX", tmp_path / "accounts")[0].id
    monkeypatch.setattr(instagram_token.getpass, "getpass", lambda prompt: "IGAA-token-del-panel")

    def falso_get(url, params, timeout):
        assert params["access_token"] in ("IGAA-token-del-panel", "IGAA-renovado")
        if url.endswith("/me"):
            return _Respuesta(200, {"user_id": "17841434995092116", "username": "genns.archive",
                                    "account_type": "MEDIA_CREATOR"})
        if url.endswith("/refresh_access_token"):
            return _Respuesta(200, {"access_token": "IGAA-renovado"})
        if url.endswith("/media"):
            return _Respuesta(200, {"data": []})
        raise AssertionError(url)

    monkeypatch.setattr(instagram.httpx, "get", falso_get)
    assert instagram_token.main([artista]) == 0
    salida = capsys.readouterr().out
    assert "genns.archive" in salida and "IGAA" not in salida
    _, token = instagram._credentials(engine, key, artista)
    assert token == "IGAA-renovado"


def test_unified_login_con_token_de_instagram_lee_en_graph_instagram(monkeypatch):
    # Configuración "Instagram Login Compatible": la artista entra con Instagram y Meta da
    # un token "IG…" aunque el diálogo sea de facebook.com. Sin página de Facebook.
    vistos = []

    def falso_get(url, params, timeout):
        vistos.append(url)
        if url.endswith("/v24.0/oauth/access_token"):
            return _Respuesta(200, {"access_token": "IGAAcorto"})
        if url == "https://graph.instagram.com/access_token":
            assert params["grant_type"] == "ig_exchange_token" and params["client_secret"] == "secreto-app"
            return _Respuesta(200, {"access_token": "IGAAlargo"})
        if url.endswith("graph.instagram.com/v24.0/me"):
            return _Respuesta(200, {"user_id": "17841434995092116", "username": "genns.archive",
                                    "account_type": "MEDIA_CREATOR"})
        if url.endswith("graph.instagram.com/v24.0/17841434995092116/media"):
            return _Respuesta(200, {"data": []})
        if url.endswith("/refresh_access_token"):
            return _Respuesta(200, {"access_token": "IGAArenovado"})
        raise AssertionError(f"no debía llamar a {url}")

    monkeypatch.setattr(instagram.httpx, "get", falso_get)
    meta = instagram.MetaGraph("1802013171102211", "secreto-app", "1611059480208303")
    token = meta.exchange_code("abc", "https://x/vuelta")
    assert token == "IGAAlargo"
    assert meta.find_account(token) == instagram.Account("17841434995092116", "genns.archive")
    assert meta.recent_media(token, "17841434995092116", 5) == []
    assert meta.refresh(token) == "IGAArenovado" and meta.refresh("EAAfacebook") == "EAAfacebook"
    assert not any("debug_token" in url or "me/accounts" in url for url in vistos)
