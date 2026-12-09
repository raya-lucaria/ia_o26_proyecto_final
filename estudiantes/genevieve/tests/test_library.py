"""Pruebas del Día 8: perfil guiado, subida segura, biblioteca y fichas.

Mismo montaje que test_web.py (cliente de pruebas sobre https://testserver,
proveedores falsos). Las fotos y videos se generan en la prueba; nada
sale a internet y no se gasta ningún token.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_library.py
"""

# io: archivos en memoria para subirlos. json: leer el perfil guardado.
import io
import json

# re: sacar el id de la artista de la página de inicio.
import re

import pytest

# Pillow: fotos de prueba.
from PIL import Image

from genevieve import uploads
from genevieve.agent_runner import AgentJob
from genevieve.media import load_catalog, run_ffmpeg
from genevieve.model_client import ModelReply, ScriptedModel, call
from genevieve.workspace import runner_for, workspace_for

# Mismo montaje que las pruebas de la aplicación web.
from test_web import _cliente, _entrar, _csrf, app  # noqa: F401  (app es un fixture)

PERFIL = {"name": "Lía Mar", "description": "Canciones sobre el puerto.", "disciplines": "cantautora, fotografía",
          "themes": "mar, memoria", "languages": "ES", "goal": "Anunciar mi sencillo.",
          "boundary": "No mostrar a mi familia.", "voice": "frases cortas, sin emojis", "visual_style": ""}


def _jpeg(color=(90, 110, 140), size=(1000, 1300)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "JPEG")
    return buffer.getvalue()


@pytest.fixture
def artista(app):
    """Una artista con sesión abierta, su cliente y su carpeta."""
    cliente = _cliente(app)
    _entrar(cliente)
    artist_id = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    return cliente, workspace_for(artist_id, app.state.settings.data_root)


def _crear_perfil(cliente, **cambios):
    datos = {**PERFIL, **cambios, "csrf_token": _csrf(cliente)}
    return cliente.post("/perfil/crear", data=datos)


def _subir(cliente, *archivos):
    """archivos: pares (nombre, bytes)."""
    return cliente.post("/material", data={"csrf_token": _csrf(cliente)},
                        files=[("files", (nombre, contenido)) for nombre, contenido in archivos])


# --- Perfil guiado ----------------------------------------------------------


def test_crear_perfil_minimo(artista):
    cliente, carpeta = artista
    assert "Crear mi perfil" in cliente.get("/perfil").text
    assert _crear_perfil(cliente).status_code == 303
    datos = json.loads(carpeta.profile_path.read_text(encoding="utf-8"))
    assert datos["data_origin"] == "real" and datos["languages"] == ["es"]
    assert datos["goals"] == [{"id": "G-01", "description": "Anunciar mi sencillo."}]
    assert datos["boundaries"][0]["id"] == "B-01" and "visual_style" not in datos
    assert "Lía Mar" in cliente.get("/perfil").text


def test_perfil_invalido_no_se_guarda(artista):
    cliente, carpeta = artista
    respuesta = _crear_perfil(cliente, languages="español")
    assert respuesta.status_code == 400 and "código de idioma" in respuesta.text
    assert not carpeta.has_profile
    # Sin límite no hay perfil: es el guardrail principal.
    assert _crear_perfil(cliente, boundary="  ").status_code == 400 and not carpeta.has_profile


def test_ampliar_el_perfil(artista):
    cliente, carpeta = artista
    _crear_perfil(cliente)
    cliente.post("/perfil/objetivo", data={"csrf_token": _csrf(cliente), "description": "Mostrar el proceso."})
    cliente.post("/perfil/limite", data={"csrf_token": _csrf(cliente), "description": "Nada de mi infancia.",
                                         "blocked_tags": "infancia, Familia"})
    cliente.post("/perfil/proyecto", data={"csrf_token": _csrf(cliente), "title": "Muelle", "kind": "song",
                                           "description": "Sencillo."})
    datos = json.loads(carpeta.profile_path.read_text(encoding="utf-8"))
    assert [g["id"] for g in datos["goals"]] == ["G-01", "G-02"]
    assert datos["boundaries"][1] == {"id": "B-02", "description": "Nada de mi infancia.",
                                      "blocked_tags": ["infancia", "Familia"]}
    assert datos["projects"][0]["id"] == "P-01"
    # Un tipo de proyecto inventado no pasa.
    malo = cliente.post("/perfil/proyecto", data={"csrf_token": _csrf(cliente), "title": "X", "kind": "nft",
                                                  "description": "x"})
    assert malo.status_code == 400


def test_perfil_sin_csrf(artista):
    cliente, carpeta = artista
    assert cliente.post("/perfil/crear", data=PERFIL).status_code == 403 and not carpeta.has_profile


# --- Subida segura ----------------------------------------------------------


def test_subir_una_foto(artista):
    cliente, carpeta = artista
    respuesta = _subir(cliente, ("retrato muelle.jpg", _jpeg()))
    assert respuesta.status_code == 200 and "Listo: retrato muelle.jpg" in respuesta.text
    (item,) = load_catalog(carpeta.media_dir)
    assert item.kind == "image" and item.original_name == "retrato muelle.jpg"
    # El temporal se borró.
    assert list((carpeta.root / "uploads").iterdir()) == []


@pytest.mark.parametrize("nombre, contenido, motivo", [
    ("foto.jpg", b"esto no es una foto", "no se pudo leer como image"),
    ("IMG_0001.HEIC", b"\x00\x00\x00 ftypheic", "HEIC todavía no se aceptan"),
    ("virus.exe", b"MZ", "formato no aceptado"),
    ("vacia.png", b"", "está vacío"),
])
def test_archivos_rechazados(artista, nombre, contenido, motivo):
    cliente, carpeta = artista
    respuesta = _subir(cliente, (nombre, contenido))
    assert respuesta.status_code == 400 and motivo in respuesta.text
    assert load_catalog(carpeta.media_dir) == ()
    assert list((carpeta.root / "uploads").glob("*")) == []


def test_un_archivo_malo_no_frena_a_los_demas(artista):
    cliente, carpeta = artista
    respuesta = _subir(cliente, ("buena.jpg", _jpeg()), ("mala.jpg", b"basura"))
    assert "Listo: buena.jpg" in respuesta.text and "No se guardó: mala.jpg" in respuesta.text
    assert len(load_catalog(carpeta.media_dir)) == 1


def test_el_nombre_no_se_usa_como_ruta(artista):
    cliente, carpeta = artista
    _subir(cliente, ("../../../etc/foto.jpg", _jpeg()))
    (item,) = load_catalog(carpeta.media_dir)
    assert item.original_name == "foto.jpg"
    assert not (carpeta.root.parent.parent / "etc").exists()


def test_limites_de_tamano_y_cupo(artista, monkeypatch):
    cliente, carpeta = artista
    monkeypatch.setitem(uploads.MAX_FILE_BYTES, "image", 1000)
    assert "pasa del máximo" in _subir(cliente, ("grande.jpg", _jpeg())).text
    monkeypatch.setitem(uploads.MAX_FILE_BYTES, "image", 30 * uploads.MB)
    monkeypatch.setattr(uploads, "STORAGE_QUOTA_BYTES", 1)
    assert "se llenó tu espacio" in _subir(cliente, ("foto.jpg", _jpeg())).text
    # La petición entera demasiado grande se rechaza antes de leerla.
    monkeypatch.setattr(uploads, "MAX_REQUEST_BYTES", 1000)
    assert _subir(cliente, ("foto.jpg", _jpeg())).status_code == 413
    assert load_catalog(carpeta.media_dir) == ()


def test_demasiados_archivos(artista):
    cliente, _ = artista
    archivos = [(f"f{i}.jpg", _jpeg((i, i, i))) for i in range(uploads.MAX_FILES_PER_UPLOAD + 1)]
    assert _subir(cliente, *archivos).status_code == 400


def test_subir_sin_csrf(artista):
    cliente, carpeta = artista
    respuesta = cliente.post("/material", files=[("files", ("foto.jpg", _jpeg()))])
    assert respuesta.status_code == 403 and load_catalog(carpeta.media_dir) == ()


def test_subir_un_video_y_su_miniatura(artista, tmp_path):
    cliente, carpeta = artista
    video = tmp_path / "clip.mp4"
    run_ffmpeg(["-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2",
                "-pix_fmt", "yuv420p", str(video)])
    _subir(cliente, ("clip.mp4", video.read_bytes()))
    (item,) = load_catalog(carpeta.media_dir)
    assert item.kind == "video"
    miniatura = cliente.get(f"/material/{item.id}/miniatura")
    assert miniatura.status_code == 200 and miniatura.headers["content-type"] == "image/jpeg"


# --- Fichas y miniaturas ----------------------------------------------------


def test_vincular_a_una_ficha_nueva_y_a_una_existente(artista):
    cliente, carpeta = artista
    _crear_perfil(cliente)
    _subir(cliente, ("a.jpg", _jpeg((10, 10, 10))), ("b.jpg", _jpeg((20, 20, 20))))
    a, b = load_catalog(carpeta.media_dir)
    nueva = cliente.post(f"/material/{a.id}/ficha", data={
        "csrf_token": _csrf(cliente), "mode": "nueva", "title": "Retrato del muelle",
        "description": "Retrato al atardecer.", "provenance": "Foto mía, 2026.", "tags": "retrato, mar"})
    assert nueva.status_code == 303
    datos = json.loads(carpeta.profile_path.read_text(encoding="utf-8"))
    assert datos["materials"][0]["id"] == "M-01" and datos["materials"][0]["kind"] == "image"
    existente = cliente.post(f"/material/{b.id}/ficha", data={
        "csrf_token": _csrf(cliente), "mode": "existente", "material_id": "M-01"})
    assert existente.status_code == 303
    assert [item.material_id for item in load_catalog(carpeta.media_dir)] == ["M-01", "M-01"]
    # Una ficha que no existe no se acepta.
    mala = cliente.post(f"/material/{a.id}/ficha", data={
        "csrf_token": _csrf(cliente), "mode": "existente", "material_id": "M-09"})
    assert mala.status_code == 400 and "No existe la ficha" in mala.text


def test_vincular_sin_perfil(artista):
    cliente, carpeta = artista
    _subir(cliente, ("a.jpg", _jpeg()))
    (item,) = load_catalog(carpeta.media_dir)
    respuesta = cliente.post(f"/material/{item.id}/ficha", data={
        "csrf_token": _csrf(cliente), "mode": "existente", "material_id": "M-01"})
    assert respuesta.status_code == 400 and "primero crea tu perfil" in respuesta.text


def test_una_artista_no_ve_ni_toca_el_material_de_otra(app, artista):
    cliente_a, carpeta_a = artista
    _subir(cliente_a, ("a.jpg", _jpeg()))
    (foto_a,) = load_catalog(carpeta_a.media_dir)
    assert cliente_a.get(f"/material/{foto_a.id}/miniatura").status_code == 200

    cliente_b = _cliente(app)
    _entrar(cliente_b, "b@ejemplo.mx")
    _crear_perfil(cliente_b)
    assert cliente_b.get(f"/material/{foto_a.id}/miniatura").status_code == 404
    assert foto_a.id not in cliente_b.get("/material").text
    vincular = cliente_b.post(f"/material/{foto_a.id}/ficha", data={
        "csrf_token": _csrf(cliente_b), "mode": "nueva", "title": "x", "description": "x", "provenance": "x"})
    assert vincular.status_code == 404
    # Sin sesión, nada; con un id con forma de ruta, nada.
    assert _cliente(app).get(f"/material/{foto_a.id}/miniatura").status_code == 401
    assert cliente_a.get("/material/..%2F..%2Fg.db/miniatura").status_code == 404


def test_lo_subido_llega_al_harness(app, artista):
    """De punta a punta: lo que la artista sube y vincula es lo que ve Genevieve."""
    cliente, carpeta = artista
    _crear_perfil(cliente)
    _subir(cliente, ("muelle.jpg", _jpeg()))
    (item,) = load_catalog(carpeta.media_dir)
    cliente.post(f"/material/{item.id}/ficha", data={
        "csrf_token": _csrf(cliente), "mode": "nueva", "title": "Muelle", "description": "Retrato.",
        "provenance": "Foto mía."})
    modelo = ScriptedModel([ModelReply(None, (call("look_at_media", {"media_id": item.id}),)),
                            ModelReply("La vi.")])
    resultado = runner_for(carpeta, "MX", modelo, app.state.settings.data_root.parent / "shared").run(
        AgentJob("Mira mi foto."))
    assert resultado.failures == 0
    sistema = modelo.seen[0][0]["content"]
    assert "Lía Mar" in sistema and f"{item.id}" in sistema and "ficha M-01" in sistema


# --- Subida desde el iPhone (Paso 26) -------------------------------------------------


def test_una_subida_sin_archivos_da_un_aviso_claro(artista):
    """Así llegaba la subida del iPhone: con el token del formulario pero sin los archivos."""
    cliente, carpeta = artista
    respuesta = cliente.post("/material", data={"csrf_token": _csrf(cliente)})
    assert respuesta.status_code == 400
    assert "No llegó ningún archivo" in respuesta.text and respuesta.headers["content-type"].startswith("text/html")
    assert load_catalog(carpeta.media_dir) == ()


def test_el_service_worker_no_reenvia_formularios():
    """Safari pierde los archivos si el service worker reenvía un POST: solo debe tocar GET."""
    from pathlib import Path
    sw = (Path(__file__).parent.parent / "src" / "genevieve" / "static" / "sw.js").read_text(encoding="utf-8")
    manejador = sw[sw.index('addEventListener("fetch"'):]
    assert manejador.index('request.method !== "GET"') < manejador.index("respondWith")


def test_la_subida_muestra_su_progreso(artista):
    """La biblioteca marca su formulario para la barra de progreso, con los textos ya traducidos."""
    cliente, _ = artista
    pagina = cliente.get("/material").text
    assert "data-subida" in pagina and "data-texto-subiendo=" in pagina and "data-texto-guardando=" in pagina
    from pathlib import Path
    js = (Path(__file__).parent.parent / "src" / "genevieve" / "static" / "app.js").read_text(encoding="utf-8")
    assert 'upload.addEventListener("progress"' in js
