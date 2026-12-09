"""Pruebas de los idiomas de la app (src/genevieve/i18n.py y locales/).

La más importante es la de COBERTURA: todo texto que la artista puede ver
(plantillas, web.py y las listas de nombres que llegan como datos) debe
existir en cada catálogo, con los mismos marcadores ({name}, {n}…).
Si alguien añade un texto y olvida traducirlo, esta prueba falla.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_i18n.py
"""

# html: leer el texto de una página como lo ve la persona. re: extraer textos.
import html
import re
from pathlib import Path

import pytest

from genevieve import activity, calendar_view, cells, design_tokens, i18n, library, profile_builder, web
from genevieve.agent_runner import AgentJob
from genevieve.harness import GenevieveHarness
from genevieve.mcp_server import create_server
from genevieve.model_client import ModelReply, ScriptedModel
from genevieve.vocabulary import WEEKDAYS_ES

from test_harness import _camino_feliz
from test_jobs import _pedir, _trabajar, artista  # noqa: F401  (artista es un fixture)
from test_web import BASE, _cliente, _csrf, _entrar, app  # noqa: F401  (app es un fixture)

SRC = Path(__file__).resolve().parents[1] / "src" / "genevieve"
OTHER_LANGUAGES = [code for code in i18n.LANGUAGES if code != i18n.DEFAULT_LANGUAGE]


def _textos_de_la_interfaz() -> set[str]:
    """Todos los textos que la artista puede ver, en español (las claves)."""
    textos: set[str] = set()
    for plantilla in (SRC / "templates").glob("*.html"):
        # Sin los comentarios de Jinja ({# … #}), que pueden mencionar t("…") como ejemplo.
        codigo = re.sub(r"\{#.*?#\}", "", plantilla.read_text(encoding="utf-8"), flags=re.S)
        textos |= set(re.findall(r'\bt\("((?:[^"\\]|\\.)*)"', codigo))
        textos |= set(re.findall(r"\bt\('((?:[^'\\]|\\.)*)'", codigo))
    codigo = (SRC / "web.py").read_text(encoding="utf-8")
    for patron in (r'tr\(request, "((?:[^"\\]|\\.)*)"', r'_error\(request, "((?:[^"\\]|\\.)*)"',
                   r'_page\(request, session, "((?:[^"\\]|\\.)*)"'):
        textos |= set(re.findall(patron, codigo))
    # Los nombres que llegan como datos y la plantilla traduce con t(variable).
    textos |= set(WEEKDAYS_ES) | set(calendar_view.FORMAT_NAMES.values()) | set(calendar_view.AUDIO_NAMES.values())
    textos |= set(library.STATE_NAMES.values()) | set(library.KIND_NAMES.values())
    textos |= set(web.JOB_STATUS_NAMES.values()) | set(design_tokens.THEME_NAMES.values())
    textos |= set(design_tokens.ACCENT_NAMES.values()) | set(profile_builder.PROJECT_KINDS)
    textos |= {"baja", "media", "alta"}
    textos |= set(activity.DONE.values()) | set(activity.BLOCKED.values())
    textos |= {nombre for _, nombre in web.LEGAL_PAGES}
    textos |= {"Leyó tu perfil y tu biblioteca", "Intentó algo que no le corresponde y se le negó",
               "Algo no funcionó y lo corrigió o lo dejó"}
    return textos


@pytest.mark.parametrize("idioma", OTHER_LANGUAGES)
def test_ningun_texto_sin_traducir(idioma):
    catalogo = i18n.catalog(idioma)
    faltan = sorted(_textos_de_la_interfaz() - set(catalogo))
    assert not faltan, f"faltan en {idioma}.json: {faltan}"


@pytest.mark.parametrize("idioma", OTHER_LANGUAGES)
def test_mismos_marcadores(idioma):
    for clave, traduccion in i18n.catalog(idioma).items():
        assert set(re.findall(r"{(\w+)}", clave)) == set(re.findall(r"{(\w+)}", traduccion)), clave


def test_traducir():
    assert i18n.translate("en", "Tu biblioteca") == "Your library"
    assert i18n.translate("en", "Hola, {name}", name="Lía") == "Hi, Lía"
    assert i18n.translate("es", "Hola, {name}", name="Lía") == "Hola, Lía"
    # Un texto sin traducción se muestra en español, nunca una clave rara.
    assert i18n.translate("en", "Texto nuevo sin traducir") == "Texto nuevo sin traducir"
    assert i18n.translate("klingon", "Tu biblioteca") == "Tu biblioteca"


@pytest.mark.parametrize("cabecera, idioma", [
    ("en-US,en;q=0.9", "en"), ("es-MX,es;q=0.9,en;q=0.8", "es"), ("fr-FR,en;q=0.5", "en"),
    ("ja-JP", "es"), ("", "es"), (None, "es"),
])
def test_idioma_del_navegador(cabecera, idioma):
    assert i18n.from_accept_language(cabecera) == idioma


# --- En la app --------------------------------------------------------------


def test_sin_sesion_se_usa_el_idioma_del_navegador(app):
    ingles = _cliente(app)
    ingles.headers["accept-language"] = "en-US,en;q=0.9"
    pagina = ingles.get("/entrar").text
    assert '<html lang="en"' in pagina and "Send me a link" in pagina
    assert '<html lang="es"' in _cliente(app).get("/entrar").text


def test_el_correo_llega_en_su_idioma(app):
    ingles = _cliente(app)
    ingles.headers["accept-language"] = "en"
    ingles.post("/entrar/correo", data={"email": "a@ejemplo.mx", "next": "/"})
    correo = app.state.settings.mailer.sent[-1]
    assert correo.subject == "Your link to sign in to Genevieve" and "To sign in, open this link" in correo.body


def test_el_idioma_elegido_sigue_a_la_artista(app):
    cliente = _cliente(app)
    _entrar(cliente)
    respuesta = cliente.post("/ajustes", data={"csrf_token": _csrf(cliente), "theme": "auto",
                                               "accent": "rosa", "language": "en"})
    assert respuesta.status_code == 303
    pagina = cliente.get("/material").text
    assert '<html lang="en"' in pagina and "Your library" in pagina
    # En otro dispositivo (con el navegador en español) entra y la app sigue en inglés.
    otro = _cliente(app)
    otro.headers["accept-language"] = "es-MX"
    _entrar(otro)
    assert "Your library" in otro.get("/material").text
    # Un idioma que no existe no se guarda.
    malo = cliente.post("/ajustes", data={"csrf_token": _csrf(cliente), "theme": "auto", "accent": "rosa",
                                          "language": "xx"})
    assert malo.status_code == 400


def test_errores_fijos_traducidos(app):
    cliente = _cliente(app)
    cliente.headers["accept-language"] = "en"
    _entrar(cliente)
    respuesta = cliente.get("/propuestas/PROP-000000000000")
    # html.unescape: el apóstrofo llega escapado en el HTML (&#39;), como debe ser.
    assert respuesta.status_code == 404 and "That proposal doesn't exist." in html.unescape(respuesta.text)


# --- Genevieve le escribe en su idioma ------------------------------------------


def test_el_harness_pide_escribir_en_el_idioma_de_la_artista(tmp_path):
    modelo = ScriptedModel([ModelReply("ok")])
    GenevieveHarness(create_server(media_dir=tmp_path / "m"), modelo).run(AgentJob("Hola.", language="en"))
    sistema = modelo.seen[0][0]["content"]
    assert "Escríbele a la artista (respuestas, explicaciones, razones) en inglés" in sistema
    assert "los textos para publicar van en los idiomas de su perfil" in sistema.lower()


def test_el_worker_usa_el_idioma_elegido(app, artista):
    cliente = artista["cliente"]
    cliente.post("/ajustes", data={"csrf_token": _csrf(cliente), "theme": "auto", "accent": "rosa", "language": "en"})
    _pedir(cliente)
    (trabajo,), modelos = _trabajar(app, _camino_feliz(artista["media"]))
    assert "en inglés" in modelos[0].seen[0][0]["content"]
    # La página del trabajo, en inglés, con "qué hizo" traducido.
    pagina = cliente.get(f"/trabajos/{trabajo.id}").text
    assert "What Genevieve did" in pagina and "Looked at your material" in pagina and "Wednesday" in pagina


# --- Idioma de publicación: lo decide la artista en cada encargo ---------------


def test_limpiar_idiomas_de_publicacion():
    assert i18n.clean_publish_languages(["es", "es", "en", ""]) == ("es", "en")
    with pytest.raises(ValueError, match="no está disponible"):
        i18n.clean_publish_languages(["klingon"])
    with pytest.raises(ValueError, match="como máximo 3"):
        i18n.clean_publish_languages(["es", "en", "fr", "pt"])
    assert i18n.spanish_list(("pt", "en")) == "portugués e inglés"   # "y" → "e" antes de "i"
    assert i18n.spanish_list(("en", "fr", "it")) == "inglés, francés e italiano"
    assert i18n.spanish_list(("es", "fr")) == "español y francés"


def test_el_formulario_marca_los_idiomas_del_perfil(artista):
    pagina = artista["cliente"].get("/trabajos").text
    # El perfil sintético publica en es y en: salen marcados; el resto, plegado y sin marcar.
    assert 'value="es" checked' in pagina and 'value="en" checked' in pagina
    assert 'value="pt">' in pagina and "Português" in pagina and "日本語" in pagina


def test_pedir_en_otro_idioma(app, artista):
    cliente = artista["cliente"]
    respuesta = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "Un post.",
                                                "publish_languages": ["pt"]})
    assert respuesta.status_code == 303
    job_id = respuesta.headers["location"].rsplit("/", 1)[1]
    from genevieve import cells, jobs
    assert jobs.get_job(cells.cell_for(artista["id"], app.state.settings.data_root).engine, artista["id"], job_id).publish_languages == ("pt",)
    assert "Para publicar en: Português" in cliente.get(f"/trabajos/{job_id}").text


@pytest.mark.parametrize("idiomas, motivo", [
    (["xx"], "Ese idioma de publicación no está disponible."),
    (["es", "en", "fr", "pt"], "Elige como máximo 3 idiomas para una publicación."),
])
def test_idiomas_de_publicacion_invalidos(artista, idiomas, motivo):
    cliente = artista["cliente"]
    respuesta = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "x", "publish_languages": idiomas})
    assert respuesta.status_code == 400 and motivo in html.unescape(respuesta.text)


def test_el_harness_pide_publicar_en_lo_elegido(tmp_path):
    modelo = ScriptedModel([ModelReply("ok")])
    servidor = create_server(media_dir=tmp_path / "m")
    GenevieveHarness(servidor, modelo).run(AgentJob("Hola.", publish_languages=("pt", "en")))
    sistema = modelo.seen[0][0]["content"]
    assert "van en portugués e inglés: lo eligió la artista" in sistema and "Incluye cada idioma" in sistema


def test_idioma_de_la_app_y_de_publicacion_son_independientes(app, artista):
    cliente = artista["cliente"]
    cliente.post("/ajustes", data={"csrf_token": _csrf(cliente), "theme": "auto", "accent": "rosa", "language": "en"})
    cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "Un post.", "publish_languages": ["es"]})
    (_,), modelos = _trabajar(app, [ModelReply("ok")])
    sistema = modelos[0].seen[0][0]["content"]
    # A la artista le escribe en inglés; la publicación va en español.
    assert "Escríbele a la artista (respuestas, explicaciones, razones) en inglés" in sistema
    assert "van en español: lo eligió la artista" in sistema


def test_pedir_cambios_en_otro_idioma(app, artista):
    cliente = artista["cliente"]
    _pedir(cliente)
    (trabajo,), _ = _trabajar(app, _camino_feliz(artista["media"]))
    respuesta = cliente.post(f"/propuestas/{trabajo.proposal_ids[0]}/cambios", data={
        "csrf_token": _csrf(cliente), "changes": "La misma, en francés.", "publish_languages": ["fr"]})
    assert respuesta.status_code == 303
    from genevieve import cells, jobs
    nuevo = jobs.get_job(cells.cell_for(artista["id"], app.state.settings.data_root).engine, artista["id"], respuesta.headers["location"].rsplit("/", 1)[1])
    assert nuevo.publish_languages == ("fr",)
