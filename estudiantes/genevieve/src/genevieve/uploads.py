"""Subir material desde el celular o la computadora, con límites (Día 8).

Qué hace:
    Recibe un archivo que llegó por la aplicación web, lo guarda en un
    archivo temporal DENTRO de la carpeta de la artista y lo pasa a
    ingest_media() (Día 1), que comprueba el CONTENIDO (no solo el
    nombre), quita la ubicación GPS y lo añade a su biblioteca.

Protecciones:
    - Tamaño máximo por tipo (foto, video, audio) contado mientras se
      copia: un archivo más grande se corta y se borra al pasar el límite.
    - Cupo de almacenamiento por artista: protege el disco (y el costo)
      del servidor.
    - El nombre del archivo NUNCA se usa como ruta: el temporal recibe un
      nombre aleatorio y solo se conserva la extensión, ya validada.
    - El formato se decide por el contenido: un texto llamado "foto.jpg"
      no pasa, porque Pillow o ffmpeg no lo pueden abrir.
    - El temporal se borra siempre, haya salido bien o mal.

Fotos del iPhone (HEIC):
    Genevieve todavía no las lee. El formulario pide JPEG/PNG en su
    atributo "accept"; en ese caso Safari en iPhone suele convertir la
    foto a JPEG al subirla (hay que confirmarlo en el iPhone de la
    autora). Si aun así llega un HEIC, el mensaje explica qué hacer.

No usa ningún modelo de lenguaje: subir material no gasta tokens.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# io: la imagen reducida en memoria. secrets: nombres aleatorios para los temporales.
import io
import secrets

# Path representa una ruta de archivo.
from pathlib import Path

# BinaryIO: "un archivo abierto en modo binario" (lo que entrega la subida). Callable: "una función".
from typing import BinaryIO, Callable

# Pillow: la miniatura de la biblioteca.
from PIL import Image

from genevieve.media import MediaError, MediaInfo, ingest_media, media_kind
from genevieve.workspace import Workspace

MB = 1024 * 1024

# Tamaño máximo de cada archivo, por tipo.
MAX_FILE_BYTES = {"image": 30 * MB, "video": 500 * MB, "audio": 100 * MB}

# Tamaño máximo de una petición de subida completa (lo comprueba web.py
# antes de leer nada) y número máximo de archivos por subida.
MAX_REQUEST_BYTES = 520 * MB
MAX_FILES_PER_UPLOAD = 10

# Espacio total por artista (originales + copias de trabajo + ediciones).
STORAGE_QUOTA_BYTES = 5 * 1024 * MB

# Lo que el formulario pide al navegador. Al no incluir HEIC, Safari en
# iPhone convierte las fotos a JPEG al subirlas.
ACCEPT = ("image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/x-m4v,"
          "audio/mpeg,audio/mp4,audio/x-m4a,audio/aac,audio/wav")

HEIC_EXTENSIONS = frozenset({".heic", ".heif"})

# Marcas con las que un archivo DECLARA que se generó (o se editó) con IA generativa:
# el "tipo de fuente digital" de IPTC (también va dentro de las credenciales C2PA)
# y los nombres de los generadores que firman sus archivos. Genevieve solo trabaja
# con obra hecha por personas (Paso 27).
# shortcut: solo detecta lo que el archivo declara; sin esas marcas, la defensa es la
# declaración del consentimiento y, más adelante, la aprobación manual de cuentas.
AI_MARKERS = (b"trainedAlgorithmicMedia", b"algorithmicMedia", b"DALL-E", "DALL·E".encode(),
              b"Midjourney", b"Stable Diffusion", b"Adobe Firefly", b"OpenAI Sora")
# Los metadatos van al principio (JPEG, PNG, WEBP) o al final (MP4/MOV): basta mirar ahí.
AI_SCAN_HEAD = 2 * 1024 * 1024
AI_SCAN_TAIL = 1024 * 1024

# Lado mayor de las miniaturas de la biblioteca, en píxeles.
THUMBNAIL_SIDE = 480

# Tamaño de cada bloque al copiar (1 MB).
CHUNK = MB


class UploadError(Exception):
    """El archivo no se acepta: formato, tamaño o cupo."""


def display_name(filename: str | None) -> str:
    """El nombre que se muestra en la biblioteca: sin carpetas y no muy largo."""
    name = Path((filename or "").replace("\\", "/")).name.strip()
    return (name or "archivo")[:120]


def workspace_usage(workspace: Workspace) -> int:
    """Bytes que ocupa hoy la carpeta de la artista."""
    return sum(path.stat().st_size for path in workspace.root.rglob("*") if path.is_file())


def check_name(filename: str | None) -> tuple[str, str, str]:
    """(nombre para mostrar, extensión, tipo) de un archivo, o UploadError si el formato no se acepta.

    Solo mira la extensión: el contenido se comprueba al ingerir. La usan la subida
    normal y la subida directa a S3 (Paso 44), que la llama ANTES de que el archivo viaje.
    """
    name = display_name(filename)
    extension = Path(name).suffix.lower()
    if extension in HEIC_EXTENSIONS:
        raise UploadError(f"{name}: las fotos HEIC todavía no se aceptan. En el iPhone, "
                          "súbela desde Safari o cambia Ajustes → Cámara → Formatos a 'Más compatible'.")
    try:
        kind = media_kind(Path(f"archivo{extension}"))
    except MediaError:
        raise UploadError(f"{name}: formato no aceptado (fotos JPEG/PNG/WEBP, videos MP4/MOV, audio MP3/M4A/WAV)") from None
    return name, extension, kind


def store_upload(workspace: Workspace, filename: str | None, stream: BinaryIO,
                 verify: Callable[[int], None] | None = None) -> MediaInfo:
    """Guarda un archivo subido en la biblioteca de la artista y devuelve su MediaInfo.

    verify: se llama con los bytes copiados, DESPUÉS de copiar y ANTES de revisar e ingerir.
    La subida por S3 (Paso 44) la usa para comprobar las huellas sha256: si lanza
    UploadError, el archivo no entra a la biblioteca.
    """
    name, extension, kind = check_name(filename)
    # Lo que queda libre del cupo. Se cuenta MIENTRAS se copia: un solo
    # archivo grande tampoco puede pasarse del cupo.
    available = STORAGE_QUOTA_BYTES - workspace_usage(workspace)
    full = UploadError("se llenó tu espacio de almacenamiento; borra material que ya no uses")
    if available <= 0:
        raise full

    limit = MAX_FILE_BYTES[kind]
    uploads = workspace.root / "uploads"
    uploads.mkdir(mode=0o700, exist_ok=True)
    # Nombre aleatorio: el nombre que mandó el navegador nunca toca el disco.
    temporary = uploads / f"{secrets.token_hex(8)}{extension}"
    try:
        written = 0
        with temporary.open("wb") as file:
            while chunk := stream.read(CHUNK):
                written += len(chunk)
                if written > limit:
                    raise UploadError(f"{name}: pasa del máximo de {limit // MB} MB para este tipo de archivo")
                if written > available:
                    raise full
                file.write(chunk)
        if written == 0:
            raise UploadError(f"{name}: el archivo está vacío")
        if verify is not None:
            verify(written)
        if declares_ai(temporary):
            raise UploadError(f"{name}: sus datos dicen que se generó o editó con IA. "
                              "Genevieve solo trabaja con obra hecha por personas")
        try:
            return ingest_media(temporary, workspace.media_dir, original_name=name)
        except MediaError as error:
            raise UploadError(f"{name}: no se pudo leer como {kind} ({error})") from None
    finally:
        # missing_ok: si ya no existe (o nunca se creó), no es un error.
        temporary.unlink(missing_ok=True)


def declares_ai(path: Path) -> bool:
    """¿Los metadatos del archivo declaran que se hizo con IA generativa? (ver AI_MARKERS)."""
    size = path.stat().st_size
    with path.open("rb") as file:
        head = file.read(AI_SCAN_HEAD)
        tail = b""
        if size > AI_SCAN_HEAD:
            file.seek(max(AI_SCAN_HEAD, size - AI_SCAN_TAIL))
            tail = file.read()
    return any(marker in head or marker in tail for marker in AI_MARKERS)


def thumbnail_jpeg(info: MediaInfo, media_dir: Path) -> bytes | None:
    """Miniatura JPEG para la biblioteca (foto o portada del video); None para audio."""
    source = info.working_path if info.kind == "image" else info.poster_path
    if info.kind == "audio" or source is None:
        return None
    with Image.open(Path(media_dir) / source) as image:
        small = image.convert("RGB")
        small.thumbnail((THUMBNAIL_SIDE, THUMBNAIL_SIDE))
    buffer = io.BytesIO()
    small.save(buffer, "JPEG", quality=80)
    return buffer.getvalue()
