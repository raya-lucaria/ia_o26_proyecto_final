"""Pruebas de la navegación (menú lateral y "Atrás"), la vuelta de OpenRouter y el pie.

Comprueban lo que pidió Genevieve después de probar la app en su iPhone:
    - un menú claro con todas las secciones, y la actual marcada;
    - un "Atrás" en cada página menos el inicio (la app instalada no tiene botón
      de regresar), que sin historial lleva a la sección anterior lógica;
    - al conectar OpenRouter se vuelve sola al inicio y se confirma (y una vuelta
      sin la sesión que la empezó no guarda nada);
    - el pie de página está centrado (su regla de CSS ya no está rota).

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_navegacion.py
"""

import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from genevieve import key_store
from genevieve.web import back_target

from test_web import BASE, CLAVE, _cliente, _entrar, app, cliente  # noqa: F401

CSS = Path(__file__).parent.parent / "src" / "genevieve" / "static" / "app.css"


# --- Menú y "Atrás" ------------------------------------------------------------------


def test_el_menu_tiene_todas_las_secciones_y_marca_la_actual(cliente):
    _entrar(cliente)
    pagina = cliente.get("/material").text
    for ruta in ("/", "/trabajos", "/material", "/calendario", "/perfil", "/ajustes", "/conoce"):
        assert f'href="{ruta}"' in pagina
    assert re.search(r'href="/material" aria-current="page"', pagina)
    assert "data-menu" in pagina and "<summary>" in pagina


@pytest.mark.parametrize("ruta, destino", [
    ("/", None),
    ("/trabajos", "/"),
    ("/trabajos/JOB-123", "/trabajos"),
    ("/propuestas/PROP-1", "/calendario"),
    ("/material/MED-1/miniatura", "/material"),
    ("/ajustes", "/perfil"),
    ("/privacidad", "/"),
])
def test_atras_lleva_a_la_seccion_anterior(ruta, destino):
    assert back_target(ruta) == destino


def test_atras_aparece_en_las_paginas_pero_no_en_el_inicio(cliente):
    _entrar(cliente)
    assert "data-atras" not in cliente.get("/").text
    assert re.search(r'<a class="atras" href="/" data-atras>', cliente.get("/calendario").text)


# --- Vuelta de OpenRouter ----------------------------------------------------------------


def _empezar(cliente):
    respuesta = cliente.get("/conectar/openrouter")
    callback = parse_qs(urlsplit(respuesta.headers["location"]).query)["callback_url"][0]
    return parse_qs(urlsplit(callback).query)["state"][0]


def test_al_conectar_vuelve_sola_al_inicio_y_lo_confirma(cliente):
    _entrar(cliente)
    estado = _empezar(cliente)
    vuelta = cliente.get(f"/conectar/openrouter/vuelta?state={estado}&code=buen-codigo")
    assert vuelta.status_code == 303 and vuelta.headers["location"] == "/?conectado=openrouter"
    assert "tu OpenRouter quedó conectado" in cliente.get(vuelta.headers["location"]).text


def test_la_vuelta_sin_sesion_no_guarda_la_clave_en_ninguna_cuenta(app):
    """Sin la sesión ni la cookie del inicio, la vuelta no se acepta (protege contra OAuth CSRF:
    nadie puede hacer que la clave de otra persona termine en su cuenta)."""
    desde_la_app = _cliente(app)
    _entrar(desde_la_app)
    estado = _empezar(desde_la_app)
    artista = re.search(r"ART-[0-9a-f]{12}", desde_la_app.get("/").text).group(0)
    vuelta = _cliente(app).get(f"/conectar/openrouter/vuelta?state={estado}&code=buen-codigo")
    assert vuelta.status_code == 303 and vuelta.headers["location"] == "/entrar"
    assert not key_store.has_model_key(app.state.engine, artista)


# --- Pie de página ---------------------------------------------------------------------


def test_el_pie_esta_centrado_y_su_regla_es_valida():
    css = CSS.read_text(encoding="utf-8")
    regla = re.search(r"\n\.pie \{([^}]*)\}", css)
    assert regla and "text-align: center" in regla.group(1)
    # Ninguna declaración suelta antes de la regla (eso la invalidaba entera).
    antes = css[:regla.start()].rstrip()
    assert antes.endswith("*/")
    assert css.count("{") == css.count("}")


# --- Selector de idioma ---------------------------------------------------------------


@pytest.mark.parametrize("ruta", ["/entrar", "/conoce", "/privacidad"])
def test_el_selector_de_idioma_esta_en_todas_las_paginas(app, ruta):
    pagina = _cliente(app).get(ruta).text
    assert 'class="idiomas"' in pagina and 'href="/idioma/en?next=' in pagina and 'href="/idioma/es?next=' in pagina


def test_sin_cuenta_cambia_el_idioma_y_vuelve_a_la_misma_pagina(app):
    cliente = _cliente(app)
    respuesta = cliente.get("/idioma/en?next=/conoce")
    assert respuesta.status_code == 303 and respuesta.headers["location"] == "/conoce"
    pagina = cliente.get("/conoce").text
    assert '<html lang="en"' in pagina and "Meet Genevieve" in pagina
    assert re.search(r'href="/idioma/en\?next=/conoce"[^>]*aria-current="true"', pagina)


def test_con_cuenta_el_idioma_se_guarda_en_sus_preferencias(app):
    from genevieve import preferences
    cliente = _cliente(app)
    _entrar(cliente)
    artista = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    cliente.get("/idioma/en?next=/")
    assert preferences.get_appearance(app.state.engine, artista).language == "en"


@pytest.mark.parametrize("siguiente", ["https://malo.example", "//malo.example"])
def test_el_selector_no_manda_a_otro_sitio(app, siguiente):
    assert _cliente(app).get(f"/idioma/es?next={siguiente}").headers["location"] == "/"


def test_un_idioma_que_no_existe_da_404(app):
    assert _cliente(app).get("/idioma/xx").status_code == 404
