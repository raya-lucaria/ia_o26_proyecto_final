"""Pruebas de la ingesta de fotos y videos (src/genevieve/media.py).

Todos los medios son SINTÉTICOS y se generan en cada prueba dentro de
tmp_path (una carpeta temporal de pytest): no se guardan fotos ni videos
en Git y nunca se toca data/private/.
    - Fotos: rectángulos de colores hechos con Pillow, algunas con
      ubicación GPS y orientación EXIF falsas.
    - Videos: la imagen de prueba "testsrc" y un tono de 440 Hz de ffmpeg.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_media.py
"""

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

# Pillow: crear fotos de prueba y comprobar la copia de trabajo.
from PIL import ExifTags, Image

from genevieve.media import (
    EXIF_GPS_TAG,
    MediaError,
    describe_media,
    ingest_media,
    link_media,
    load_catalog,
    probe_video,
    run_ffmpeg,
)

# Coordenadas falsas (Ciudad de México) para simular la foto de un teléfono.
GPS_FALSO = {
    ExifTags.GPS.GPSLatitudeRef: "N",
    ExifTags.GPS.GPSLatitude: (19.0, 26.0, 0.0),
    ExifTags.GPS.GPSLongitudeRef: "W",
    ExifTags.GPS.GPSLongitude: (99.0, 8.0, 0.0),
}


def _foto(path: Path, size=(40, 20), color=(200, 50, 50), gps=False, orientation=None) -> Path:
    """Crea una foto JPEG sintética, opcionalmente con GPS y orientación EXIF."""
    exif = Image.Exif()
    if gps:
        exif[EXIF_GPS_TAG] = GPS_FALSO
    if orientation is not None:
        # 0x0112 es la etiqueta "Orientation". 6 = "gira 90° para verla derecha".
        exif[0x0112] = orientation
    Image.new("RGB", size, color).save(path, "JPEG", exif=exif)
    return path


def _video(path: Path, audio=True, rotation=None, location=False) -> Path:
    """Crea un video MP4 sintético de 2 s y 320x240, a 25 fps.

    rotation: rotación "de teléfono" (p. ej. 90), guardada aparte como hacen
    los teléfonos. location: añade una ubicación falsa en los metadatos.
    """
    args = []
    if rotation is not None:
        # -display_rotation se aplica a la entrada siguiente.
        args += ["-display_rotation", str(rotation)]
    args += ["-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2"]
    if audio:
        args += ["-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:a", "aac", "-shortest"]
    if location:
        args += ["-metadata", "location=+19.4326-099.1332/"]
    run_ffmpeg(args + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)])
    return path


# --- Fotos ------------------------------------------------------------------


def test_foto_original_intacta_y_copia_sin_gps(tmp_path):
    fuente = _foto(tmp_path / "IMG_0001.jpg", gps=True)
    biblioteca = tmp_path / "media"
    info = ingest_media(fuente, biblioteca)

    assert info.kind == "image"
    assert info.original_name == "IMG_0001.jpg"
    assert info.had_location is True
    # El original es una copia EXACTA (byte por byte): conserva incluso el GPS.
    assert (biblioteca / info.original_path).read_bytes() == fuente.read_bytes()
    # La copia de trabajo no lleva ningún metadato EXIF, ni ubicación.
    with Image.open(biblioteca / info.working_path) as copia:
        assert not copia.getexif().get_ifd(EXIF_GPS_TAG)
        assert len(copia.getexif()) == 0


def test_foto_se_gira_segun_su_orientacion(tmp_path):
    # Guardada "acostada" a 40x20 con orientación 6: se ve vertical, 20x40.
    info = ingest_media(_foto(tmp_path / "a.jpg", size=(40, 20), orientation=6), tmp_path / "media")
    assert (info.width, info.height) == (20, 40)
    assert info.orientation == "vertical"
    with Image.open(tmp_path / "media" / info.working_path) as copia:
        assert copia.size == (20, 40)


def test_brillo_de_una_foto(tmp_path):
    blanca = ingest_media(_foto(tmp_path / "b.jpg", color=(255, 255, 255)), tmp_path / "media")
    negra = ingest_media(_foto(tmp_path / "n.jpg", color=(0, 0, 0)), tmp_path / "media")
    assert blanca.brightness == pytest.approx(1.0, abs=0.01)
    assert negra.brightness == pytest.approx(0.0, abs=0.01)


def test_foto_no_tiene_datos_de_video(tmp_path):
    # Faltante no es cero: una foto no tiene duración, ni "0 segundos".
    info = ingest_media(_foto(tmp_path / "c.jpg"), tmp_path / "media")
    assert info.duration_seconds is None
    assert info.fps is None
    assert info.has_audio is None
    assert info.poster_path is None


# --- Videos -----------------------------------------------------------------


def test_video_datos_tecnicos_y_portada(tmp_path):
    biblioteca = tmp_path / "media"
    info = ingest_media(_video(tmp_path / "clip.mp4"), biblioteca)

    assert info.kind == "video"
    assert (info.width, info.height) == (320, 240)
    assert info.duration_seconds == pytest.approx(2.0, abs=0.1)
    assert info.fps == 25
    assert info.has_audio is True
    with Image.open(biblioteca / info.poster_path) as portada:
        assert portada.size == (320, 240)


def test_video_sin_audio(tmp_path):
    info = ingest_media(_video(tmp_path / "mudo.mp4", audio=False), tmp_path / "media")
    assert info.has_audio is False


def test_video_vertical_de_telefono(tmp_path):
    # Grabado a 320x240 con rotación de 90°: se ve vertical, 240x320.
    biblioteca = tmp_path / "media"
    info = ingest_media(_video(tmp_path / "vertical.mp4", rotation=90), biblioteca)
    assert (info.width, info.height) == (240, 320)
    assert info.orientation == "vertical"
    # La portada también sale derecha.
    with Image.open(biblioteca / info.poster_path) as portada:
        assert portada.size == (240, 320)


def test_video_copia_de_trabajo_sin_ubicacion(tmp_path):
    biblioteca = tmp_path / "media"
    fuente = _video(tmp_path / "con_gps.mp4", location=True)
    info = ingest_media(fuente, biblioteca)
    assert info.had_location is True
    assert probe_video(fuente)["has_location"] is True
    assert probe_video(biblioteca / info.working_path)["has_location"] is False
    # El original sigue siendo una copia exacta.
    assert (biblioteca / info.original_path).read_bytes() == fuente.read_bytes()


# --- Catálogo ---------------------------------------------------------------


def test_catalogo_guarda_y_relee(tmp_path):
    biblioteca = tmp_path / "media"
    foto = ingest_media(_foto(tmp_path / "f.jpg"), biblioteca)
    video = ingest_media(_video(tmp_path / "v.mp4"), biblioteca)
    assert load_catalog(biblioteca) == (foto, video)


def test_mismo_contenido_no_se_duplica(tmp_path):
    biblioteca = tmp_path / "media"
    primera = ingest_media(_foto(tmp_path / "uno.jpg"), biblioteca)
    # Mismo contenido con otro nombre: misma huella, mismo id, sin duplicar.
    copia = tmp_path / "otro_nombre.jpg"
    copia.write_bytes((tmp_path / "uno.jpg").read_bytes())
    segunda = ingest_media(copia, biblioteca)
    assert segunda == primera
    assert len(load_catalog(biblioteca)) == 1


def test_catalogo_vacio_si_no_existe(tmp_path):
    assert load_catalog(tmp_path / "no_existe") == ()


# --- Errores ----------------------------------------------------------------


def test_rechaza_formato_no_aceptado(tmp_path):
    archivo = tmp_path / "IMG_0002.HEIC"
    archivo.write_bytes(b"no importa")
    with pytest.raises(MediaError, match="formato '.heic' no aceptado.*Exporta la foto como JPEG"):
        ingest_media(archivo, tmp_path / "media")


def test_rechaza_imagen_danada_sin_dejar_basura(tmp_path):
    archivo = tmp_path / "rota.jpg"
    archivo.write_bytes(b"esto no es una imagen")
    with pytest.raises(MediaError, match="no es una imagen legible"):
        ingest_media(archivo, tmp_path / "media")
    assert load_catalog(tmp_path / "media") == ()
    assert not any((tmp_path / "media" / "originals").iterdir())


# --- Informe ----------------------------------------------------------------


def test_informe_de_un_video(tmp_path):
    info = ingest_media(_video(tmp_path / "clip.mp4", location=True), tmp_path / "media")
    texto = describe_media(info)
    assert texto.startswith(f"{info.id} · Video 'clip.mp4' · 320x240 (horizontal)")
    assert "2 s, 25 fps, con audio" in texto
    assert "traía ubicación GPS (no se copió)" in texto


# --- Audio (Día 2: música propia) -------------------------------------------


def test_pista_de_audio(tmp_path):
    fuente = tmp_path / "mi_cancion.m4a"
    run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=220:duration=3", "-c:a", "aac",
                "-metadata", "artist=Nombre Real", str(fuente)])
    info = ingest_media(fuente, tmp_path / "media")
    assert info.kind == "audio"
    assert info.duration_seconds == pytest.approx(3.0, abs=0.1)
    # Una pista de audio no tiene tamaño ni brillo: None, no 0.
    assert (info.width, info.height, info.brightness, info.orientation) == (None, None, None, None)
    assert describe_media(info) == f"{info.id} · Audio 'mi_cancion.m4a' · {info.duration_seconds:g} s"


# --- Vínculo con la ficha del perfil (Día 4) --------------------------------


def test_vincular_con_la_ficha_del_perfil(tmp_path):
    biblioteca = tmp_path / "media"
    info = ingest_media(_foto(tmp_path / "f.jpg"), biblioteca, material_id="M-01")
    assert info.material_id == "M-01"
    assert describe_media(info).endswith(" · ficha M-01")
    # Se puede cambiar o quitar después, y el catálogo lo guarda.
    assert link_media(info.id, "M-04", biblioteca).material_id == "M-04"
    assert load_catalog(biblioteca)[0].material_id == "M-04"
    assert link_media(info.id, None, biblioteca).material_id is None
    with pytest.raises(MediaError, match="no existe el material MED-000000000000"):
        link_media("MED-000000000000", "M-01", biblioteca)


def test_catalogo_anterior_sin_vinculo_se_sigue_leyendo(tmp_path):
    # Un catálogo del Día 1 o 2 no trae "material_id": vale None.
    import json
    biblioteca = tmp_path / "media"
    ingest_media(_foto(tmp_path / "f.jpg"), biblioteca)
    ruta = biblioteca / "catalog.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    del datos["media"][0]["material_id"]
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert load_catalog(biblioteca)[0].material_id is None
