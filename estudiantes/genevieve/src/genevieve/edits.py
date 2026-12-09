"""Ediciones automáticas del material para Instagram (Día 2 del prototipo).

Qué hace este módulo:
    A partir de la COPIA DE TRABAJO que creó media.py (nunca del original),
    produce una versión lista para Instagram: con la proporción y el
    tamaño del formato, la duración recortada, el audio normalizado, el
    brillo corregido con un tope y un texto sobre la imagen.

    Cada versión editada va acompañada de su RECETA (EditRecipe): qué se
    hizo, con qué valores y qué se decidió NO hacer y por qué. La receta
    hace que cada edición sea:
      - Trazable: la artista ve exactamente qué cambió la máquina en su obra.
      - Reversible: cada operación tiene su interruptor (`disabled`).
      - Reproducible: la misma receta sobre el mismo original da la misma
        versión, con el mismo id. No se duplica.

Dos pasos separados, a propósito:
    1. plan_edits()   DECIDE los valores y devuelve la receta (sin tocar archivos).
    2. apply_recipe() EJECUTA la receta y guarda la versión editada.
    Así la receta se puede revisar, cambiar (el Día 4 la ajustará el LLM:
    encuadre, recorte, texto, audio) o apagar antes de gastar tiempo en
    codificar video.

Dónde se guarda (dentro de data/private/media/, fuera de Git):
    derived/DER-xxxx.jpg | .mp4   la versión editada
    derived/DER-xxxx.json         su receta
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hashlib: la huella (SHA-256) de la receta, para darle un id.
import hashlib

# json: guardar y leer las recetas.
import json

# math.log: el cálculo de la corrección de brillo (ver _plan_tone).
import math

# tempfile: carpeta temporal para la capa de texto de los videos.
import tempfile

# dataclass: clases de datos; asdict: convertirlas en diccionario;
# replace: copia de una clase de datos con algunos campos cambiados.
from dataclasses import asdict, dataclass, replace

# Path representa una ruta de archivo.
from pathlib import Path

# Pillow: editar fotos (girar, recortar, difuminar, dibujar texto).
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

# De la ingesta (Día 1): qué se sabe de cada archivo y cómo ejecutar ffmpeg.
from genevieve.color_grade import Grade, Look, StyleTarget, plan_grade
from genevieve.subtitles import Caption
from genevieve.media import (
    DEFAULT_MEDIA_DIR,
    MediaInfo,
    WORKING_JPEG_QUALITY,
    run_ffmpeg,
)

# --- 1. Constantes ----------------------------------------------------------

# Tamaño final de cada formato (ancho, alto), en píxeles.
#   Feed y carrusel: 4:5 vertical (1080x1350), el que más espacio ocupa.
#   Reel e historia: 9:16 (1080x1920), pantalla completa del teléfono.
FORMAT_SIZES: dict[str, tuple[int, int]] = {
    "image": (1080, 1350),
    "carousel": (1080, 1350),
    "reel": (1080, 1920),
    "story": (1080, 1920),
}

# Duración máxima por defecto (segundos) de un video en cada formato.
# "image" no admite video.
MAX_DURATION_SECONDS: dict[str, float] = {"reel": 30.0, "story": 15.0, "carousel": 60.0}

# Duración del video que se crea a partir de una foto para un reel.
PHOTO_REEL_SECONDS = 8.0

# Si recortar a la proporción del formato quitaría MÁS de esta fracción
# de la imagen, en lugar de recortar se ENCAJA la imagen completa sobre un
# fondo difuminado de sí misma. Así nunca se corta media pintura.
CROP_LOSS_LIMIT = 0.20

# Brillo "normal" (de 0 a 1). Fuera de este rango se corrige.
BRIGHTNESS_RANGE = (0.35, 0.65)
# Tope de la corrección: el brillo promedio nunca cambia más que esto.
# Mejora la foto sin transformar la obra.
MAX_BRIGHTNESS_CHANGE = 0.15
# Un poco más de contraste cuando se corrige el brillo (1.0 = sin cambio).
TONE_CONTRAST = 1.05

# Volumen objetivo (EBU R128). -14 LUFS es el habitual en redes sociales;
# TP es el pico máximo (-1.5 dB evita la distorsión); LRA, el rango.
LOUDNESS_TARGET_LUFS = -14.0
LOUDNESS_TRUE_PEAK = -1.5
LOUDNESS_RANGE = 11.0
# La música propia, mezclada bajo el audio original, va 12 dB más baja.
MUSIC_UNDER_DB = 12.0

# Zonas que la interfaz de Instagram tapa, como fracción del alto:
# (arriba, abajo). En reels e historias, arriba están el nombre y los
# botones, y abajo el pie de foto y el audio. El texto va DENTRO de la
# zona segura, en su parte inferior.
SAFE_ZONES: dict[str, tuple[float, float]] = {
    "reel": (0.14, 0.20),
    "story": (0.14, 0.20),
    "image": (0.05, 0.06),
    "carousel": (0.05, 0.06),
}

# Fuentes del sistema que se prueban, en orden, para el texto. La fuente
# que trae Pillow NO sirve: no tiene acentos ni eñes (dibuja cuadros).
# find_font() comprueba además que la fuente tenga todos los caracteres.
FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",            # macOS
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",         # macOS
    "/Library/Fonts/Arial Unicode.ttf",                             # macOS
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",         # Linux
    "C:/Windows/Fonts/arialbd.ttf",                                 # Windows
)
# Máximo de líneas del texto sobre la imagen.
MAX_TEXT_LINES = 4

# Operaciones que la artista (o el LLM) puede apagar. El reencuadre no se
# apaga: Instagram exige una proporción. Pero si se apaga "crop", la
# imagen nunca se recorta: siempre se encaja completa.
OPERATIONS = frozenset({"crop", "trim", "tone", "loudness", "text", "enhance", "stabilize", "color", "subtitles"})

# Mejoras que NO inventan nada (Paso 28): cada píxel y cada sonido sale del original
# por un filtro documentado. Nada de super-resolución ni de regenerar la voz.
ENHANCE_SATURATION = 1.06     # 6 % más color: viveza sin exagerar
ENHANCE_SHARPEN = 0.6         # nitidez solo cuando un clip pequeño se agranda
# Limpieza de audio de teléfono: quita graves de manejo/viento, ruido de fondo estable y
# empareja el volumen suavemente (no cambia la voz ni la interpretación).
AUDIO_CLEANUP = "highpass=f=70,afftdn=nr=10:nf=-50,acompressor=threshold=-20dB:ratio=2.5:attack=15:release=200"

# Qué hacer con el audio (lo elegirá el LLM el Día 4):
#   original       el audio del video, normalizado.
#   music_mix      la música propia, 12 dB por debajo del audio original.
#   music_replace  solo la música propia.
#   trending       el archivo lleva el audio original como respaldo, y la
#                  receta lleva la instrucción de elegir un audio en
#                  tendencia en la app al publicar (no se pueden descargar).
#   none           sin audio.
AUDIO_MODES = frozenset({"original", "music_mix", "music_replace", "trending", "none"})

# Calidad del video: H.264 con el preset "veryfast" (rápido en una
# computadora modesta) y CRF 21 (calidad alta; menor = mejor y más pesado).
VIDEO_PRESET = "veryfast"
VIDEO_CRF = "21"


class EditError(ValueError):
    """Una edición no se puede planear o ejecutar con estos datos."""


# --- 2. Modelo de la receta -------------------------------------------------


@dataclass(frozen=True)
class Framing:
    """Cómo se lleva el material a la proporción del formato.

    mode: "crop" (recortar) o "fit" (encajar completo sobre fondo difuminado).
    loss: fracción de la imagen que quitaría el recorte (0.25 = 25 %).
    crop_box: (x, y, ancho, alto) del recorte, en píxeles; None si "fit".
    focus: punto que debe quedar dentro del recorte, de 0 a 1 en cada eje.
        (0.5, 0.5) es el centro. El Día 4, el modelo de visión podrá moverlo.
    """

    mode: str
    loss: float
    crop_box: tuple[int, int, int, int] | None
    focus: tuple[float, float]


@dataclass(frozen=True)
class Trim:
    """Fragmento del video que se usa: desde `start`, durante `duration` segundos."""

    start: float
    duration: float


@dataclass(frozen=True)
class Tone:
    """Corrección de brillo: cada valor v (de 0 a 1) pasa a v ** exponent.

    exponent < 1 aclara y > 1 oscurece. contrast: 1.05 = 5 % más contraste.
    """

    exponent: float
    contrast: float
    brightness_before: float
    brightness_target: float


@dataclass(frozen=True)
class TextOverlay:
    """Texto sobre la imagen y la fuente con que se dibuja."""

    text: str
    font_path: str


@dataclass(frozen=True)
class AudioPlan:
    """Qué audio lleva la versión editada (ver AUDIO_MODES)."""

    mode: str
    music_media_id: str | None = None
    music_path: str | None = None   # Copia de trabajo de la música (relativa).
    instruction: str | None = None  # Para "trending": qué elegir al publicar.
    # Por qué se eligió este audio (Día 4: lo escribe el modelo y lo ve la
    # artista). Va al final y con valor por defecto para que las recetas
    # guardadas antes del Día 4 se sigan leyendo.
    reason: str | None = None
    # Segundo de la pista donde empieza la música. En un montaje, si la "música" es el
    # sonido de uno de los clips (p. ej., la canción en vivo), arranca donde arranca ese
    # clip y así queda sincronizada. Con valor por defecto: las recetas viejas se leen igual.
    music_start: float = 0.0


@dataclass(frozen=True)
class Enhance:
    """Mejoras de la versión editada (ver ENHANCE_* y AUDIO_CLEANUP). Ninguna crea contenido."""

    audio_cleanup: bool = False   # limpiar el sonido propio del video (voz, instrumento en vivo)
    music_cleanup: bool = False   # limpiar la "música" cuando es el sonido de un video (grabación en vivo)
    saturation: float = 1.0       # 1.06 = 6 % más color
    sharpen: float = 0.0          # 0 = sin nitidez extra
    stabilize: bool = False       # quitar el temblor de la mano (deshake)

    def describe(self) -> str:
        parts = [name for on, name in ((self.audio_cleanup or self.music_cleanup, "sonido más limpio"),
                                       (self.saturation != 1.0, "color con más viveza"),
                                       (self.sharpen > 0, "más nitidez"),
                                       (self.stabilize, "estabilizado")) if on]
        return ", ".join(parts)


@dataclass(frozen=True)
class Segment:
    """Un clip dentro de un montaje (varios clips en un solo reel).

    Cada segmento guarda su propia procedencia (media_id y huella) y su
    propio encuadre, fragmento y tono: así los guardrails pueden revisar
    CADA clip, y un clip bloqueado no puede esconderse dentro de un montaje.
    """

    media_id: str
    source_sha256: str
    source_path: str        # Copia de trabajo (relativa a la carpeta de medios).
    source_kind: str        # "video" o "image" (una foto se muestra unos segundos).
    has_audio: bool         # ¿El clip trae sonido propio?
    trim: Trim              # Qué fragmento se usa (en una foto, start=0 y su duración).
    framing: Framing
    tone: Tone | None
    enhance: Enhance | None = None   # Mejoras de este clip (Paso 28); None en recetas viejas.
    grade: Grade | None = None       # Color de este clip hacia el estándar (Paso 30).


@dataclass(frozen=True)
class EditRecipe:
    """La receta completa de una versión editada.

    Las operaciones que no se aplican valen None, y `notes` explica por
    qué (p. ej. "brillo 50 % dentro del rango: no se corrige").
    """

    media_id: str
    source_sha256: str      # Huella del original: la receta solo vale para él.
    source_kind: str        # "image" o "video".
    source_path: str        # Copia de trabajo (relativa a la carpeta de medios).
    target_format: str      # "image", "carousel", "reel" o "story".
    output_kind: str        # "image" (JPEG) o "video" (MP4).
    width: int
    height: int
    framing: Framing
    trim: Trim | None
    tone: Tone | None
    loudness: bool          # ¿Se normaliza el volumen?
    text: TextOverlay | None
    audio: AudioPlan | None  # None si la salida es una foto.
    notes: tuple[str, ...]
    # Montaje (montage.py): los clips en orden. Vacío = edición de un solo
    # material, como siempre. Va al final y con valor por defecto para que
    # las recetas guardadas antes se sigan leyendo.
    segments: tuple[Segment, ...] = ()
    # Mejoras (Paso 28). None en las recetas de antes: se dibujan igual que entonces.
    enhance: Enhance | None = None
    # Color hacia el estándar de Genevieve y el estilo de la artista (Paso 30).
    grade: Grade | None = None
    # Subtítulos de la voz (Paso 32): frases con su tiempo desde el inicio del video final.
    captions: tuple[Caption, ...] = ()

    @property
    def source_media_ids(self) -> tuple[str, ...]:
        """TODOS los materiales de los que sale esta versión (uno, o los clips del montaje)."""
        return tuple(s.media_id for s in self.segments) if self.segments else (self.media_id,)

    @property
    def id(self) -> str:
        """Id de la versión editada: "DER-" + huella de la receta.

        La misma receta da siempre el mismo id; cualquier cambio (otro
        texto, otro recorte) da otro id. Por eso no se duplica.
        """
        text = json.dumps(recipe_to_dict(self), sort_keys=True, ensure_ascii=False)
        return "DER-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True)
class DerivedMedia:
    """Una versión editada ya generada: su receta y dónde está el archivo."""

    id: str
    output_path: str   # Relativa a la carpeta de medios.
    recipe_path: str
    recipe: EditRecipe


def recipe_to_dict(recipe: EditRecipe) -> dict:
    """Convierte la receta en un diccionario (para guardarla en JSON)."""
    return asdict(recipe)


def recipe_from_dict(data: dict) -> EditRecipe:
    """Reconstruye una receta desde su diccionario (el inverso de recipe_to_dict).

    JSON no tiene tuplas: las convierte en listas. Aquí se vuelven tuplas
    para que la receta leída sea IGUAL a la original.
    """
    def tuple_or_none(value):
        return tuple(value) if value is not None else None

    framing = data["framing"]
    return EditRecipe(
        **{k: data[k] for k in (
            "media_id", "source_sha256", "source_kind", "source_path",
            "target_format", "output_kind", "width", "height", "loudness",
        )},
        framing=Framing(
            mode=framing["mode"], loss=framing["loss"],
            crop_box=tuple_or_none(framing["crop_box"]), focus=tuple(framing["focus"]),
        ),
        trim=Trim(**data["trim"]) if data["trim"] else None,
        tone=Tone(**data["tone"]) if data["tone"] else None,
        text=TextOverlay(**data["text"]) if data["text"] else None,
        audio=AudioPlan(**data["audio"]) if data["audio"] else None,
        notes=tuple(data["notes"]),
        segments=tuple(_segment_from_dict(s) for s in data.get("segments", ())),
        enhance=Enhance(**data["enhance"]) if data.get("enhance") else None,
        grade=Grade(**data["grade"]) if data.get("grade") else None,
        captions=tuple(Caption(**c) for c in data.get("captions", ())),
    )


def _segment_from_dict(data: dict) -> Segment:
    framing = data["framing"]
    return Segment(
        media_id=data["media_id"], source_sha256=data["source_sha256"], source_path=data["source_path"],
        source_kind=data["source_kind"], has_audio=data["has_audio"], trim=Trim(**data["trim"]),
        framing=Framing(mode=framing["mode"], loss=framing["loss"],
                        crop_box=tuple(framing["crop_box"]) if framing["crop_box"] is not None else None,
                        focus=tuple(framing["focus"])),
        tone=Tone(**data["tone"]) if data["tone"] else None,
        enhance=Enhance(**data["enhance"]) if data.get("enhance") else None,
        grade=Grade(**data["grade"]) if data.get("grade") else None,
    )


# --- 3. Planear: decidir los valores ----------------------------------------


def plan_edits(
    info: MediaInfo,
    target_format: str,
    *,
    text: str | None = None,
    focus: tuple[float, float] = (0.5, 0.5),
    trim_start: float = 0.0,
    audio_mode: str | None = None,
    music: MediaInfo | None = None,
    trending_instruction: str | None = None,
    disabled: frozenset[str] = frozenset(),
    audio_reason: str | None = None,
    stabilize: bool = False,
    look: Look | None = None,
    style: StyleTarget | None = None,
    captions: tuple[Caption, ...] = (),
) -> EditRecipe:
    """Decide la receta de edición de un material para un formato. No toca archivos.

    info: el material, tal como lo dejó la ingesta (media.py).
    target_format: "image", "carousel", "reel" o "story".
    text: texto sobre la imagen (None = sin texto). El Día 4 lo escribe el LLM.
    focus: punto que debe quedar dentro del recorte (0 a 1 en cada eje).
    trim_start: segundo en que empieza el fragmento del video.
    audio_mode: ver AUDIO_MODES. Por defecto, "original" si el video tiene
        audio, "music_replace" si hay música y no hay audio, o "none".
    music: la pista de música propia (un MediaInfo de tipo "audio").
    trending_instruction: para "trending", qué audio buscar al publicar.
    disabled: operaciones apagadas (ver OPERATIONS).
    audio_reason: por qué se eligió ese audio (se guarda en la receta para
        que la artista lo vea). Se ignora si la salida es una foto.
    """
    # Comprobaciones de entrada: errores claros antes de calcular nada.
    if target_format not in FORMAT_SIZES:
        raise EditError(f"formato '{target_format}' desconocido")
    if info.kind not in ("image", "video"):
        raise EditError(f"{info.id}: solo se editan fotos y videos, no '{info.kind}'")
    unknown = sorted(set(disabled) - OPERATIONS)
    if unknown:
        raise EditError(f"operaciones desconocidas: {', '.join(unknown)}")
    if info.kind == "video" and target_format == "image":
        raise EditError("el formato 'image' es una foto: no admite un video")
    if not (0 <= focus[0] <= 1 and 0 <= focus[1] <= 1):
        raise EditError(f"el foco {focus} debe estar entre 0 y 1 en cada eje")

    width, height = FORMAT_SIZES[target_format]
    notes: list[str] = []

    # ¿La salida es foto o video? Un reel es siempre video (una foto se
    # convierte en un video de PHOTO_REEL_SECONDS). Una foto en historia,
    # feed o carrusel sigue siendo foto.
    if info.kind == "video" or target_format == "reel":
        output_kind = "video"
    else:
        output_kind = "image"

    framing = _plan_framing(info.width, info.height, width, height, focus, "crop" not in disabled)
    if framing.mode == "fit":
        reason = "apagaste el recorte" if "crop" in disabled else (
            f"recortar quitaría el {framing.loss * 100:.0f} % de la imagen "
            f"(más del {CROP_LOSS_LIMIT * 100:.0f} %)"
        )
        notes.append(f"encuadre: se encaja completa sobre fondo difuminado porque {reason}")

    # Resolución: si el material es mucho más pequeño que el formato, se
    # amplía y puede verse borroso. No se oculta: se avisa.
    visible_width = framing.crop_box[2] if framing.crop_box else info.width
    if width / visible_width > 1.5:
        notes.append(
            f"resolución baja: el material se amplía {width / visible_width:.1f} veces "
            "y puede verse menos nítido"
        )

    trim = _plan_trim(info, target_format, trim_start, "trim" not in disabled, notes)
    tone = _plan_tone(info, "tone" not in disabled, notes)

    overlay = None
    if text is not None and text.strip():
        if "text" in disabled:
            notes.append("texto: apagado")
        else:
            overlay = TextOverlay(text=text.strip(), font_path=find_font(text))

    audio = None
    if output_kind == "video":
        audio = _plan_audio(info, audio_mode, music, trending_instruction, notes)
        if audio_reason and audio_reason.strip():
            # replace(): la misma decisión de audio, ahora con su razón.
            audio = replace(audio, reason=audio_reason.strip())
    # ¿El archivo final lleva sonido? La música siempre; el audio original
    # (también como respaldo de "trending") solo si el material lo tiene.
    has_original = info.kind == "video" and bool(info.has_audio)
    carries_sound = audio is not None and (
        audio.mode in ("music_mix", "music_replace")
        or (audio.mode in ("original", "trending") and has_original)
    )
    # Solo se normaliza el volumen si hay sonido que normalizar.
    loudness = output_kind == "video" and "loudness" not in disabled and carries_sound
    enhance = _plan_enhance(info, width, height, output_kind, audio, music, disabled, stabilize)
    # Color (Paso 30): con el look medido del fragmento, hacia el estándar y el estilo de la artista.
    grade = plan_grade(look, style) if look is not None and "color" not in disabled else None
    if grade is not None:
        if enhance is not None:
            enhance = replace(enhance, saturation=1.0)  # la saturación ya la decide el color
        if grade.is_neutral:
            grade = None
        else:
            notes.append(f"color: {grade.describe()}")
    # Subtítulos (Paso 32): solo en video y solo si el sonido original (la voz) se queda.
    if captions and "subtitles" in disabled:
        captions = ()
        notes.append("subtítulos: apagados")
    elif captions and not (output_kind == "video" and audio is not None
                           and audio.mode in ("original", "trending", "music_mix") and has_original):
        captions = ()
        notes.append("subtítulos: no van, porque el video final no lleva la voz original")

    return EditRecipe(
        media_id=info.id,
        source_sha256=info.sha256,
        source_kind=info.kind,
        source_path=info.working_path,
        target_format=target_format,
        output_kind=output_kind,
        width=width,
        height=height,
        framing=framing,
        trim=trim,
        tone=tone,
        loudness=loudness,
        text=overlay,
        audio=audio,
        notes=tuple(notes),
        enhance=enhance,
        grade=grade,
        captions=tuple(captions),
    )


def _plan_enhance(info: MediaInfo, width: int, height: int, output_kind: str, audio: AudioPlan | None,
                  music: MediaInfo | None, disabled: frozenset[str], stabilize: bool) -> Enhance | None:
    """Qué mejoras lleva esta versión. "enhance" apagado = ninguna; "stabilize" apagado = sin estabilizar."""
    if "enhance" in disabled:
        return None
    is_video = output_kind == "video" and info.kind == "video"
    uses_own_sound = audio is not None and audio.mode in ("original", "trending", "music_mix")
    # Nitidez solo si el material es más chico que la salida (se agranda y se suaviza).
    smaller = bool(info.width and info.height and min(info.width, info.height) < min(width, height))
    return Enhance(
        audio_cleanup=is_video and bool(info.has_audio) and uses_own_sound,
        music_cleanup=bool(music is not None and music.kind == "video" and audio is not None
                           and audio.mode.startswith("music")),
        saturation=ENHANCE_SATURATION,
        sharpen=ENHANCE_SHARPEN if smaller else 0.0,
        stabilize=is_video and stabilize and "stabilize" not in disabled,
    )


def _plan_framing(
    source_w: int, source_h: int, target_w: int, target_h: int,
    focus: tuple[float, float], allow_crop: bool,
) -> Framing:
    """Decide entre recortar y encajar, y calcula el recorte.

    Ejemplo: una foto horizontal 1600x1000 para un reel 9:16.
        Para tener 9:16 con alto 1000, el ancho debe ser 1000 * 9/16 = 562.
        Se quitarían 1600 - 562 = 1038 píxeles de ancho: el 65 %.
        65 % > 20 %  ->  se encaja ("fit") en lugar de recortar.
    """
    target_ratio = target_w / target_h
    source_ratio = source_w / source_h
    if source_ratio > target_ratio:
        # La fuente es "más ancha" que el formato: se recorta el ancho.
        crop_w, crop_h = round(source_h * target_ratio), source_h
        loss = 1 - crop_w / source_w
    else:
        # La fuente es "más alta" (o igual): se recorta el alto.
        crop_w, crop_h = source_w, round(source_w / target_ratio)
        loss = 1 - crop_h / source_h
    loss = round(loss, 4)

    if not allow_crop or loss > CROP_LOSS_LIMIT:
        return Framing(mode="fit", loss=loss, crop_box=None, focus=focus)

    # El recorte se centra en el foco, sin salirse de la imagen:
    # max(0, ...) evita salir por la izquierda/arriba y min(..., límite)
    # por la derecha/abajo.
    x = min(max(0, round(focus[0] * source_w - crop_w / 2)), source_w - crop_w)
    y = min(max(0, round(focus[1] * source_h - crop_h / 2)), source_h - crop_h)
    return Framing(mode="crop", loss=loss, crop_box=(x, y, crop_w, crop_h), focus=focus)


def _plan_trim(info: MediaInfo, target_format: str, start: float, enabled: bool, notes: list[str]) -> Trim | None:
    """Decide qué fragmento del video se usa. None = el video completo."""
    if info.kind != "video":
        return None
    duration = info.duration_seconds or 0.0
    limit = MAX_DURATION_SECONDS.get(target_format)
    if not enabled:
        if limit is not None and duration > limit:
            notes.append(f"recorte: apagado; el video dura {duration:g} s y el máximo propuesto es {limit:g} s")
        return None
    if not 0 <= start < duration:
        raise EditError(f"el inicio del recorte ({start:g} s) debe estar dentro del video (0 a {duration:g} s)")
    if start == 0 and (limit is None or duration <= limit):
        return None  # No hay nada que recortar.
    length = duration - start if limit is None else min(limit, duration - start)
    notes.append(f"recorte: de {start:g} s a {start + length:g} s ({length:g} s de {duration:g} s)")
    return Trim(start=start, duration=round(length, 3))


def _plan_tone(info: MediaInfo, enabled: bool, notes: list[str]) -> Tone | None:
    """Decide la corrección de brillo, con tope. None si no hace falta.

    Se busca un brillo objetivo en el borde del rango normal, sin moverse
    más de MAX_BRIGHTNESS_CHANGE. Luego se calcula el exponente que lleva
    el brillo actual al objetivo: si b ** e = t, entonces e = ln(t) / ln(b).
    (Es exacto para una imagen de un solo color y aproximado para las
    demás, porque el brillo es un promedio.)
    """
    brightness = info.brightness
    low, high = BRIGHTNESS_RANGE
    if low <= brightness <= high:
        notes.append(f"color: brillo {brightness * 100:.0f} % dentro del rango; no se corrige")
        return None
    if not enabled:
        notes.append(f"color: apagado (brillo {brightness * 100:.0f} %, fuera del rango)")
        return None
    if brightness < low:
        target = min(low, brightness + MAX_BRIGHTNESS_CHANGE)
    else:
        target = max(high, brightness - MAX_BRIGHTNESS_CHANGE)
    # Se evitan los extremos 0 y 1, donde el logaritmo no sirve.
    safe = min(max(brightness, 0.01), 0.99)
    exponent = round(math.log(target) / math.log(safe), 4)
    notes.append(f"color: brillo {brightness * 100:.0f} % -> {target * 100:.0f} %")
    return Tone(exponent=exponent, contrast=TONE_CONTRAST,
                brightness_before=brightness, brightness_target=round(target, 4))


def _plan_audio(
    info: MediaInfo, mode: str | None, music: MediaInfo | None,
    trending_instruction: str | None, notes: list[str],
) -> AudioPlan:
    """Decide el audio de una salida de video (ver AUDIO_MODES)."""
    has_original = info.kind == "video" and bool(info.has_audio)
    if music is not None and music.kind != "audio":
        raise EditError(f"{music.id}: la música debe ser una pista de audio, no '{music.kind}'")
    if mode is None:
        mode = "original" if has_original else ("music_replace" if music else "none")
    if mode not in AUDIO_MODES:
        raise EditError(f"modo de audio '{mode}' desconocido")
    if mode in ("music_mix", "music_replace") and music is None:
        raise EditError(f"el modo de audio '{mode}' necesita una pista de música propia")
    if mode == "trending" and not trending_instruction:
        raise EditError("el modo 'trending' necesita una instrucción (qué audio buscar al publicar)")

    # Sin audio original, mezclar no tiene sentido: la música va sola.
    if mode == "music_mix" and not has_original:
        notes.append("audio: no hay audio original; la música va sola")
        mode = "music_replace"
    if mode in ("original", "trending") and not has_original:
        if mode == "original":
            notes.append("audio: el material no tiene audio original")
            mode = "none"
        else:
            notes.append("audio: el archivo va sin sonido; el audio en tendencia se añade al publicar")

    if mode in ("music_mix", "music_replace"):
        return AudioPlan(mode=mode, music_media_id=music.id, music_path=music.working_path)
    if mode == "trending":
        return AudioPlan(mode=mode, instruction=trending_instruction)
    return AudioPlan(mode=mode)


# --- 4. Texto sobre la imagen -----------------------------------------------


def _font_lacks(font: ImageFont.FreeTypeFont, character: str) -> bool:
    """¿La fuente NO tiene este carácter?

    Una fuente dibuja un mismo símbolo de "falta" (un cuadro) para todo lo
    que no tiene. Se compara el carácter con uno que seguro no existe.
    """
    if character.isspace():
        return False
    mask, missing = font.getmask(character), font.getmask("\U0010FFFD")
    return mask.size == missing.size and bytes(mask) == bytes(missing)


def find_font(text: str, candidates: tuple[str, ...] = FONT_CANDIDATES) -> str:
    """Devuelve la primera fuente instalada que tenga TODOS los caracteres del texto."""
    for path in candidates:
        if not Path(path).exists():
            continue
        font = ImageFont.truetype(path, 40)
        if not any(_font_lacks(font, ch) for ch in set(text)):
            return path
    raise EditError("no hay una fuente instalada con todos los caracteres del texto")


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    """Reparte el texto en líneas que quepan en max_width (palabra por palabra).

    Respeta los saltos de línea que escribió la artista (o el modelo): cada
    verso empieza en su propia línea, y solo se parte de nuevo si no cabe.
    Las líneas vacías se ignoran.
    """
    lines: list[str] = []
    for verse in text.splitlines():
        current = ""
        for word in verse.split():
            candidate = f"{current} {word}".strip()
            # getlength() mide el ancho en píxeles del texto con esa fuente.
            if current and font.getlength(candidate) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return lines


def render_text_layer(overlay: TextOverlay, width: int, height: int, target_format: str) -> Image.Image:
    """Dibuja el texto en una capa transparente (RGBA) del tamaño final.

    - Ancho máximo: 84 % de la imagen (márgenes del 8 % a cada lado).
    - Tamaño de letra: empieza en 5.5 % del ancho y baja hasta el 3 % si
      hace falta para que quepa en MAX_TEXT_LINES líneas.
    - Caja oscura semitransparente detrás, para que se lea sobre cualquier fondo.
    - Posición: la parte inferior de la zona segura (SAFE_ZONES).
    """
    max_width = width * 0.84
    for size in range(round(width * 0.055), round(width * 0.03) - 1, -2):
        font = ImageFont.truetype(overlay.font_path, size)
        lines = _wrap(overlay.text, font, max_width)
        fits = all(font.getlength(line) <= max_width for line in lines)
        if len(lines) <= MAX_TEXT_LINES and fits:
            break
    else:
        # El "else" de un for se ejecuta si el ciclo terminó SIN break:
        # ni con la letra más pequeña cupo el texto.
        raise EditError(f"el texto es demasiado largo para {MAX_TEXT_LINES} líneas: '{overlay.text[:40]}...'")

    line_height = round(size * 1.25)
    padding = round(size * 0.5)
    box_w = round(max(font.getlength(line) for line in lines)) + 2 * padding
    box_h = line_height * len(lines) + 2 * padding

    _, bottom_reserved = SAFE_ZONES[target_format]
    box_bottom = round(height * (1 - bottom_reserved))
    box_top = box_bottom - box_h
    box_left = (width - box_w) // 2

    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    # (0, 0, 0, 150): negro con transparencia 150/255. Pillow INCLUYE la
    # última fila y columna del rectángulo, por eso se resta 1: si no, la
    # caja invadiría una fila de la zona reservada.
    draw.rounded_rectangle(
        (box_left, box_top, box_left + box_w - 1, box_bottom - 1),
        radius=round(size * 0.3), fill=(0, 0, 0, 150),
    )
    for i, line in enumerate(lines):
        line_w = font.getlength(line)
        draw.text(
            ((width - line_w) / 2, box_top + padding + i * line_height),
            line, font=font, fill=(255, 255, 255, 255),
        )
    return layer


# --- 4b. Subtítulos (Paso 32) -------------------------------------------------

# Franja donde van los subtítulos: a lo ancho, con su centro al 64 % del alto. Así quedan
# sobre la imagen, lejos del pie de foto de Instagram y del texto de la receta (abajo).
CAPTION_CENTER = 0.64
CAPTION_STRIP = 0.13     # alto de la franja, como fracción del alto del video


def render_caption_strip(text: str, font_path: str, width: int, strip_height: int) -> Image.Image:
    """Una frase del subtítulo en una franja transparente: letra grande, blanca, con caja oscura."""
    layer = Image.new("RGBA", (width, strip_height), (0, 0, 0, 0))
    if not text:
        return layer
    max_width = width * 0.84
    for size in range(round(width * 0.062), round(width * 0.035) - 1, -2):
        font = ImageFont.truetype(font_path, size)
        lines = _wrap(text, font, max_width)
        line_height = round(size * 1.2)
        padding = round(size * 0.35)
        if len(lines) <= 2 and line_height * len(lines) + 2 * padding <= strip_height:
            break
    draw = ImageDraw.Draw(layer)
    box_h = line_height * len(lines) + 2 * padding
    top = (strip_height - box_h) // 2
    box_w = round(max(font.getlength(line) for line in lines)) + 2 * padding
    left = (width - box_w) // 2
    draw.rounded_rectangle((left, top, left + box_w - 1, top + box_h - 1), radius=round(size * 0.3),
                           fill=(0, 0, 0, 165))
    for i, line in enumerate(lines):
        draw.text(((width - font.getlength(line)) / 2, top + padding + i * line_height), line,
                  font=font, fill=(255, 255, 255, 255))
    return layer


def caption_track_input(captions: tuple[Caption, ...], width: int, height: int, total: float,
                        folder: Path) -> list[str]:
    """Las frases como UNA pista de imágenes (concat demuxer) y los argumentos de ffmpeg para leerla.

    Cada frase es una franja PNG que dura lo que dura la frase; entre frases, una franja
    vacía. ffmpeg la lee como un solo video y decodifica una imagen a la vez: la memoria
    no crece con el número de frases (con una entrada por frase, sí crecería).
    """
    strip_height = round(height * CAPTION_STRIP)
    font_path = find_font(" ".join(c.text for c in captions))
    blank = folder / "subtitulo_vacio.png"
    render_caption_strip("", font_path, width, strip_height).save(blank)
    lines, clock = ["ffconcat version 1.0"], 0.0
    for i, caption in enumerate(captions):
        if caption.start > clock + 0.01:
            lines += [f"file '{blank.name}'", f"duration {caption.start - clock:.3f}"]
        image = folder / f"subtitulo_{i:03d}.png"
        render_caption_strip(caption.text, font_path, width, strip_height).save(image)
        lines += [f"file '{image.name}'", f"duration {caption.end - caption.start:.3f}"]
        clock = caption.end
    lines += [f"file '{blank.name}'", f"duration {max(total - clock, 0.04):.3f}",
              # El concat demuxer ignora la duración del último archivo: se repite al final.
              f"file '{blank.name}'"]
    listing = folder / "subtitulos.ffconcat"
    listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ["-f", "concat", "-safe", "0", "-i", str(listing)]


def caption_overlay(base: str, caption_label: str, height: int) -> str:
    """El filtro que pone la pista de subtítulos sobre [base] y la deja en [captioned]."""
    top = round(height * CAPTION_CENTER - height * CAPTION_STRIP / 2)
    return f"[{base}][{caption_label}]overlay=0:{top}:eof_action=pass:format=auto[captioned]"


# --- 5. Aplicar: ejecutar la receta -----------------------------------------


def apply_recipe(recipe: EditRecipe, media_dir: str | Path = DEFAULT_MEDIA_DIR) -> DerivedMedia:
    """Ejecuta la receta y guarda la versión editada y su receta en derived/.

    Si esa misma receta ya se había aplicado, no se repite el trabajo:
    se devuelve la versión existente.
    """
    media_dir = Path(media_dir)
    derived = media_dir / "derived"
    derived.mkdir(parents=True, exist_ok=True)

    recipe_id = recipe.id
    extension = ".jpg" if recipe.output_kind == "image" else ".mp4"
    output_rel = f"derived/{recipe_id}{extension}"
    recipe_rel = f"derived/{recipe_id}.json"
    result = DerivedMedia(id=recipe_id, output_path=output_rel, recipe_path=recipe_rel, recipe=recipe)
    if (media_dir / recipe_rel).exists() and (media_dir / output_rel).exists():
        return result

    if recipe.segments:
        # Montaje: varios clips en un reel (importación local: montage.py importa este módulo).
        from genevieve.montage import render_montage
        render_montage(recipe, media_dir, media_dir / output_rel)
        data = {"id": recipe_id, "output_path": output_rel, "recipe": recipe_to_dict(recipe)}
        (media_dir / recipe_rel).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return result

    source = media_dir / recipe.source_path
    if not source.exists():
        raise EditError(f"no existe la copia de trabajo {recipe.source_path}")

    if recipe.source_kind == "image":
        still = _edit_image(recipe, source)
        if recipe.output_kind == "image":
            # Sin exif=...: la versión editada tampoco lleva metadatos.
            still.save(media_dir / output_rel, "JPEG", quality=WORKING_JPEG_QUALITY)
        else:
            _photo_to_video(recipe, still, media_dir, media_dir / output_rel)
    else:
        _edit_video(recipe, source, media_dir, media_dir / output_rel)

    # La receta se escribe AL FINAL: si existe, la versión editada también.
    data = {"id": recipe_id, "output_path": output_rel, "recipe": recipe_to_dict(recipe)}
    (media_dir / recipe_rel).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def load_derived(media_dir: str | Path = DEFAULT_MEDIA_DIR) -> tuple[DerivedMedia, ...]:
    """Lee todas las versiones editadas (sus recetas), ordenadas por id."""
    derived = Path(media_dir) / "derived"
    if not derived.exists():
        return ()
    items = []
    for path in sorted(derived.glob("DER-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        items.append(DerivedMedia(
            id=data["id"], output_path=data["output_path"],
            recipe_path=f"derived/{path.name}", recipe=recipe_from_dict(data["recipe"]),
        ))
    return tuple(items)


def _apply_tone(image: Image.Image, tone: Tone) -> Image.Image:
    """Aplica la corrección de brillo (exponente) y de contraste a una foto."""
    # Tabla de 256 valores: para cada valor de 0 a 255, su valor corregido.
    # point() la aplica a cada píxel; "* 3" la repite para R, G y B.
    table = [round(255 * (i / 255) ** tone.exponent) for i in range(256)]
    corrected = image.point(table * 3)
    return ImageEnhance.Contrast(corrected).enhance(tone.contrast)


def _edit_image(recipe: EditRecipe, source: Path) -> Image.Image:
    """Edita una foto según la receta y la devuelve (RGB, tamaño final)."""
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    if recipe.tone is not None:
        image = _apply_tone(image, recipe.tone)

    size = (recipe.width, recipe.height)
    if recipe.framing.mode == "crop":
        x, y, w, h = recipe.framing.crop_box
        frame = image.crop((x, y, x + w, y + h)).resize(size, Image.LANCZOS)
    else:
        # Fondo: la misma imagen ampliada hasta cubrir todo, difuminada y
        # un poco oscurecida para que la imagen principal destaque.
        background = ImageOps.fit(image, size, Image.LANCZOS)
        background = background.filter(ImageFilter.GaussianBlur(radius=40))
        frame = ImageEnhance.Brightness(background).enhance(0.7)
        # Encima, la imagen COMPLETA, lo más grande posible sin cortarla.
        foreground = ImageOps.contain(image, size, Image.LANCZOS)
        frame.paste(foreground, ((size[0] - foreground.width) // 2, (size[1] - foreground.height) // 2))

    if recipe.grade is not None:
        frame = apply_grade_to_image(frame, recipe.grade)
    if recipe.enhance is not None:
        if recipe.enhance.saturation != 1.0:
            frame = ImageEnhance.Color(frame).enhance(recipe.enhance.saturation)
        if recipe.enhance.sharpen > 0:
            frame = frame.filter(ImageFilter.UnsharpMask(radius=2, percent=round(recipe.enhance.sharpen * 100), threshold=3))
    if recipe.text is not None:
        layer = render_text_layer(recipe.text, recipe.width, recipe.height, recipe.target_format)
        frame = Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")
    return frame


def apply_grade_to_image(image: Image.Image, grade: Grade) -> Image.Image:
    """La misma corrección de color que en video, con Pillow: ganancias por canal, luz, contraste y color."""
    if grade.balances or grade.gamma != 1.0:
        def table(gain: float) -> list[int]:
            return [min(255, round(255 * min(1.0, (i / 255) * gain) ** (1 / grade.gamma))) for i in range(256)]
        image = image.point(table(grade.red_gain) + table(grade.green_gain) + table(grade.blue_gain))
    if grade.contrast != 1.0:
        image = ImageEnhance.Contrast(image).enhance(grade.contrast)
    if grade.saturation != 1.0:
        image = ImageEnhance.Color(image).enhance(grade.saturation)
    return image


def video_enhance_steps(enhance: Enhance | None) -> tuple[list[str], list[str]]:
    """Filtros de video de las mejoras: (antes del recorte, después de escalar)."""
    if enhance is None:
        return [], []
    before = ["deshake"] if enhance.stabilize else []
    after = []
    if enhance.saturation != 1.0:
        after.append(f"eq=saturation={enhance.saturation}")
    if enhance.sharpen > 0:
        after.append(f"unsharp=5:5:{enhance.sharpen}:5:5:0")
    return before, after


def _audio_filters(recipe: EditRecipe, original: str | None, music: str | None) -> tuple[str | None, list[str]]:
    """Filtros de audio de ffmpeg. Devuelve (etiqueta de salida o None, filtros).

    original y music son las etiquetas de entrada, p. ej. "0:a" y "2:a".
    """
    audio = recipe.audio
    if audio is None or audio.mode == "none":
        return None, []
    norm = (
        f"loudnorm=I={LOUDNESS_TARGET_LUFS}:TP={LOUDNESS_TRUE_PEAK}:LRA={LOUDNESS_RANGE}"
        if recipe.loudness else "anull"  # anull = no cambiar nada.
    )
    # Limpieza (Paso 28): antes de normalizar, solo en sonido grabado (no en una pista de estudio).
    enhance = recipe.enhance or Enhance()
    clean = AUDIO_CLEANUP + "," if enhance.audio_cleanup else ""
    music_clean = AUDIO_CLEANUP + "," if enhance.music_cleanup else ""
    if audio.mode in ("original", "trending"):
        if original is None:
            # "trending" sin audio original (p. ej. una foto hecha reel): el
            # archivo va sin sonido y el audio se elige al publicar.
            return None, []
        return "aout", [f"[{original}]{clean}{norm}[aout]"]
    if audio.mode == "music_replace":
        return "aout", [f"[{music}]{music_clean}{norm}[aout]"]
    # music_mix: la voz al volumen objetivo y la música 12 dB por debajo.
    if recipe.loudness:
        music_norm = (f"loudnorm=I={LOUDNESS_TARGET_LUFS - MUSIC_UNDER_DB}:"
                      f"TP={LOUDNESS_TRUE_PEAK}:LRA={LOUDNESS_RANGE}")
    else:
        music_norm = f"volume=-{MUSIC_UNDER_DB}dB"
    return "aout", [
        f"[{original}]{clean}{norm}[voz]",
        f"[{music}]{music_clean}{music_norm}[musica]",
        # amix mezcla las dos; duration=first: dura lo que el video;
        # normalize=0: no baja el volumen de cada entrada al mezclar.
        "[voz][musica]amix=inputs=2:duration=first:normalize=0[aout]",
    ]


def _encode(args: list[str], filters: list[str], video_label: str, audio_label: str | None,
            duration: float | None, output: Path) -> None:
    """Junta entradas y filtros en un solo comando de ffmpeg y codifica el MP4."""
    command = list(args) + ["-filter_complex", ";".join(filters), "-map", f"[{video_label}]"]
    if audio_label is not None:
        command += ["-map", f"[{audio_label}]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000"]
    if duration is not None:
        command += ["-t", f"{duration:.3f}"]
    command += [
        "-c:v", "libx264", "-preset", VIDEO_PRESET, "-crf", VIDEO_CRF, "-pix_fmt", "yuv420p",
        # +faststart: el video empieza a verse antes de descargarse completo.
        "-movflags", "+faststart", "-map_metadata", "-1", str(output),
    ]
    run_ffmpeg(command)


def _photo_to_video(recipe: EditRecipe, still: Image.Image, media_dir: Path, output: Path) -> None:
    """Convierte una foto ya editada en un video de PHOTO_REEL_SECONDS (para reels)."""
    with tempfile.TemporaryDirectory() as tmp:
        frame_path = Path(tmp) / "frame.png"
        still.save(frame_path)
        # -loop 1 repite la foto como si fuera un video; -framerate 30 = 30 fps.
        args = ["-loop", "1", "-framerate", "30", "-i", str(frame_path)]
        music_label = None
        if recipe.audio is not None and recipe.audio.music_path:
            # -stream_loop -1: la música se repite si es más corta que el video.
            args += ["-stream_loop", "-1", "-i", str(media_dir / recipe.audio.music_path)]
            music_label = "1:a"
        audio_label, audio_filters = _audio_filters(recipe, None, music_label)
        filters = ["[0:v]format=yuv420p[vout]"] + audio_filters
        _encode(args, filters, "vout", audio_label, PHOTO_REEL_SECONDS, output)


def _edit_video(recipe: EditRecipe, source: Path, media_dir: Path, output: Path) -> None:
    """Edita un video según la receta, en un solo comando de ffmpeg."""
    width, height = recipe.width, recipe.height
    args: list[str] = []
    if recipe.trim is not None:
        # -ss y -t ANTES de -i: se lee solo el fragmento (más rápido).
        args += ["-ss", f"{recipe.trim.start:.3f}", "-t", f"{recipe.trim.duration:.3f}"]
    args += ["-i", str(source)]

    with tempfile.TemporaryDirectory() as tmp:
        next_input = 1
        text_label = None
        if recipe.text is not None:
            layer_path = Path(tmp) / "texto.png"
            render_text_layer(recipe.text, width, height, recipe.target_format).save(layer_path)
            args += ["-i", str(layer_path)]
            text_label = f"{next_input}:v"
            next_input += 1
        caption_label = None
        if recipe.captions:
            args += caption_track_input(recipe.captions, width, height, recipe.trim.duration if recipe.trim
                                        else max(c.end for c in recipe.captions), Path(tmp))
            caption_label = f"{next_input}:v"
            next_input += 1
        music_label = None
        if recipe.audio is not None and recipe.audio.music_path:
            args += ["-stream_loop", "-1", "-i", str(media_dir / recipe.audio.music_path)]
            music_label = f"{next_input}:a"

        # Cadena de video. ffmpeg ya giró el video según la rotación del
        # teléfono, así que el recorte usa el tamaño TAL COMO SE VE.
        before, after = video_enhance_steps(recipe.enhance)
        steps = list(before)
        if recipe.tone is not None:
            # El filtro eq aplica v ** (1 / gamma): gamma = 1 / exponente.
            steps.append(f"eq=gamma={1 / recipe.tone.exponent:.4f}:contrast={recipe.tone.contrast}")
        if recipe.grade is not None:
            steps += recipe.grade.ffmpeg()
        if recipe.framing.mode == "crop":
            x, y, w, h = recipe.framing.crop_box
            steps += [f"crop={w}:{h}:{x}:{y}", f"scale={width}:{height}", *after, "setsar=1"]
            filters = [f"[0:v]{','.join(steps)}[framed]"]
        else:
            # Encajar: [fondo] cubre todo y se difumina; [frente] cabe completo.
            pre = ",".join(steps) + "," if steps else ""
            post = "," + ",".join(after) if after else ""
            filters = [
                f"[0:v]{pre}split[a][b]",
                f"[a]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},boxblur=20:2,eq=brightness=-0.1[fondo]",
                f"[b]scale={width}:{height}:force_original_aspect_ratio=decrease{post}[frente]",
                "[fondo][frente]overlay=(W-w)/2:(H-h)/2,setsar=1[framed]",
            ]
        base = "framed"
        if text_label is not None:
            filters.append(f"[{base}][{text_label}]overlay=0:0[texted]")
            base = "texted"
        if caption_label is not None:
            filters.append(caption_overlay(base, caption_label, height))
            base = "captioned"
        filters.append(f"[{base}]format=yuv420p[vout]")

        original_label = "0:a" if recipe.audio is not None and recipe.audio.mode in (
            "original", "trending", "music_mix") else None
        audio_label, audio_filters = _audio_filters(recipe, original_label, music_label)
        duration = recipe.trim.duration if recipe.trim is not None else None
        _encode(args, filters + audio_filters, "vout", audio_label, duration, output)


# --- 6. Informe en texto ----------------------------------------------------


FORMAT_NAMES = {"image": "foto del feed", "carousel": "carrusel", "reel": "reel", "story": "historia"}
AUDIO_NAMES = {
    "original": "audio original",
    "music_mix": "tu música bajo el audio original",
    "music_replace": "tu música",
    "trending": "audio en tendencia (elígelo al publicar)",
    "none": "sin audio",
}


def describe_recipe(recipe: EditRecipe) -> str:
    """Resumen legible de una receta, para la interfaz o para Hermes."""
    lines = [
        f"{recipe.id} · {recipe.media_id} como {FORMAT_NAMES[recipe.target_format]} "
        f"({recipe.width}x{recipe.height}, {'video' if recipe.output_kind == 'video' else 'foto'})"
    ]
    if recipe.segments:
        lines[0] = (f"{recipe.id} · montaje de {len(recipe.segments)} clips como {FORMAT_NAMES[recipe.target_format]} "
                    f"({recipe.width}x{recipe.height}, {recipe.trim.duration:.1f} s)")
        lines += [f"  {i}. {s.media_id}: {s.trim.start:.1f}–{s.trim.start + s.trim.duration:.1f} s"
                  + (" (foto)" if s.source_kind == "image" else "")
                  for i, s in enumerate(recipe.segments, start=1)]
    else:
        framing = "recortada" if recipe.framing.mode == "crop" else "encajada sobre fondo difuminado"
        lines.append(f"  Encuadre: {framing} (recortar quitaría el {recipe.framing.loss * 100:.0f} %)")
    if recipe.text is not None:
        lines.append(f"  Texto: \"{recipe.text.text}\"")
    if recipe.audio is not None:
        audio = AUDIO_NAMES[recipe.audio.mode]
        if recipe.audio.instruction:
            audio += f": {recipe.audio.instruction}"
        lines.append(f"  Audio: {audio}" + (" · volumen normalizado" if recipe.loudness else ""))
        if recipe.audio.reason:
            lines.append(f"  Por qué este audio: {recipe.audio.reason}")
    if recipe.captions:
        preview = " / ".join(c.text for c in recipe.captions[:2])
        lines.append(f"  Subtítulos de tu voz: {len(recipe.captions)} frases (\"{preview}…\")")
    grades = [g for g in (recipe.grade, *(seg.grade for seg in recipe.segments)) if g is not None]
    if grades:
        kinds = sorted({part for g in grades for part in g.describe().split(", ") if part})
        lines.append(f"  Color (estándar de Genevieve): {', '.join(kinds)}")
    # En un montaje, las mejoras de imagen van por clip: se juntan para contarlas una vez.
    enhances = [e for e in (recipe.enhance, *(seg.enhance for seg in recipe.segments)) if e is not None]
    if enhances:
        summary = Enhance(audio_cleanup=any(e.audio_cleanup for e in enhances),
                          music_cleanup=any(e.music_cleanup for e in enhances),
                          saturation=max(e.saturation for e in enhances),
                          sharpen=max(e.sharpen for e in enhances),
                          stabilize=any(e.stabilize for e in enhances)).describe()
        if summary:
            lines.append(f"  Mejoras (sin inventar nada): {summary}")
    lines += [f"  · {note}" for note in recipe.notes]
    return "\n".join(lines)


def without(recipe: EditRecipe, operation: str) -> EditRecipe:
    """Copia de la receta con una operación apagada (para que la artista la quite).

    Ojo: "crop" no se puede apagar aquí, porque cambia todo el encuadre;
    para eso se vuelve a llamar a plan_edits() con disabled={"crop"}.
    """
    fields = {"trim": {"trim": None}, "tone": {"tone": None},
              "loudness": {"loudness": False}, "text": {"text": None}, "enhance": {"enhance": None},
              "stabilize": {"enhance": replace(recipe.enhance, stabilize=False) if recipe.enhance else None},
              "color": {"grade": None}, "subtitles": {"captions": ()}}
    if operation not in fields:
        raise EditError(f"no se puede apagar '{operation}' en una receta ya hecha; usa plan_edits()")
    return replace(recipe, notes=recipe.notes + (f"{operation}: apagado por la artista",), **fields[operation])
