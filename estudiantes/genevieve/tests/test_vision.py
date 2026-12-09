"""Pruebas de la vista previa que ve el modelo (src/genevieve/vision.py).

Medios SINTÉTICOS generados en carpetas temporales de pytest.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_vision.py
"""

# io.BytesIO: abrir con Pillow el JPEG que vive en memoria.
import io

import pytest

# Pillow: crear fotos de prueba y revisar la vista generada.
from PIL import Image

from genevieve.media import MediaError, ingest_media, run_ffmpeg
from genevieve.vision import PREVIEW_MAX_SIDE, frame_times, preview_jpeg


def _abrir(jpeg: bytes) -> Image.Image:
    """Abre en Pillow un JPEG que está en memoria."""
    return Image.open(io.BytesIO(jpeg))


def test_tiempos_de_los_fotogramas_en_el_centro_de_cada_tramo():
    # 8 s en 4 tramos de 2 s: los centros son 1, 3, 5 y 7 s.
    assert frame_times(8.0) == (1.0, 3.0, 5.0, 7.0)
    assert frame_times(2.0) == (0.2, 0.8, 1.2, 1.8)


def test_video_sin_duracion_falla():
    with pytest.raises(MediaError, match="no tiene duración"):
        frame_times(0)


def test_foto_grande_se_reduce_y_sale_sin_metadatos(tmp_path):
    foto = tmp_path / "grande.jpg"
    Image.new("RGB", (3000, 2000), (90, 120, 200)).save(foto, "JPEG")
    info = ingest_media(foto, tmp_path / "media")
    jpeg, nota = preview_jpeg(info, tmp_path / "media")
    with _abrir(jpeg) as vista:
        assert vista.format == "JPEG"
        assert vista.size == (1024, 683)  # Lado mayor 1024, misma proporción.
        assert len(vista.getexif()) == 0
    assert "original 3000x2000, mostrada a 1024x683" in nota


def test_foto_pequena_no_se_agranda(tmp_path):
    foto = tmp_path / "chica.jpg"
    Image.new("RGB", (400, 300), (10, 10, 10)).save(foto, "JPEG")
    info = ingest_media(foto, tmp_path / "media")
    with _abrir(preview_jpeg(info, tmp_path / "media")[0]) as vista:
        assert vista.size == (400, 300)


def test_video_hoja_de_contactos(tmp_path):
    video = tmp_path / "clip.mp4"
    run_ffmpeg(["-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=4",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)])
    info = ingest_media(video, tmp_path / "media")
    jpeg, nota = preview_jpeg(info, tmp_path / "media")
    with _abrir(jpeg) as hoja:
        # 2 columnas de 508 px + 8 de separación = 1024 de ancho.
        assert hoja.width == PREVIEW_MAX_SIDE
        assert hoja.height <= PREVIEW_MAX_SIDE
    assert "4 fotogramas en los segundos 0.5 s, 1.5 s, 2.5 s, 3.5 s" in nota
    assert "trim_start" in nota


def test_video_vertical_cabe_a_lo_alto(tmp_path):
    video = tmp_path / "vertical.mp4"
    run_ffmpeg(["-f", "lavfi", "-i", "testsrc=size=180x320:rate=25:duration=2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)])
    info = ingest_media(video, tmp_path / "media")
    with _abrir(preview_jpeg(info, tmp_path / "media")[0]) as hoja:
        assert hoja.height <= PREVIEW_MAX_SIDE
        assert hoja.width < hoja.height  # Sigue viéndose vertical.


def test_el_audio_no_se_puede_ver(tmp_path):
    pista = tmp_path / "pista.m4a"
    run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=220:duration=1", "-c:a", "aac", str(pista)])
    info = ingest_media(pista, tmp_path / "media")
    with pytest.raises(MediaError, match="solo se pueden ver fotos y videos"):
        preview_jpeg(info, tmp_path / "media")
