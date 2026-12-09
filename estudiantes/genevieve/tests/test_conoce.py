"""Pruebas de la bienvenida (entrar) y de "Conoce Genevieve" (/conoce).

Comprueban las promesas de esas páginas:
    - quien llega sin contexto lee qué es Genevieve y puede ir a /conoce;
    - entrar y crear cuenta son el mismo paso, y la página lo dice;
    - la invitación al estudio solo aparece con un enlace https:// configurado,
      dice que es opcional y enlaza a la explicación completa en /pagos;
    - la nota en video aparece solo si el archivo existe, y la app no sirve
      ningún otro archivo de la carpeta pública.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_conoce.py
"""

import pytest

from genevieve.web import PUBLIC_MEDIA_DIR, Settings, create_app, settings_from_env

from test_web import BASE, _cliente, _entrar, app  # noqa: F401

FORMULARIO = "https://forms.ejemplo.org/perfil-genevieve"


def _app(tmp_path, **cambios):
    ajustes = Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                       data_root=tmp_path / "cuentas", shared_root=tmp_path / "compartido", **cambios)
    return create_app(ajustes)


# --- Bienvenida en entrar -----------------------------------------------------------


def test_entrar_explica_que_es_y_enlaza_a_conoce(app):
    pagina = _cliente(app).get("/entrar").text
    assert "Te damos la bienvenida" in pagina and "Hecha por una artista e ingeniera" in pagina
    assert "proyecto de investigación" in pagina
    assert 'href="/conoce"' in pagina


def test_entrar_y_crear_cuenta_son_el_mismo_paso(app):
    pagina = _cliente(app).get("/entrar").text
    assert "Entra o crea tu cuenta" in pagina and "tu cuenta se crea al abrirlo" in pagina
    # Un solo formulario de correo: no hay dos caminos que confundan.
    assert pagina.count('action="/entrar/correo"') == 1


def test_sin_formulario_configurado_no_hay_invitacion(app):
    for ruta in ("/entrar", "/conoce"):
        assert "invitacion" not in _cliente(app).get(ruta).text


@pytest.mark.parametrize("ruta", ["/entrar", "/conoce"])
def test_la_invitacion_es_opcional_y_sin_letra_chica(tmp_path, ruta):
    pagina = _cliente(_app(tmp_path, research_form_url=FORMULARIO)).get(ruta).text
    assert f'href="{FORMULARIO}"' in pagina and 'rel="noopener noreferrer"' in pagina
    assert "Opcional" in pagina and 'href="/pagos#primera-generacion"' in pagina


def test_pagos_explica_el_agradecimiento_completo(app):
    pagina = _cliente(app).get("/pagos").text
    assert 'id="primera-generacion"' in pagina
    assert "mientras sea posible sostenerla" in pagina and "no un contrato de servicio permanente" in pagina


@pytest.mark.parametrize("enlace, esperado", [
    (FORMULARIO, FORMULARIO),
    ("http://forms.ejemplo.org/x", ""),        # sin HTTPS, no
    ("javascript:alert(1)", ""),                # nunca código
    ("  https://forms.ejemplo.org/x  ", "https://forms.ejemplo.org/x"),
])
def test_solo_se_acepta_un_enlace_https(enlace, esperado):
    assert settings_from_env({"GENEVIEVE_RESEARCH_FORM_URL": enlace}).research_form_url == esperado


# --- Conoce Genevieve -----------------------------------------------------------------


def test_conoce_es_publica_y_cuenta_que_es_investigacion(app):
    respuesta = _cliente(app).get("/conoce")
    assert respuesta.status_code == 200
    for texto in ("Nota de la creadora", "Qué hace", "Lo que nunca hace", "Un proyecto de investigación"):
        assert texto in respuesta.text
    # Sin cuenta: invita a entrar, y el menú de la app no aparece.
    assert 'href="/entrar"' in respuesta.text and 'href="/trabajos"' not in respuesta.text


def test_conoce_con_sesion_lleva_al_inicio(app):
    cliente = _cliente(app)
    _entrar(cliente)
    pagina = cliente.get("/conoce").text
    assert "Ir a tu inicio" in pagina and 'href="/trabajos"' in pagina


def test_la_firma_sale_de_la_configuracion(tmp_path, app):
    assert "creadora de Genevieve" not in _cliente(app).get("/conoce").text
    pagina = _cliente(_app(tmp_path, creator_name="Ana Pérez")).get("/conoce").text
    assert "Ana Pérez, creadora de Genevieve" in pagina


def test_sin_video_no_hay_reproductor(tmp_path):
    cliente = _cliente(_app(tmp_path))
    assert "<video" not in cliente.get("/conoce").text
    assert cliente.get("/conoce/nota-de-creadora.mp4").status_code == 404


def test_con_video_aparece_y_se_sirve_por_partes(tmp_path):
    publico = tmp_path / "compartido" / PUBLIC_MEDIA_DIR
    publico.mkdir(parents=True)
    (publico / "nota-de-creadora.mp4").write_bytes(b"0123456789" * 100)
    (publico / "nota-de-creadora.vtt").write_text("WEBVTT\n", encoding="utf-8")
    cliente = _cliente(_app(tmp_path))
    pagina = cliente.get("/conoce").text
    assert 'src="/conoce/nota-de-creadora.mp4"' in pagina and "playsinline" in pagina
    assert 'kind="captions"' in pagina and "poster=" not in pagina
    # El iPhone pide el video por partes (Range); sin eso no lo reproduce.
    parte = cliente.get("/conoce/nota-de-creadora.mp4", headers={"range": "bytes=0-9"})
    assert parte.status_code == 206 and parte.content == b"0123456789"
    assert parte.headers["content-type"] == "video/mp4"


@pytest.mark.parametrize("nombre", ["otro.mp4", "..%2F..%2Fsecreto.txt", "nota-de-creadora.mp4.bak", "%2Fetc%2Fpasswd"])
def test_no_se_sirve_ningun_otro_archivo(tmp_path, nombre):
    publico = tmp_path / "compartido" / PUBLIC_MEDIA_DIR
    publico.mkdir(parents=True)
    (publico / "otro.mp4").write_bytes(b"x")
    (tmp_path / "secreto.txt").write_bytes(b"secreto")
    respuesta = _cliente(_app(tmp_path)).get(f"/conoce/{nombre}")
    assert respuesta.status_code == 404 and b"secreto" not in respuesta.content


def test_conoce_explica_por_que_es_diferente_y_quien_la_hace(app):
    pagina = _cliente(app).get("/conoce").text
    assert "Me llamo Genevieve" in pagina and "Por qué es diferente" in pagina
    assert "No crea por ti" in pagina


def test_conoce_no_describe_como_funciona_por_dentro(app):
    """El cómo es la contribución de la tesis: la página pública cuenta el porqué, no el mecanismo."""
    pagina = _cliente(app).get("/conoce").text.lower()
    for detalle in ("harness", "guardrail", "determinist", "capa de verificación", "procedencia", "a/b/c", "mcp", "hermes"):
        assert detalle not in pagina, detalle


def test_construyela_conmigo_usa_el_correo_de_contacto(tmp_path, app):
    assert "mailto:" not in _cliente(app).get("/conoce").text
    pagina = _cliente(_app(tmp_path, privacy_contact="hola@ejemplo.mx")).get("/conoce").text
    assert 'id="conmigo"' in pagina and 'href="mailto:hola@ejemplo.mx"' in pagina
    # La invitación al formulario también lleva a esa sección.
    invitacion = _cliente(_app(tmp_path, research_form_url=FORMULARIO)).get("/entrar").text
    assert 'href="/conoce#conmigo"' in invitacion
