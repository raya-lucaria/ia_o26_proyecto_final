"""Lo que el modelo "ve" de un material: la vista previa (Día 4).

Para que Hermes pueda proponer un encuadre, un fragmento de video o un
texto que tenga que ver con la imagen, tiene que VER el material. Este
módulo prepara esa vista:

    - Foto:  la copia de trabajo, reducida a 1024 píxeles por lado como máximo.
    - Video: una "hoja de contactos": una sola imagen con 4 fotogramas
             repartidos a lo largo del video, cada uno con su segundo
             marcado (p. ej. "t = 3.5 s"). Así el modelo puede elegir
             trim_start mirando el contenido, no a ciegas.

Reglas de privacidad:
    1. Siempre se parte de la COPIA DE TRABAJO, que no tiene ubicación GPS
       ni otros metadatos. El original nunca sale de la biblioteca.
    2. La vista se guarda como JPEG nuevo, sin metadatos.
    3. Esta imagen SALE de la computadora: Hermes se la manda al proveedor
       del modelo (OpenRouter). Con datos sintéticos no importa; con
       material real, la artista debe haberlo consentido (ver la bitácora).

Cómo está organizado este archivo:
    1. Constantes.
    2. preview_jpeg(): la vista de un material.
    3. Funciones internas: fotogramas y hoja de contactos.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# io.BytesIO es un "archivo en memoria": Pillow escribe el JPEG ahí y no en disco.
import io

# subprocess: ejecutar ffmpeg para sacar un fotograma como imagen.
import subprocess

# Path representa una ruta de archivo.
from pathlib import Path

# Pillow: abrir, reducir y componer imágenes, y dibujar el texto del segundo.
from PIL import Image, ImageDraw, ImageFont

# Lo que ya existe: el catálogo, ffmpeg y la búsqueda de una fuente con acentos.
from genevieve.edits import find_font
from genevieve.media import DEFAULT_MEDIA_DIR, MediaError, MediaInfo, ffmpeg_exe

# --- 1. Constantes ----------------------------------------------------------

# Lado mayor de la vista, en píxeles. 1024 basta para que el modelo
# entienda la escena y mantiene la imagen ligera (menos datos enviados).
PREVIEW_MAX_SIDE = 1024

# Fotogramas de la hoja de contactos de un video, en una cuadrícula de 2x2.
CONTACT_FRAMES = 4
CONTACT_COLUMNS = 2

# Calidad del JPEG de la vista: suficiente para ver, ligera para enviar.
PREVIEW_JPEG_QUALITY = 85

# Separación (en píxeles) entre fotogramas de la hoja de contactos.
CONTACT_GAP = 8


# --- 2. La vista de un material ---------------------------------------------


def frame_times(duration: float, count: int = CONTACT_FRAMES) -> tuple[float, ...]:
    """Segundos de los fotogramas de la hoja de contactos, repartidos por igual.

    Se toma el CENTRO de cada tramo, no el inicio ni el final: el primer
    y el último cuadro de un video suelen ser negros o estar movidos.
    Ejemplo: 8 s y 4 fotogramas -> tramos de 2 s -> 1, 3, 5 y 7 s.
    """
    if duration <= 0:
        raise MediaError("el video no tiene duración: no se pueden sacar fotogramas")
    step = duration / count
    # round(..., 1): una décima de segundo basta para elegir trim_start.
    return tuple(round(step * (i + 0.5), 1) for i in range(count))


def preview_jpeg(info: MediaInfo, media_dir: str | Path = DEFAULT_MEDIA_DIR) -> tuple[bytes, str]:
    """Devuelve (JPEG de la vista, descripción en texto) de una foto o un video.

    La descripción explica qué es la imagen (p. ej. qué segundo es cada
    fotograma), porque el modelo recibe la imagen y el texto juntos.
    """
    media_dir = Path(media_dir)
    if info.kind == "image":
        with Image.open(media_dir / info.working_path) as photo:
            view = _shrink(photo.convert("RGB"))
        note = (f"Vista de {info.id} (foto, original {info.width}x{info.height}, "
                f"mostrada a {view.width}x{view.height}).")
    elif info.kind == "video":
        times = frame_times(info.duration_seconds or 0)
        frames = [_video_frame(media_dir / info.working_path, t) for t in times]
        view = _contact_sheet(frames, times)
        marks = ", ".join(f"{t:g} s" for t in times)
        note = (f"Hoja de contactos de {info.id} (video de {info.duration_seconds:g} s): "
                f"{len(times)} fotogramas en los segundos {marks}, de izquierda a derecha "
                "y de arriba abajo. Usa esos segundos para elegir trim_start.")
    else:
        raise MediaError(f"{info.id} es '{info.kind}': solo se pueden ver fotos y videos")
    return _to_jpeg(view), note


# --- 3. Funciones internas --------------------------------------------------


def _shrink(image: Image.Image, max_side: int = PREVIEW_MAX_SIDE) -> Image.Image:
    """Reduce la imagen para que su lado mayor no pase de max_side. Nunca la agranda."""
    copy = image.copy()
    # thumbnail() reduce conservando la proporción, y solo si hace falta.
    copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return copy


def _to_jpeg(image: Image.Image) -> bytes:
    """Codifica la imagen como JPEG en memoria. Pillow no copia metadatos si no se le piden."""
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=PREVIEW_JPEG_QUALITY)
    return buffer.getvalue()


def _video_frame(path: Path, seconds: float) -> Image.Image:
    """Saca el fotograma del segundo indicado, ya girado como se ve.

    Se usa subprocess directamente (no run_ffmpeg) porque aquí la imagen
    sale por la SALIDA ESTÁNDAR en bytes ("pipe:1"), sin archivo temporal.
    -ss ANTES de -i salta rápido a ese segundo. ffmpeg gira el fotograma
    según la rotación del teléfono por sí solo.
    """
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", f"{seconds}",
         "-i", str(path), "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "pipe:1"],
        capture_output=True,
    )
    if result.returncode != 0 or not result.stdout:
        raise MediaError(f"no se pudo sacar el fotograma del segundo {seconds:g} de {path.name}")
    with Image.open(io.BytesIO(result.stdout)) as frame:
        return frame.convert("RGB")


def candidate_sheet(info: MediaInfo, media_dir: str | Path, candidates) -> bytes:
    """Un fotograma del centro de cada fragmento candidato, rotulado "C1 · 14.2–19.8 s" (Paso 28)."""
    path = Path(media_dir) / info.working_path
    frames = [_video_frame(path, round(c.start + c.seconds / 2, 2)) for c in candidates]
    labels = [f"{c.id} · {c.start:g}–{c.start + c.seconds:g} s" for c in candidates]
    return _to_jpeg(_contact_sheet(frames, tuple(c.start for c in candidates), labels))


def _contact_sheet(frames: list[Image.Image], times: tuple[float, ...],
                   labels: list[str] | None = None) -> Image.Image:
    """Une los fotogramas en una cuadrícula, cada uno con su segundo marcado.

    Cada celda mide lo mismo; el tamaño total cabe en PREVIEW_MAX_SIDE.
    """
    rows = -(-len(frames) // CONTACT_COLUMNS)  # División redondeando hacia arriba.
    # Tamaño de celda: el de un fotograma reducido para que la hoja quepa.
    ratio = frames[0].width / frames[0].height
    cell_w = (PREVIEW_MAX_SIDE - CONTACT_GAP * (CONTACT_COLUMNS - 1)) // CONTACT_COLUMNS
    cell_h = round(cell_w / ratio)
    # Si los fotogramas son verticales, la hoja crecería demasiado a lo alto: se ajusta.
    total_h = rows * cell_h + CONTACT_GAP * (rows - 1)
    if total_h > PREVIEW_MAX_SIDE:
        cell_h = (PREVIEW_MAX_SIDE - CONTACT_GAP * (rows - 1)) // rows
        cell_w = round(cell_h * ratio)

    sheet_w = CONTACT_COLUMNS * cell_w + CONTACT_GAP * (CONTACT_COLUMNS - 1)
    sheet_h = rows * cell_h + CONTACT_GAP * (rows - 1)
    sheet = Image.new("RGB", (sheet_w, sheet_h), (0, 0, 0))
    font = ImageFont.truetype(find_font("t = 0.5 s"), max(14, cell_h // 12))
    draw = ImageDraw.Draw(sheet)

    for i, (frame, t) in enumerate(zip(frames, times)):
        # divmod(i, columnas) da (fila, columna) de la celda número i.
        row, column = divmod(i, CONTACT_COLUMNS)
        x = column * (cell_w + CONTACT_GAP)
        y = row * (cell_h + CONTACT_GAP)
        sheet.paste(frame.resize((cell_w, cell_h), Image.Resampling.LANCZOS), (x, y))
        # Etiqueta con fondo negro para que se lea sobre cualquier imagen.
        label = labels[i] if labels else f"t = {t:g} s"
        left, top, right, bottom = draw.textbbox((x + 8, y + 8), label, font=font)
        draw.rectangle((left - 4, top - 4, right + 4, bottom + 4), fill=(0, 0, 0))
        draw.text((x + 8, y + 8), label, font=font, fill=(255, 255, 255))
    return sheet
