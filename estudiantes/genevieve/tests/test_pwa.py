"""Pruebas del Día 10: PWA instalable, diseño compatible con la CSP, calendario y propuestas.

Mismo montaje que test_jobs.py: la propuesta se genera con el worker y el
modelo FALSO, así que no se gasta ningún token.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_pwa.py
"""

# io y json: leer íconos y el manifiesto. re: buscar en las páginas.
import io
import json
import re

# date y timedelta: mover "hoy" para el calendario.
from datetime import date, timedelta
from pathlib import Path

# Pillow: comprobar el tamaño de los íconos.
from PIL import Image

from genevieve import calendar_view, web
from genevieve.edits import apply_recipe, plan_edits
from genevieve.media import load_catalog

from test_harness import TEXTO, _camino_feliz
from test_jobs import _pedir, _trabajar, artista  # noqa: F401  (artista es un fixture)
from test_web import _cliente, _entrar, app  # noqa: F401  (app es un fixture)

PLANTILLAS = Path(__file__).resolve().parents[1] / "src" / "genevieve" / "templates"


# --- PWA instalable ---------------------------------------------------------


def test_manifiesto_e_iconos(app):
    cliente = _cliente(app)
    manifiesto = json.loads(cliente.get("/static/manifest.webmanifest").text)
    assert manifiesto["display"] == "standalone" and manifiesto["start_url"] == "/"
    assert manifiesto["lang"] == "es"
    tamaños = {}
    for icono in manifiesto["icons"]:
        respuesta = cliente.get(icono["src"])
        assert respuesta.status_code == 200
        tamaños[icono["sizes"]] = Image.open(io.BytesIO(respuesta.content)).size
    assert tamaños == {"192x192": (192, 192), "512x512": (512, 512)}
    # El ícono del iPhone.
    assert Image.open(io.BytesIO(cliente.get("/static/apple-touch-icon.png").content)).size == (180, 180)


def test_las_fuentes_se_sirven_como_fuentes(app):
    # Paso 37: como application/octet-stream (y con nosniff), Safari podía ignorarlas.
    respuesta = _cliente(app).get("/static/fonts/fraunces-latin-400-normal.woff2")
    assert respuesta.status_code == 200 and respuesta.headers["content-type"] == "font/woff2"


def test_service_worker_en_la_raiz_y_sin_datos_privados(app):
    respuesta = _cliente(app).get("/sw.js")
    assert respuesta.status_code == 200 and "javascript" in respuesta.headers["content-type"]
    assert respuesta.headers["cache-control"] == "no-cache"
    # Primero la red: si fuera "primero la caché", los cambios de diseño no llegarían
    # a quien ya instaló la app (error encontrado al revisar la demo).
    assert "fetch(request).then(function (response)" in respuesta.text
    # Solo guarda archivos públicos: los de /static/ y los colores del tema.
    publicos = re.search(r"PUBLIC_FILES = \[(.*?)\]", respuesta.text).group(1)
    assert all(ruta.startswith('"/static/') or ruta == '"/tema.css"' for ruta in re.findall(r'"[^"]+"', publicos))


def test_paginas_instalables_y_pagina_sin_conexion(app):
    cliente = _cliente(app)
    pagina = cliente.get("/entrar").text
    for pieza in ('rel="manifest"', 'rel="apple-touch-icon"', 'src="/static/app.js"', 'name="viewport"'):
        assert pieza in pagina, pieza
    assert "Sin conexión" in cliente.get("/static/offline.html").text
    # Las cabeceras de seguridad también protegen los archivos estáticos.
    estilos = cliente.get("/static/app.css")
    assert "frame-ancestors 'none'" in estilos.headers["content-security-policy"]
    # Se revalida siempre: un cambio de diseño no se queda atascado en la caché del navegador.
    assert estilos.headers["cache-control"] == "no-cache"


def test_plantillas_compatibles_con_la_csp():
    """La CSP prohíbe scripts y estilos en línea: ninguna plantilla los usa."""
    for plantilla in PLANTILLAS.glob("*.html"):
        # Se quitan los comentarios de Jinja ({# … #}): pueden mencionar "<script>" como ejemplo.
        texto = re.sub(r"\{#.*?#\}", "", plantilla.read_text(encoding="utf-8"), flags=re.S)
        assert not re.search(r"<script(?![^>]*\bsrc=)", texto), plantilla.name
        assert "style=" not in texto and "<style" not in texto, plantilla.name
        assert not re.search(r"\son[a-z]+=", texto), plantilla.name   # onclick=, onload=…


# --- Calendario y propuestas ------------------------------------------------


def _propuesta(app, artista):
    _pedir(artista["cliente"])
    (trabajo,), _ = _trabajar(app, _camino_feliz(artista["media"]))
    return trabajo.proposal_ids[0]


def test_calendario_vacio(artista):
    assert "Todavía no hay propuestas" in artista["cliente"].get("/calendario").text


def test_calendario_y_detalle_de_lo_guardado(app, artista):
    cliente = artista["cliente"]
    propuesta_id = _propuesta(app, artista)
    calendario = cliente.get("/calendario").text
    assert "Miércoles" in calendario and "Foto del feed" in calendario
    assert f"/propuestas/{propuesta_id}" in calendario
    derivada = re.search(r"/editado/(DER-[0-9a-f]{12})/miniatura", calendario).group(1)

    detalle = cliente.get(f"/propuestas/{propuesta_id}").text
    # Lo guardado: el archivo editado, su texto, el pie y el razonamiento.
    assert f'src="/editado/{derivada}"' in detalle and TEXTO in detalle
    assert "nuevo sencillo" in detalle and "El retrato del muelle anuncia el sencillo." in detalle
    # Los límites solo de texto (B-01 y B-03 del perfil sintético) los revisa la artista.
    assert "Revisa tú" in detalle and "No mostrar a mi familia" in detalle and "contenido generado por IA" in detalle


def test_archivo_editado_y_rangos(app, artista):
    cliente = artista["cliente"]
    _propuesta(app, artista)
    (derivada,) = calendar_view.load_derived(artista["carpeta"].media_dir)
    completo = cliente.get(f"/editado/{derivada.id}")
    assert completo.status_code == 200 and completo.headers["content-type"] == "image/jpeg"
    assert completo.headers["cache-control"] == "private, max-age=3600"
    # Respuesta por rangos: lo que Safari en iPhone exige para el video.
    parcial = cliente.get(f"/editado/{derivada.id}", headers={"range": "bytes=0-99"})
    assert parcial.status_code == 206 and len(parcial.content) == 100
    assert cliente.get(f"/editado/{derivada.id}/miniatura").headers["content-type"] == "image/jpeg"


def test_antes_y_despues_de_la_edicion(app, artista):
    # Paso 39: la artista ve su original y lo editado, y una lista de lo que cambió.
    cliente = artista["cliente"]
    propuesta_id = _propuesta(app, artista)
    (derivada,) = calendar_view.load_derived(artista["carpeta"].media_dir)
    detalle = cliente.get(f"/propuestas/{propuesta_id}").text
    assert f'src="/editado/{derivada.id}/antes"' in detalle and f'src="/editado/{derivada.id}/despues"' in detalle
    assert "data-comparar" in detalle and "Qué cambió" in detalle
    for lado in ("antes", "despues"):
        respuesta = cliente.get(f"/editado/{derivada.id}/{lado}")
        assert respuesta.status_code == 200 and respuesta.headers["content-type"] == "image/jpeg"
        assert max(Image.open(io.BytesIO(respuesta.content)).size) <= calendar_view.COMPARE_SIDE
    # El "antes" es el original (otra proporción), no una copia de lo editado.
    antes = Image.open(io.BytesIO(cliente.get(f"/editado/{derivada.id}/antes").content)).size
    despues = Image.open(io.BytesIO(cliente.get(f"/editado/{derivada.id}/despues").content)).size
    assert antes != despues
    # Solo la dueña: sin sesión no hay nada, y otra artista no ve la obra ajena.
    assert _cliente(app).get(f"/editado/{derivada.id}/antes").status_code == 401
    otra = _cliente(app)
    _entrar(otra, "otra@ejemplo.mx")
    assert otra.get(f"/editado/{derivada.id}/antes").status_code == 404


def test_lo_que_cambio_se_dice_en_palabras_sencillas(app, artista):
    _propuesta(app, artista)
    (derivada,) = calendar_view.load_derived(artista["carpeta"].media_dir)
    cambios = calendar_view.edit_changes(derivada)
    assert "Puso texto en pantalla" in [c.text for c in cambios]
    # Paso 41: cada cambio tiene su etiqueta corta (el chip) y un ícono que existe.
    assert all(c.short and c.icon in web.icon_names() for c in cambios)


def test_miniatura_de_un_video_editado(artista):
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    (foto,) = load_catalog(carpeta.media_dir)
    reel = apply_recipe(plan_edits(foto, "reel"), carpeta.media_dir)
    assert reel.recipe.output_kind == "video"
    respuesta = cliente.get(f"/editado/{reel.id}/miniatura")
    assert respuesta.status_code == 200
    assert Image.open(io.BytesIO(respuesta.content)).format == "JPEG"
    # El fotograma se calcula una vez y se guarda junto a la versión editada.
    assert (carpeta.media_dir / "derived" / f"{reel.id}_poster.jpg").exists()


def test_propuesta_con_fecha_pasada(app, artista):
    _propuesta(app, artista)
    dias, pasadas = calendar_view.build_calendar(artista["carpeta"], date.today() + timedelta(days=60))
    assert dias == () and len(pasadas) == 1


def test_otra_artista_no_ve_propuestas_ni_archivos(app, artista):
    propuesta_id = _propuesta(app, artista)
    (derivada,) = calendar_view.load_derived(artista["carpeta"].media_dir)
    otra = _cliente(app)
    _entrar(otra, "b@ejemplo.mx")
    assert otra.get(f"/propuestas/{propuesta_id}").status_code == 404
    assert otra.get(f"/editado/{derivada.id}").status_code == 404
    assert otra.get(f"/editado/{derivada.id}/miniatura").status_code == 404
    assert propuesta_id not in otra.get("/calendario").text
    # Sin sesión, 401; con un id con forma de ruta, 404.
    assert _cliente(app).get(f"/editado/{derivada.id}").status_code == 401
    assert artista["cliente"].get("/editado/..%2F..%2Fg.db").status_code == 404
