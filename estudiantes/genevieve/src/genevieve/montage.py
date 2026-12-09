"""Montaje: varios clips en un solo reel, con su receta (pendiente desde el brief de identidad).

El flujo que pidió la autora:
    La artista sube varios clips (un ensayo, un concierto), los guarda en
    su biblioteca y, cuando quiere, elige algunos para un reel. Genevieve
    decide el fragmento de cada uno, el orden, el texto y el audio, y deja
    el reel como propuesta. Los originales nunca se tocan.

Cómo se arma (reutilizando edits.py, sin duplicar su lógica):
    1. PLANEAR (plan_montage): cada clip se planea con plan_edits() como
       reel (mismo encuadre, mismo tono, mismas reglas) y se le asigna su
       fragmento. El total no puede pasar de lo que admite un reel (30 s).
    2. DIBUJAR (render_montage), con ffmpeg:
       a. cada clip se normaliza al MISMO formato (1080x1920, 30 cuadros
          por segundo, sonido estéreo a 48 kHz; un clip sin sonido recibe
          silencio, y una foto se muestra unos segundos);
       b. se unen en orden (filtro concat) y, en la misma pasada,
       c. sobre el reel entero se ponen UNA vez el texto, el audio elegido
          y la normalización de volumen (las mismas funciones de edits.py).

La procedencia de CADA clip queda en la receta (Segment): los guardrails
revisan todos (proposals.check_proposal), así que un clip bloqueado por un
límite no puede esconderse dentro de un montaje.

No usa ningún modelo de lenguaje.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# tempfile: carpeta para los clips normalizados (se borra al terminar).
import tempfile

# dataclass: lo que se elige de cada clip.
from dataclasses import dataclass, replace

# Path representa una ruta de archivo.
from pathlib import Path

from genevieve.edits import (
    ENHANCE_SATURATION,
    MAX_DURATION_SECONDS,
    VIDEO_CRF,
    VIDEO_PRESET,
    AudioPlan,
    EditError,
    EditRecipe,
    Enhance,
    Segment,
    TextOverlay,
    Trim,
    _audio_filters,
    _encode,
    caption_overlay,
    caption_track_input,
    find_font,
    plan_edits,
    render_text_layer,
    video_enhance_steps,
)
from genevieve.color_grade import Look, StyleTarget, common_brightness, plan_grade
from genevieve.color_grade import current_strength
from genevieve.media import MediaInfo, run_ffmpeg
from genevieve.subtitles import Caption, shift

# Entre 2 y 10 clips por montaje.
MIN_CLIPS, MAX_CLIPS = 2, 10

# Duración por defecto de cada fragmento: un video, 5 s; una foto, 3 s.
DEFAULT_VIDEO_SECONDS = 5.0
DEFAULT_PHOTO_SECONDS = 3.0
MIN_SEGMENT_SECONDS = 1.0

# Cuadros por segundo del montaje (todos los clips se llevan a esta cadencia).
FPS = 30

# Por debajo de este lado corto (en píxeles), un clip se ve borroso en un reel de 1080x1920.
LOW_RESOLUTION = 720

MONTAGE_AUDIO_MODES = frozenset({"original", "music_mix", "music_replace", "trending", "none"})


@dataclass(frozen=True)
class ClipChoice:
    """Lo que se elige de un clip: desde qué segundo, cuántos segundos y dónde mirar."""

    media: MediaInfo
    trim_start: float = 0.0
    seconds: float | None = None
    focus: tuple[float, float] = (0.5, 0.5)
    stabilize: bool = False   # el mapa del video dice que se ve movido (Paso 28)
    look: Look | None = None  # el color medido de ESTE fragmento (Paso 30)
    captions: tuple[Caption, ...] = ()  # la voz de ESTE fragmento, desde su inicio (Paso 32)


def plan_montage(clips: list[ClipChoice], *, text: str | None = None, audio_mode: str | None = None,
                 music: MediaInfo | None = None, audio_reason: str | None = None,
                 trending_instruction: str | None = None, style: StyleTarget | None = None) -> EditRecipe:
    """Planea (sin dibujar) un reel hecho de varios clips. Falla con EditError si no se puede."""
    if not MIN_CLIPS <= len(clips) <= MAX_CLIPS:
        raise EditError(f"un montaje lleva entre {MIN_CLIPS} y {MAX_CLIPS} clips")
    segments: list[Segment] = []
    # Igualar el reel (Paso 30): todos los clips hacia la MISMA luz y el mismo estándar de color.
    looks = [c.look for c in clips if c.look is not None]
    shared_light = common_brightness(looks, style) if looks else None
    for clip in clips:
        info = clip.media
        if info.kind not in ("video", "image"):
            raise EditError(f"{info.id} es '{info.kind}': un montaje solo lleva videos y fotos")
        # El mismo plan de siempre para un reel: encuadre y tono iguales a una edición normal.
        base = plan_edits(info, "reel", focus=clip.focus, trim_start=clip.trim_start,
                          disabled=frozenset({"text", "loudness"}), audio_mode="none", stabilize=clip.stabilize)
        if info.kind == "video":
            start = base.trim.start if base.trim is not None else clip.trim_start
            available = (info.duration_seconds or 0) - start
            seconds = min(clip.seconds or DEFAULT_VIDEO_SECONDS, available)
        else:
            start, seconds = 0.0, clip.seconds or DEFAULT_PHOTO_SECONDS
        if seconds < MIN_SEGMENT_SECONDS:
            raise EditError(f"{info.id}: desde el segundo {clip.trim_start:.1f} queda menos de "
                            f"{MIN_SEGMENT_SECONDS:.0f} s de video")
        segments.append(Segment(
            media_id=info.id, source_sha256=info.sha256, source_path=info.working_path,
            source_kind=info.kind, has_audio=bool(info.kind == "video" and info.has_audio),
            trim=Trim(start=round(start, 3), duration=round(seconds, 3)),
            # Con el color medido, la luz la iguala el color (gamma común) y no la corrección de tono.
            framing=base.framing, tone=None if clip.look is not None else base.tone,
            enhance=replace(base.enhance, saturation=1.0) if clip.look is not None and base.enhance else base.enhance,
            grade=(plan_grade(clip.look, style, current_strength(montage=True), match_brightness=shared_light)
                   if clip.look is not None else None),
        ))
    total = round(sum(s.trim.duration for s in segments), 3)
    limit = MAX_DURATION_SECONDS["reel"]
    if total > limit:
        raise EditError(f"el montaje dura {total:.1f} s; un reel admite hasta {limit:.0f} s")

    # Audio del reel entero.
    any_sound = any(s.has_audio for s in segments)
    mode = audio_mode or ("music_replace" if music else "original" if any_sound else "none")
    if mode not in MONTAGE_AUDIO_MODES:
        raise EditError(f"modo de audio desconocido: {mode!r}")
    if mode in ("music_mix", "music_replace") and music is None:
        raise EditError(f"el modo '{mode}' necesita una pista de música")
    # La música puede ser una pista de audio o el SONIDO de un video (la canción en vivo
    # de un clip, que la artista quiere de fondo en todo el reel).
    if music is not None and not (music.kind == "audio" or (music.kind == "video" and music.has_audio)):
        raise EditError(f"{music.id} no tiene sonido que usar como música")
    # Si ese video también es un clip del reel, su sonido arranca donde arranca el clip.
    music_start = next((s.trim.start for s in segments if music is not None and s.media_id == music.id), 0.0)
    notes = [f"montaje de {len(segments)} clips, {total:.1f} s"]
    # Subtítulos (Paso 32): las frases de cada clip, movidas a donde empieza ese clip en el reel.
    captions: list[Caption] = []
    offset = 0.0
    for clip, segment in zip(clips, segments):
        inside = [c for c in clip.captions if c.start < segment.trim.duration]
        captions += shift(tuple(Caption(c.start, min(c.end, segment.trim.duration), c.text) for c in inside), offset)
        offset += segment.trim.duration
    # Un clip pequeño se agranda para llenar el reel y se ve borroso: la artista debe saberlo.
    for clip in clips:
        if clip.media.width and clip.media.height and min(clip.media.width, clip.media.height) < LOW_RESOLUTION:
            notes.append(f"{clip.media.id} es de baja resolución ({clip.media.width}x{clip.media.height}): "
                         "en el reel se verá menos nítido; súbelo en su tamaño original si puedes")
    if mode == "music_mix" and not any_sound:
        # Ningún clip trae sonido: no hay nada con qué mezclar la música.
        mode = "music_replace"
        notes.append("audio: ningún clip trae sonido, así que va solo tu música")
    if mode == "original" and not any_sound:
        mode = "none"
        notes.append("audio: ningún clip trae sonido, así que el reel va sin sonido")
    audio = AudioPlan(
        mode=mode,
        music_media_id=music.id if music and mode.startswith("music") else None,
        music_path=music.working_path if music and mode.startswith("music") else None,
        instruction=trending_instruction if mode == "trending" else None,
        reason=audio_reason,
        music_start=music_start if music and mode.startswith("music") else 0.0,
    )
    if captions and mode not in ("original", "trending", "music_mix"):
        captions = []
        notes.append("subtítulos: no van, porque el reel no lleva la voz original")
    first = segments[0]
    return EditRecipe(
        media_id=first.media_id, source_sha256=first.source_sha256, source_kind="video",
        source_path=first.source_path, target_format="reel", output_kind="video",
        width=base.width, height=base.height, framing=first.framing,
        trim=Trim(start=0.0, duration=total), tone=None, loudness=mode != "none",
        text=TextOverlay(text=text.strip(), font_path=find_font(text)) if text and text.strip() else None,
        audio=audio, notes=tuple(notes),
        segments=tuple(segments),
        # El audio se limpia una vez, sobre el reel entero: el sonido propio de los clips y,
        # si la "música" es el sonido de un video, también esa grabación.
        enhance=Enhance(audio_cleanup=any_sound and mode in ("original", "trending", "music_mix"),
                        music_cleanup=bool(music is not None and music.kind == "video" and mode.startswith("music")),
                        saturation=ENHANCE_SATURATION),
        captions=tuple(captions),
    )


def _segment_command(segment: Segment, recipe: EditRecipe, media_dir: Path, output: Path) -> list[str]:
    """El comando de ffmpeg que normaliza UN clip al formato común del montaje."""
    width, height, seconds = recipe.width, recipe.height, segment.trim.duration
    source = str(media_dir / segment.source_path)
    if segment.source_kind == "image":
        # Una foto se repite como video durante sus segundos.
        args = ["-loop", "1", "-t", f"{seconds:.3f}", "-i", source]
    else:
        args = ["-ss", f"{segment.trim.start:.3f}", "-t", f"{seconds:.3f}", "-i", source]
    if segment.has_audio:
        audio_input = "0:a"
    else:
        # Sin sonido propio: "silencio", para que todos los clips tengan la misma pista. Es ruido a
        # −100 dB (inaudible) y no ceros exactos: con unos segundos de ceros, la normalización de
        # volumen (loudnorm) divide entre cero y deja el audio en NaN (Paso 28).
        args += ["-f", "lavfi", "-t", f"{seconds:.3f}", "-i", "anoisesrc=r=48000:a=0.00001:c=white,aformat=channel_layouts=stereo"]
        audio_input = "1:a"

    before, after = video_enhance_steps(segment.enhance)
    # Una foto no tiembla: la estabilización solo va en video.
    steps = list(before) if segment.source_kind == "video" else []
    if segment.tone is not None:
        steps.append(f"eq=gamma={1 / segment.tone.exponent:.4f}:contrast={segment.tone.contrast}")
    if segment.grade is not None:
        steps += segment.grade.ffmpeg()
    if segment.framing.mode == "crop":
        x, y, w, h = segment.framing.crop_box
        steps += [f"crop={w}:{h}:{x}:{y}", f"scale={width}:{height}", *after]
        video = [f"[0:v]{','.join(steps)},setsar=1,fps={FPS},format=yuv420p[v]"]
    else:
        pre = ",".join(steps) + "," if steps else ""
        post = "," + ",".join(after) if after else ""
        video = [
            f"[0:v]{pre}split[a][b]",
            f"[a]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=20:2,eq=brightness=-0.1[fondo]",
            f"[b]scale={width}:{height}:force_original_aspect_ratio=decrease{post}[frente]",
            f"[fondo][frente]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={FPS},format=yuv420p[v]",
        ]
    audio = [f"[{audio_input}]aresample=48000,aformat=channel_layouts=stereo[a_out]"]
    return args + [
        "-filter_complex", ";".join(video + audio), "-map", "[v]", "-map", "[a_out]",
        "-t", f"{seconds:.3f}", "-c:v", "libx264", "-preset", VIDEO_PRESET, "-crf", VIDEO_CRF,
        # Audio intermedio SIN comprimir (PCM): al unir las partes copiando, el AAC dejaba muestras
        # de arranque en cada unión y la normalización de volumen terminaba en NaN (Paso 28).
        "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(output),
    ]


def render_montage(recipe: EditRecipe, media_dir: Path, output: Path) -> None:
    """Dibuja el montaje: normaliza cada clip, los une y aplica texto y audio una sola vez."""
    media_dir = Path(media_dir)
    for segment in recipe.segments:
        if not (media_dir / segment.source_path).exists():
            raise EditError(f"no existe la copia de trabajo {segment.source_path}")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # a. Cada clip al formato común.
        parts = []
        for i, segment in enumerate(recipe.segments):
            part = tmp / f"clip_{i:02d}.mkv"  # MKV: admite H.264 con audio PCM
            run_ffmpeg(_segment_command(segment, recipe, media_dir, part))
            parts.append(part)
        # b. Unirlos en orden COPIANDO (concat demuxer), sin volver a decodificarlos. Antes se
        #    unían con el filtro concat, que decodifica todos los clips a la vez: con 3 o más
        #    clips de 1080x1920 el servidor se quedaba sin memoria y ffmpeg moría (Paso 28).
        #    Se puede copiar porque el paso (a) dejó a todos con el mismo códec, tamaño, fps y audio.
        listing = tmp / "clips.txt"
        listing.write_text("".join(f"file '{part.name}'\n" for part in parts), encoding="utf-8")
        joined_path = tmp / "unidos.mkv"
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined_path)])
        # c. El audio en su propia pasada (limpieza, música y volumen) y luego el video con ese audio.
        #    Juntos en un solo comando, la normalización de volumen terminaba en NaN cuando además se
        #    codificaba el video de 1080x1920; por separado funciona y cada pasada usa menos memoria.
        duration = recipe.trim.duration
        audio_args: list[str] = ["-i", str(joined_path)]
        music_label = None
        if recipe.audio is not None and recipe.audio.music_path:
            if recipe.audio.music_start:
                audio_args += ["-ss", f"{recipe.audio.music_start:.3f}"]
            audio_args += ["-stream_loop", "-1", "-i", str(media_dir / recipe.audio.music_path)]
            music_label = "1:a"
        any_sound = any(s.has_audio for s in recipe.segments)
        original = "acat" if any_sound and recipe.audio is not None and recipe.audio.mode in (
            "original", "trending", "music_mix") else None
        audio_label, audio_filters = _audio_filters(recipe, original, music_label)
        audio_path = None
        if audio_label is not None:
            # Al copiar, cada unión arrastra marcas de tiempo propias: se rehacen limpias.
            prefix = ["[0:a]aresample=48000:async=1,asetpts=N/SR/TB[acat]"] if original else []
            audio_path = tmp / "audio.wav"
            run_ffmpeg(audio_args + ["-filter_complex", ";".join(prefix + audio_filters),
                                     "-map", f"[{audio_label}]", "-t", f"{duration:.3f}",
                                     "-ar", "48000", "-c:a", "pcm_s16le", str(audio_path)])
        # Video: una sola pasada sobre UN video (memoria constante), con el texto encima.
        args: list[str] = ["-i", str(joined_path)]
        filters = ["[0:v]setpts=PTS-STARTPTS,format=yuv420p,setsar=1[vcat]"]
        next_input = 1
        if recipe.text is not None:
            layer = tmp / "texto.png"
            render_text_layer(recipe.text, recipe.width, recipe.height, recipe.target_format).save(layer)
            args += ["-i", str(layer)]
            filters.append(f"[vcat][{next_input}:v]overlay=0:0[texted]")
            next_input += 1
            base = "texted"
        else:
            base = "vcat"
        if recipe.captions:
            # Una sola pista de subtítulos (una imagen a la vez): memoria constante (Paso 32).
            args += caption_track_input(recipe.captions, recipe.width, recipe.height, duration, tmp)
            filters.append(caption_overlay(base, f"{next_input}:v", recipe.height))
            next_input += 1
            base = "captioned"
        # fps fija los 30 cuadros por segundo antes de codificar (Paso 36): al poner encima la
        # pista de subtítulos, ffmpeg perdía el ritmo del video unido (MKV) y libx264 suponía
        # 1000 cuadros por segundo; marcaba el MP4 como nivel 6.1 y el iPhone no lo reproducía.
        filters.append(f"[{base}]fps={FPS},format=yuv420p[vout]")
        final_audio = None
        if audio_path is not None:
            args += ["-i", str(audio_path)]
            filters.append(f"[{next_input}:a]anull[aout]")
            final_audio = "aout"
        _encode(args, filters, "vout", final_audio, duration, output)
