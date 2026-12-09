"""Ingesta de fotos y videos de la artista (Día 1 del prototipo).

Qué hace este módulo:
    La artista solo sube su material. Genevieve, sin pedirle nada más:
      1. Guarda el ORIGINAL tal cual, byte por byte. Nunca se modifica.
      2. Crea una COPIA DE TRABAJO sin metadatos personales (sobre todo la
         ubicación GPS que guardan los teléfonos). Todas las ediciones del
         Día 2 parten de esta copia, nunca del original.
      3. Mide datos técnicos: tamaño en píxeles, duración, cuadros por
         segundo, si tiene audio y el brillo promedio. También acepta
         pistas de audio (la música propia de la artista).
      4. Para los videos, extrae una PORTADA (un cuadro de la mitad del
         video) que la interfaz y el modelo de visión pueden mostrar.
      5. Lo anota todo en un CATÁLOGO (catalog.json).

Dónde se guarda (dentro de data/private/, fuera de Git):
    data/private/media/
      originals/   MED-xxxx.jpg   el archivo de la artista, sin tocar
      working/     MED-xxxx.jpg   copia sin metadatos (y portada de video)
      catalog.json                qué hay y qué se midió de cada archivo

Herramientas:
    - Pillow (PIL) para las fotos.
    - ffmpeg para los videos. Viene dentro del paquete imageio-ffmpeg,
      así que no hay que instalarlo aparte. Ese paquete no trae ffprobe
      (la herramienta habitual para leer datos de un video), así que los
      datos se leen del texto que imprime `ffmpeg -i archivo`.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hashlib calcula la "huella digital" (hash SHA-256) de un archivo.
import hashlib

# json: leer y escribir el catálogo.
import json

# re: expresiones regulares, para buscar datos en el texto de ffmpeg.
import re

# shutil.copyfile copia un archivo byte por byte.
import shutil

# subprocess ejecuta programas externos (ffmpeg) desde Python.
import subprocess

# dataclass genera constructor y comparación; asdict lo convierte en diccionario;
# replace hace una copia con algún campo cambiado (link_media).
from dataclasses import asdict, dataclass, replace

# Path representa una ruta de archivo.
from pathlib import Path

# imageio_ffmpeg trae un ffmpeg ya compilado y sabe dónde está.
import imageio_ffmpeg

# Pillow: abrir fotos, girarlas según su orientación y medir su brillo.
from PIL import Image, ImageOps, ImageStat

# Carpeta de datos privados de la artista, como ruta absoluta (ver paths.py).
from genevieve.paths import PRIVATE_DIR

# --- 1. Constantes ----------------------------------------------------------

# Extensiones aceptadas (en minúsculas). HEIC (el formato por defecto del
# iPhone) todavía no: Pillow no lo lee sin un complemento extra.
IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".m4v"})
# Pistas de audio: la música propia de la artista (Día 2).
AUDIO_EXTENSIONS = frozenset({".mp3", ".wav", ".m4a", ".aac"})

# Carpeta por defecto de la biblioteca de medios.
DEFAULT_MEDIA_DIR = PRIVATE_DIR / "media"

# Calidad JPEG de la copia de trabajo de las fotos (1 a 95). 95 es casi
# sin pérdida visible: la copia de trabajo no debe empeorar la obra.
WORKING_JPEG_QUALITY = 95

# Número de etiqueta EXIF donde las fotos guardan la ubicación GPS.
EXIF_GPS_TAG = 0x8825


class MediaError(ValueError):
    """Un archivo no se puede ingerir: formato no aceptado, dañado o ilegible."""


# --- 2. Modelo --------------------------------------------------------------


@dataclass(frozen=True)
class MediaInfo:
    """Lo que Genevieve sabe de un archivo de la artista.

    Las rutas son RELATIVAS a la carpeta de medios (p. ej.
    "originals/MED-ab12.jpg"). Así la biblioteca se puede mover de lugar
    sin romper el catálogo.

    Los campos que no aplican valen None: una foto no tiene duración, y
    eso no es lo mismo que una duración de 0 segundos.
    """

    id: str                  # "MED-" + 12 primeros caracteres de la huella.
    kind: str                # "image", "video" o "audio" (igual que Material.kind).
    original_name: str       # Nombre con el que la artista subió el archivo.
    original_path: str       # Copia exacta del original.
    working_path: str        # Copia sin metadatos personales.
    poster_path: str | None  # Portada (solo videos).
    sha256: str              # Huella digital completa del original.
    size_bytes: int          # Tamaño del original.
    width: int | None        # Ancho en píxeles, TAL COMO SE VE (ya girado). None en audio.
    height: int | None       # Alto en píxeles, tal como se ve. None en audio.
    duration_seconds: float | None  # Videos y audio.
    fps: float | None               # Cuadros por segundo (solo videos).
    has_audio: bool | None          # Videos y audio.
    brightness: float | None # Brillo promedio de 0 (negro) a 1 (blanco). None en audio.
    had_location: bool       # ¿El original traía ubicación? (no se copia)
    # Ficha del perfil a la que corresponde este archivo (p. ej. "M-01"),
    # o None si la artista aún no lo ha vinculado. Gracias a este vínculo,
    # los límites del perfil (materiales y tags bloqueados) también
    # protegen las fotos y videos subidos. Va al final y con valor por
    # defecto para que los catálogos del Día 1 y 2 se sigan leyendo.
    material_id: str | None = None

    @property
    def aspect_ratio(self) -> float | None:
        """Proporción ancho / alto. 1080x1350 -> 0.8 (el 4:5 del feed). None en audio."""
        if self.width is None or self.height is None:
            return None
        return self.width / self.height

    @property
    def orientation(self) -> str | None:
        """"vertical", "horizontal" o "cuadrada", tal como se ve. None en audio."""
        if self.width is None or self.height is None:
            return None
        if self.width == self.height:
            return "cuadrada"
        return "vertical" if self.height > self.width else "horizontal"


# --- 3. Herramientas internas -----------------------------------------------


def ffmpeg_exe() -> str:
    """Ruta del programa ffmpeg que trae el paquete imageio-ffmpeg."""
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list[str]) -> subprocess.CompletedProcess:
    """Ejecuta ffmpeg con `args` y lanza MediaError si falla.

    -hide_banner quita el texto de versión; -loglevel error deja solo los
    errores. Los argumentos van en una LISTA (no en un texto) para que un
    nombre de archivo con espacios o símbolos no se interprete como otra
    instrucción.
    """
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *args],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        # Solo las últimas líneas del error: suelen ser las que explican el fallo.
        tail = "\n".join(result.stderr.strip().splitlines()[-3:])
        raise MediaError(f"ffmpeg falló: {tail}")
    return result


def file_sha256(path: Path) -> str:
    """Huella digital SHA-256 del archivo.

    Dos archivos con el mismo contenido tienen la misma huella, aunque se
    llamen distinto. Sirve para no ingerir dos veces el mismo material.
    Se lee en bloques de 1 MB para no cargar un video entero en memoria.
    """
    digest = hashlib.sha256()
    with path.open("rb") as file:
        # iter(función, b"") llama a file.read() hasta que devuelve b"" (fin).
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def image_brightness(image: Image.Image) -> float:
    """Brillo promedio de 0 a 1.

    convert("L") pasa la imagen a escala de grises (luminancia: cuánta luz
    percibe el ojo); ImageStat da el promedio de 0 a 255; se divide entre
    255 para tenerlo de 0 a 1.
    """
    return round(ImageStat.Stat(image.convert("L")).mean[0] / 255, 4)


def _ffmpeg_description(path: Path) -> str:
    """Texto con el que `ffmpeg -i archivo` describe un archivo (ver probe_video).

    `ffmpeg -i archivo` sin salida "falla" a propósito (no sabe qué
    producir), pero antes imprime la descripción en stderr.
    """
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        capture_output=True, text=True,
    )
    return result.stderr


def _parse_duration(text: str) -> float | None:
    """Duración "Duration: HH:MM:SS.cc" -> segundos, o None si no aparece."""
    match = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text)
    if match is None:
        return None
    hours, minutes, seconds = match.groups()
    return round(int(hours) * 3600 + int(minutes) * 60 + float(seconds), 3)


def probe_audio(path: Path) -> dict:
    """Lee la duración de una pista de audio. Lanza MediaError si no tiene audio."""
    text = _ffmpeg_description(path)
    if re.search(r"Stream #\S+.*?: Audio:", text) is None:
        raise MediaError(f"{path.name}: no se encontró una pista de audio")
    return {"duration": _parse_duration(text)}


def probe_video(path: Path) -> dict:
    """Lee los datos técnicos de un video a partir del texto de `ffmpeg -i`.

    `ffmpeg -i archivo` sin salida "falla" a propósito (no sabe qué
    producir), pero antes imprime en stderr la descripción del archivo:

        Duration: 00:00:02.00, start: 0.000000, bitrate: 127 kb/s
        Stream #0:0...: Video: h264 ..., 320x240 [SAR 1:1 DAR 4:3], ..., 25 fps, ...
            displaymatrix: rotation of 90.00 degrees
        Stream #0:1...: Audio: aac ...
        location        : +19.4326-099.1332/

    Devuelve un diccionario con width, height (tal como se ve), duration,
    fps, has_audio y has_location. Lanza MediaError si no es un video.
    """
    text = _ffmpeg_description(path)

    # La primera línea "Video:" es la pista de video principal.
    # (\d+)x(\d+) captura ancho y alto, p. ej. "320x240". Se exige que
    # vaya precedido de ", " para no confundirlo con otros números.
    video = re.search(r"Stream #\S+.*?: Video: .*?, (\d{2,5})x(\d{2,5})", text)
    if video is None:
        raise MediaError(f"{path.name}: no se encontró una pista de video")
    width, height = int(video.group(1)), int(video.group(2))

    # Los teléfonos graban "acostado" y guardan aparte una rotación. Si es
    # de 90 o 270 grados, el video SE VE con ancho y alto intercambiados.
    rotation = re.search(r"rotation of (-?[\d.]+) degrees", text)
    if rotation is not None and round(abs(float(rotation.group(1)))) % 180 == 90:
        width, height = height, width

    duration = _parse_duration(text)

    # Cuadros por segundo, p. ej. "25 fps" o "29.97 fps".
    fps_match = re.search(r"([\d.]+) fps", text)
    fps = float(fps_match.group(1)) if fps_match else None

    return {
        "width": width,
        "height": height,
        "duration": duration,
        "fps": fps,
        "has_audio": re.search(r"Stream #\S+.*?: Audio:", text) is not None,
        # La ubicación aparece como metadato "location" (o "location-eng").
        "has_location": re.search(r"^\s*location(-\w+)?\s*:", text, re.MULTILINE) is not None,
    }


# --- 4. Catálogo ------------------------------------------------------------


def catalog_path(media_dir: Path) -> Path:
    """Ruta del catálogo dentro de la carpeta de medios."""
    return Path(media_dir) / "catalog.json"


def load_catalog(media_dir: str | Path = DEFAULT_MEDIA_DIR) -> tuple[MediaInfo, ...]:
    """Lee el catálogo. Si todavía no existe, devuelve una tupla vacía."""
    path = catalog_path(Path(media_dir))
    if not path.exists():
        return ()
    data = json.loads(path.read_text(encoding="utf-8"))
    # MediaInfo(**item) pasa cada clave del diccionario como argumento con nombre.
    return tuple(MediaInfo(**item) for item in data["media"])


def _save_catalog(media_dir: Path, items: tuple[MediaInfo, ...]) -> None:
    """Guarda el catálogo completo de forma segura.

    Primero se escribe un archivo temporal y luego se REEMPLAZA el
    catálogo de un solo golpe. Si el programa se interrumpe a la mitad, el
    catálogo anterior sigue intacto en lugar de quedar a medio escribir.
    """
    path = catalog_path(media_dir)
    temporary = path.with_suffix(".json.tmp")
    data = {"media": [asdict(item) for item in items]}
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


# --- 5. Ingesta -------------------------------------------------------------


def media_kind(path: Path) -> str:
    """"image" o "video" según la extensión. Lanza MediaError si no se acepta."""
    extension = path.suffix.lower()
    if extension in IMAGE_EXTENSIONS:
        return "image"
    if extension in VIDEO_EXTENSIONS:
        return "video"
    if extension in AUDIO_EXTENSIONS:
        return "audio"
    accepted = ", ".join(sorted(IMAGE_EXTENSIONS | VIDEO_EXTENSIONS | AUDIO_EXTENSIONS))
    hint = " Exporta la foto como JPEG." if extension == ".heic" else ""
    raise MediaError(f"{path.name}: formato '{extension}' no aceptado (se aceptan {accepted}).{hint}")


def ingest_media(
    source: str | Path,
    media_dir: str | Path = DEFAULT_MEDIA_DIR,
    original_name: str | None = None,
    material_id: str | None = None,
) -> MediaInfo:
    """Ingiere una foto o un video y lo añade al catálogo. Devuelve su MediaInfo.

    source: el archivo que subió la artista.
    media_dir: carpeta de la biblioteca (por defecto data/private/media/).
    original_name: nombre que mostrar; por defecto, el del archivo. La
        interfaz lo usa porque guarda las subidas con nombres temporales.
    material_id: ficha del perfil a la que corresponde (p. ej. "M-01"), si
        la artista ya lo sabe al subirlo. Se puede vincular después con
        link_media().

    Si el mismo contenido ya se había ingerido (misma huella), no se
    duplica: se devuelve el MediaInfo que ya estaba en el catálogo.
    """
    source = Path(source)
    media_dir = Path(media_dir)
    kind = media_kind(source)  # Falla aquí si el formato no se acepta.

    # Huella e id. El id depende solo del CONTENIDO: el mismo archivo
    # siempre recibe el mismo id, aunque se suba con otro nombre.
    sha256 = file_sha256(source)
    media_id = f"MED-{sha256[:12]}"
    catalog = load_catalog(media_dir)
    for item in catalog:
        if item.id == media_id:
            return item

    originals = media_dir / "originals"
    working = media_dir / "working"
    originals.mkdir(parents=True, exist_ok=True)
    working.mkdir(parents=True, exist_ok=True)

    extension = source.suffix.lower()
    original_rel = f"originals/{media_id}{extension}"

    if kind == "image":
        fields = _ingest_image(source, media_dir, media_id)
    elif kind == "video":
        fields = _ingest_video(source, media_dir, media_id, extension)
    else:
        fields = _ingest_audio(source, media_dir, media_id, extension)

    # El original se copia AL FINAL: si la foto o el video estaban dañados,
    # el paso anterior ya lanzó MediaError y no queda basura en la biblioteca.
    shutil.copyfile(source, media_dir / original_rel)

    info = MediaInfo(
        id=media_id,
        kind=kind,
        original_name=original_name or source.name,
        original_path=original_rel,
        sha256=sha256,
        size_bytes=source.stat().st_size,
        material_id=material_id,
        **fields,
    )
    _save_catalog(media_dir, catalog + (info,))
    return info


def link_media(media_id: str, material_id: str | None, media_dir: str | Path = DEFAULT_MEDIA_DIR) -> MediaInfo:
    """Vincula un archivo de la biblioteca con su ficha del perfil (o lo desvincula con None).

    No comprueba que la ficha exista en el perfil: el catálogo no conoce el
    perfil. Esa comprobación la hacen los guardrails al revisar una
    propuesta (proposals.py), que bloquean una ficha inexistente.
    Devuelve el MediaInfo actualizado.
    """
    media_dir = Path(media_dir)
    catalog = load_catalog(media_dir)
    for i, item in enumerate(catalog):
        if item.id == media_id:
            # replace(): copia del MediaInfo con solo ese campo cambiado.
            updated = replace(item, material_id=material_id)
            # Se reconstruye la tupla con el elemento cambiado en su lugar.
            _save_catalog(media_dir, catalog[:i] + (updated,) + catalog[i + 1:])
            return updated
    raise MediaError(f"no existe el material {media_id} en la biblioteca")


def _ingest_image(source: Path, media_dir: Path, media_id: str) -> dict:
    """Crea la copia de trabajo de una foto y mide sus datos técnicos."""
    try:
        with Image.open(source) as image:
            # ¿Traía ubicación? get_ifd() devuelve el bloque GPS del EXIF
            # (vacío si no hay). Solo se anota que existía; no se copia.
            had_location = bool(image.getexif().get_ifd(EXIF_GPS_TAG))

            # Los teléfonos guardan la foto "acostada" y anotan en el EXIF
            # cómo girarla. exif_transpose() la gira de verdad, porque la
            # copia de trabajo ya no llevará esa anotación.
            upright = ImageOps.exif_transpose(image)
            # El perfil de color (ICC) SÍ se conserva: sin él, los colores
            # de la obra podrían verse distintos. No contiene datos personales.
            icc_profile = image.info.get("icc_profile")
            rgb = upright.convert("RGB")
    except (OSError, Image.DecompressionBombError) as error:
        raise MediaError(f"{source.name}: no es una imagen legible ({error})") from error

    working_rel = f"working/{media_id}.jpg"
    # Al guardar SIN pasar exif=..., Pillow no escribe ningún metadato EXIF:
    # ni ubicación, ni modelo del teléfono, ni fecha.
    rgb.save(media_dir / working_rel, "JPEG", quality=WORKING_JPEG_QUALITY, icc_profile=icc_profile)

    return {
        "working_path": working_rel,
        "poster_path": None,
        "width": rgb.width,
        "height": rgb.height,
        "duration_seconds": None,
        "fps": None,
        "has_audio": None,
        "brightness": image_brightness(rgb),
        "had_location": had_location,
    }


def _ingest_video(source: Path, media_dir: Path, media_id: str, extension: str) -> dict:
    """Crea la copia de trabajo y la portada de un video, y mide sus datos."""
    probe = probe_video(source)

    # Copia de trabajo: -map_metadata -1 borra los metadatos del archivo
    # (ubicación, fecha, modelo del teléfono). -c copy copia el video y el
    # audio SIN volver a codificarlos: es rápido y no pierde calidad. La
    # rotación del teléfono se conserva, porque no es un metadato personal.
    working_rel = f"working/{media_id}{extension}"
    run_ffmpeg(["-i", str(source), "-map_metadata", "-1", "-c", "copy", str(media_dir / working_rel)])

    # Portada: un cuadro de la mitad del video. -ss (antes de -i) salta a
    # ese segundo; -frames:v 1 guarda un solo cuadro; -q:v 3 es buena
    # calidad JPEG. ffmpeg aplica la rotación sola, así que la portada sale derecha.
    middle = (probe["duration"] or 0) / 2
    poster_rel = f"working/{media_id}_poster.jpg"
    run_ffmpeg([
        "-ss", f"{middle:.3f}", "-i", str(source),
        "-frames:v", "1", "-q:v", "3", str(media_dir / poster_rel),
    ])
    with Image.open(media_dir / poster_rel) as poster:
        brightness = image_brightness(poster)

    return {
        "working_path": working_rel,
        "poster_path": poster_rel,
        "width": probe["width"],
        "height": probe["height"],
        "duration_seconds": probe["duration"],
        "fps": probe["fps"],
        "has_audio": probe["has_audio"],
        "brightness": brightness,
        "had_location": probe["has_location"],
    }


def _ingest_audio(source: Path, media_dir: Path, media_id: str, extension: str) -> dict:
    """Crea la copia de trabajo de una pista de audio (p. ej. música propia).

    Igual que en los videos: -map_metadata -1 quita los metadatos (que en
    un audio pueden incluir nombre, correo o ubicación de grabación) y
    -c copy no vuelve a comprimir el sonido.
    """
    probe = probe_audio(source)
    working_rel = f"working/{media_id}{extension}"
    run_ffmpeg(["-i", str(source), "-map_metadata", "-1", "-vn", "-c", "copy", str(media_dir / working_rel)])
    return {
        "working_path": working_rel,
        "poster_path": None,
        "width": None,
        "height": None,
        "duration_seconds": probe["duration"],
        "fps": None,
        "has_audio": True,
        "brightness": None,
        "had_location": False,
    }


# --- 6. Informe en texto ----------------------------------------------------


def describe_media(info: MediaInfo) -> str:
    """Resumen legible de un archivo, p. ej. para la interfaz o para Hermes."""
    # El vínculo con la ficha del perfil se muestra solo si existe.
    link = f" · ficha {info.material_id}" if info.material_id else ""
    if info.kind == "audio":
        return f"{info.id} · Audio '{info.original_name}' · {info.duration_seconds:g} s{link}"
    kind = "Foto" if info.kind == "image" else "Video"
    parts = [f"{info.id} · {kind} '{info.original_name}' · {info.width}x{info.height} ({info.orientation})"]
    if info.kind == "video":
        audio = "con audio" if info.has_audio else "sin audio"
        parts.append(f"{info.duration_seconds:g} s, {info.fps:g} fps, {audio}")
    parts.append(f"brillo {info.brightness * 100:.0f} %")
    if info.had_location:
        parts.append("traía ubicación GPS (no se copió)")
    return " · ".join(parts) + link
