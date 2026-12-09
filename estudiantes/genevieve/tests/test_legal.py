"""Pruebas de cumplimiento: páginas legales, consentimiento, datos mínimos y terceros.

Cada prueba convierte en código una promesa de las páginas legales, para que
el texto y la app no se contradigan nunca:
    - las páginas legales son públicas y están enlazadas en TODAS las páginas;
    - los datos del negocio salen de la configuración y nunca se inventan;
    - solo existen las tres cookies que lista la política de cookies (por eso
      no hace falta un banner de cookies);
    - la tabla de intentos no guarda la IP en claro;
    - Genevieve solo usa modelos gratuitos con la clave de la artista (sin cargos);
    - no se carga nada de terceros (scripts, estilos, fuentes ni imágenes);
    - toda imagen tiene texto alternativo;
    - no hay reseñas ni testimonios inventados.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_legal.py
"""

# re: buscar etiquetas y atributos en el HTML.
import re
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.orm import Session

from genevieve import auth, key_store, preferences
from genevieve.mailer import OutboxMailer
from genevieve.model_client import OpenAICompatibleClient
from genevieve.web import LEGAL_PAGES, OAUTH_COOKIE, SESSION_COOKIE, Settings, create_app

from test_web import BASE, CLAVE, GoogleFalso, OpenRouterFalso, _cliente, _entrar, app  # noqa: F401

SRC = Path(__file__).resolve().parents[1] / "src" / "genevieve"
RUTAS_LEGALES = [ruta for ruta, _ in LEGAL_PAGES]


# --- Páginas legales ------------------------------------------------------------


@pytest.mark.parametrize("ruta", RUTAS_LEGALES)
def test_cada_pagina_legal_es_publica(app, ruta):
    # Sin sesión: Google, Meta y cualquier persona deben poder leerlas.
    respuesta = _cliente(app).get(ruta)
    assert respuesta.status_code == 200
    # Y enlaza a todas las demás (índice al final).
    for otra in RUTAS_LEGALES:
        assert f'href="{otra}"' in respuesta.text


@pytest.mark.parametrize("ruta", ["/entrar", "/", "/material", "/trabajos", "/perfil", "/ajustes", "/calendario"])
def test_el_pie_enlaza_lo_legal_en_todas_las_paginas(app, ruta):
    cliente = _cliente(app)
    if ruta != "/entrar":
        _entrar(cliente)
    pagina = cliente.get(ruta).text
    pie = re.search(r'<footer class="pie">(.*?)</footer>', pagina, re.S).group(1)
    for legal in RUTAS_LEGALES:
        assert f'href="{legal}"' in pie


def test_sin_datos_del_negocio_se_dice_pendiente(app):
    pagina = _cliente(app).get("/legal").text
    assert "Borrador" in pagina and "[pendiente]" in pagina


def test_con_datos_del_negocio_se_muestran(tmp_path):
    settings = Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                        data_root=tmp_path / "accounts", mailer=OutboxMailer(),
                        privacy_controller="Estudio Ejemplo", privacy_contact="hola@ejemplo.mx",
                        business_address="Calle Falsa 123, CDMX", business_tax_id="XAXX010101000")
    cliente = _cliente(create_app(settings))
    pagina = cliente.get("/legal").text
    for dato in ("Estudio Ejemplo", "hola@ejemplo.mx", "Calle Falsa 123, CDMX", "XAXX010101000"):
        assert dato in pagina
    assert "Borrador" not in pagina and "[pendiente]" not in pagina
    # El mismo contacto aparece donde se pide borrar los datos sin poder entrar.
    assert 'href="mailto:hola@ejemplo.mx"' in cliente.get("/borrar-mis-datos").text


def test_borrar_mis_datos_tiene_los_dos_caminos(app):
    cliente = _cliente(app)
    # Sin sesión: entrar para borrar, o escribir.
    anonima = cliente.get("/borrar-mis-datos").text
    assert "/entrar?next=/cuenta/borrar" in anonima and "Si no puedes entrar" in anonima
    # Con sesión: el botón lleva directo a borrar la cuenta.
    _entrar(cliente)
    assert 'href="/cuenta/borrar"' in cliente.get("/borrar-mis-datos").text
    assert 'href="/cuenta/borrar"' in cliente.get("/").text


# --- Consentimiento ----------------------------------------------------------------


def test_casillas_separadas_y_sin_marcar(app):
    cliente = _cliente(app)
    _entrar(cliente, consentir=False)
    pagina = cliente.get("/consentimiento").text
    casillas = re.findall(r'<input type="checkbox"[^>]*>', pagina)
    nombres = {re.search(r'name="(\w+)"', c).group(1) for c in casillas}
    assert nombres == {"mayor_de_edad", "acepto_terminos", "acepto_aviso", "acepto_modelo", "obra_propia"}
    # Ninguna viene marcada de antemano.
    assert not any("checked" in c for c in casillas)


# --- Datos mínimos y cookies -------------------------------------------------------


def test_la_ip_no_se_guarda_en_claro(app):
    cliente = _cliente(app)
    cliente.post("/entrar/correo", data={"email": "a@ejemplo.mx", "next": "/"})
    with Session(app.state.engine) as sesion:
        claves = sesion.scalars(select(auth.RateEventRecord.key)).all()
    assert claves and all(re.fullmatch(r"(email|ip):[0-9a-f]{64}", clave) for clave in claves)
    assert not any("testclient" in clave or "a@ejemplo.mx" in clave for clave in claves)


def test_solo_las_cookies_de_la_politica(app):
    """Recorre entrar, Google, OpenRouter, ajustes y salir: ninguna cookie fuera de la lista."""
    permitidas = {SESSION_COOKIE, OAUTH_COOKIE, preferences.COOKIE}
    politica = _cliente(app).get("/cookies").text
    assert all(nombre in politica for nombre in permitidas)

    vistas = set()
    cliente = _cliente(app)

    def anotar(respuesta):
        for cabecera in respuesta.headers.get_list("set-cookie"):
            vistas.add(cabecera.split("=", 1)[0])
        return respuesta

    anotar(cliente.get("/entrar"))
    _entrar(cliente)
    for cookie in cliente.cookies.jar:
        vistas.add(cookie.name)
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', cliente.get("/").text).group(1)
    anotar(cliente.post("/ajustes", data={"csrf_token": csrf, "theme": "oscuro", "accent": "rosa", "language": "es"}))
    anotar(cliente.get("/conectar/openrouter"))
    anotar(cliente.get("/entrar/google"))
    anotar(cliente.post("/salir", data={"csrf_token": csrf}))
    assert vistas and vistas <= permitidas, vistas - permitidas


# --- Costos: sin cargos ocultos ---------------------------------------------------


def test_con_la_clave_de_la_artista_solo_modelos_gratuitos(app):
    cliente = _cliente(app)
    _entrar(cliente)
    cliente.get("/conectar/openrouter")
    state = cliente.cookies.get(OAUTH_COOKIE)
    cliente.get(f"/conectar/openrouter/vuelta?state={state}&code=buen-codigo")
    artista = auth.get_session(app.state.engine, cliente.cookies.get(SESSION_COOKIE)).artist_id
    modelo = key_store.model_for(app.state.engine, app.state.settings.master_key, artista)
    # El candado free_only está activo: un modelo de pago ni siquiera se puede configurar.
    assert modelo.free_only and modelo.model.endswith(":free")
    assert all(m.endswith(":free") for m in modelo.fallbacks)
    with pytest.raises(Exception, match="free_only"):
        OpenAICompatibleClient(CLAVE, model="openai/gpt-5")


# --- Terceros, imágenes y reseñas ----------------------------------------------------


def _plantillas():
    return {p.name: p.read_text(encoding="utf-8") for p in (SRC / "templates").glob("*.html")}


def test_nada_se_carga_de_terceros():
    """Ni scripts, ni estilos, ni fuentes, ni imágenes de otros dominios (la CSP también lo impide)."""
    externos = re.compile(r'(?:src|href)="(?:https?:)?//', re.I)
    for nombre, codigo in _plantillas().items():
        recursos = [m for m in re.finditer(r"<(script|link|img|iframe|source|video|audio)\b[^>]*>", codigo)]
        assert not any(externos.search(r.group(0)) for r in recursos), nombre
    css = (SRC / "static" / "app.css").read_text(encoding="utf-8")
    assert "@import" not in css and "url(http" not in css


def test_toda_imagen_tiene_texto_alternativo():
    for nombre, codigo in _plantillas().items():
        for img in re.findall(r"<img\b[^>]*>", codigo):
            assert re.search(r'\balt="', img), f"{nombre}: {img}"


def test_no_hay_resenas_ni_testimonios():
    patron = re.compile(r"testimoni|★|⭐|rating|5 estrellas|reseña de", re.I)
    for nombre, codigo in _plantillas().items():
        if nombre == "licencias.html":
            continue  # Es la página que explica que NO hay reseñas.
        assert not patron.search(codigo), nombre
