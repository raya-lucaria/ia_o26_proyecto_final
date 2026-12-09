"""Mapa del video: lo que se puede MEDIR de un video, sin IA generativa (Paso 28).

Por qué existe:
    El modelo veía 4 fotogramas fijos de cada video y con eso adivinaba qué
    fragmento usar: casi siempre el segundo 0 y el centro. No oía el audio ni
    sabía dónde estaba el coro. Este módulo mide el video con ffmpeg y deja al
    modelo ELEGIR entre fragmentos ya analizados. Lo medible lo calcula el
    programa; el modelo decide con evidencia (la idea central de la tesis).

Qué mide (todo con ffmpeg y Python puro: sin dependencias nuevas ni costo):
    - Imagen, 4 veces por segundo y en miniatura: luz (YAVG), movimiento entre
      fotogramas (YDIF), desenfoque (blurdetect) y cambios de toma (scdet).
    - Sonido: volumen por segundo y "golpes" (onsets: subidas bruscas de energía,
      con más peso a los agudos). De los golpes sale el pulso (BPM) y la rejilla
      de tiempos donde conviene cortar.
    - Dónde pasa la acción a lo ancho (movimiento y bordes por columna), para
      reencuadrar a vertical siguiéndola en vez de recortar siempre el centro.

Qué entrega: fragmentos CANDIDATOS (C1…C5) con su inicio, duración, puntaje,
foco horizontal y por qué. El mapa se guarda en media/analysis/ con la huella
del video: se calcula una vez y se reutiliza.

Límites honestos: son medidas, no gusto. "Más energía" no siempre es "mejor
momento"; por eso el modelo (y al final la artista) decide entre candidatos.
"""

from __future__ import annotations

# array: muestras de audio como enteros de 16 bits, sin numpy.
import array
# json: el mapa se guarda en disco para no recalcularlo.
import json
# math: logaritmos y raíces para energía y volumen.
import math
# subprocess: ffmpeg escribe las medidas y el audio en su salida estándar.
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from genevieve.media import MediaError, MediaInfo, ffmpeg_exe

# Versión del análisis: si cambia la forma de medir, los mapas viejos se recalculan.
ANALYSIS_VERSION = 1

# Imagen: fotogramas por segundo que se miden y ancho de la miniatura.
VIDEO_FPS = 4
VIDEO_WIDTH = 160
# Umbral de scdet (0–100) para contar un cambio de toma.
SCENE_THRESHOLD = 10.0
# Saliencia: miniaturas en gris de este tamaño, 2 por segundo.
SALIENCY_FPS = 2
SALIENCY_SIZE = (64, 36)

# Audio: frecuencia de muestreo del análisis y tamaño de cada ventana (~23 ms).
AUDIO_RATE = 11025
HOP = 256
# Pulsos posibles (BPM) y cuánto debe destacar el pulso para considerarlo claro.
TEMPO_RANGE = (70.0, 180.0)
TEMPO_CONFIDENCE = 1.25

# Candidatos: duraciones que se prueban (s), cuántos se entregan y cuánto pueden traslaparse.
CANDIDATE_SECONDS = (3.0, 5.0, 8.0)
MAX_CANDIDATES = 5
MAX_OVERLAP = 0.3
# Movimiento mediano (YDIF en la miniatura) a partir del cual el video se ve "movido".
SHAKY_MOTION = 7.0


@dataclass(frozen=True)
class Candidate:
    """Un fragmento del video que vale la pena considerar."""

    id: str            # "C1", "C2"…
    start: float       # segundo de inicio
    seconds: float     # duración
    score: float       # 0 a 1
    focus_x: float     # dónde está la acción a lo ancho (0 = izquierda, 1 = derecha)
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class VideoMap:
    """Lo medido de un video (ver el docstring del módulo)."""

    version: int
    media_id: str
    sha256: str
    duration: float
    has_audio: bool
    tempo: float | None              # BPM, si el pulso es claro
    beats: tuple[float, ...]         # segundos de cada golpe del pulso
    scene_cuts: tuple[float, ...]    # segundos donde cambia la toma
    loudest: tuple[float, float] | None  # ventana de 4 s con más volumen
    shaky: bool                      # ¿conviene estabilizar?
    brightness: float                # luz media, 0 a 1
    candidates: tuple[Candidate, ...]

    def candidate(self, candidate_id: str) -> Candidate | None:
        return next((c for c in self.candidates if c.id == candidate_id.strip().upper()), None)


# --- 1. Medir ---------------------------------------------------------------


def _frame_metrics(path: Path) -> list[dict[str, float]]:
    """Una fila por fotograma medido: t, luz, movimiento, desenfoque y cambio de toma."""
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", str(path), "-an",
         "-vf", f"fps={VIDEO_FPS},scale={VIDEO_WIDTH}:-2,scdet=t={SCENE_THRESHOLD},signalstats,blurdetect,"
                "metadata=mode=print:file=-",
         "-f", "null", "-"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise MediaError(f"no se pudo medir el video {path.name}")
    rows: list[dict[str, float]] = []
    for line in result.stdout.splitlines():
        if line.startswith("frame:"):
            rows.append({"t": float(line.rsplit("pts_time:", 1)[1])})
        elif rows and "=" in line:
            key, value = line.split("=", 1)
            name = {"lavfi.signalstats.YAVG": "light", "lavfi.signalstats.YDIF": "motion",
                    "lavfi.blur": "blur", "lavfi.scd.score": "scene"}.get(key)
            if name:
                try:
                    rows[-1][name] = float(value)
                except ValueError:
                    pass
    return rows


def _audio_samples(path: Path) -> array.array | None:
    """El audio en mono a AUDIO_RATE, como enteros de 16 bits (None si no tiene)."""
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", str(path), "-vn",
         "-ac", "1", "-ar", str(AUDIO_RATE), "-f", "s16le", "pipe:1"],
        capture_output=True,
    )
    if result.returncode != 0 or len(result.stdout) < AUDIO_RATE:
        return None
    samples = array.array("h")
    samples.frombytes(result.stdout[: len(result.stdout) // 2 * 2])
    return samples


def _onsets(samples: array.array) -> list[float]:
    """Fuerza de los golpes por ventana: cuánto SUBE la energía de los agudos.

    La primera diferencia (x[n] - x[n-1]) resalta los agudos (baquetas, ataques
    de guitarra, consonantes); el logaritmo iguala golpes fuertes y suaves.
    """
    energies = []
    for start in range(0, len(samples) - HOP, HOP):
        chunk = samples[start:start + HOP + 1]
        energies.append(math.log1p(sum((b - a) * (b - a) for a, b in zip(chunk, chunk[1:])) / HOP))
    return [0.0] + [max(0.0, b - a) for a, b in zip(energies, energies[1:])]


def _tempo_and_beats(onsets: list[float], duration: float) -> tuple[float | None, tuple[float, ...]]:
    """El pulso (BPM) por autocorrelación de los golpes y la rejilla de golpes que mejor encaja."""
    rate = AUDIO_RATE / HOP  # ventanas por segundo
    low = max(1, round(60 * rate / TEMPO_RANGE[1]))
    high = round(60 * rate / TEMPO_RANGE[0])
    if len(onsets) < high * 4:
        return None, ()
    scores = {}
    for lag in range(low, high + 1):
        value = sum(a * b for a, b in zip(onsets, onsets[lag:])) / (len(onsets) - lag)
        # Preferencia suave por pulsos cercanos a 110 BPM: evita elegir la mitad o el doble.
        bpm = 60 * rate / lag
        scores[lag] = value * math.exp(-0.5 * (math.log2(bpm / 110.0) / 0.9) ** 2)
    best = max(scores, key=scores.get)
    mean = sum(scores.values()) / len(scores)
    if mean <= 0 or scores[best] / mean < TEMPO_CONFIDENCE:
        return None, ()
    # El intervalo exacto cae entre dos ventanas: una parábola por los tres puntos del pico
    # lo afina. Sin esto, 120 BPM salía como 117.5 y los cortes se desfasaban con el tiempo.
    period = float(best)
    if best - 1 in scores and best + 1 in scores:
        left, centre, right = scores[best - 1], scores[best], scores[best + 1]
        curve = left - 2 * centre + right
        if curve < 0:
            period += 0.5 * (left - right) / curve
    # Fase: el desfase que junta más fuerza de golpe sobre la rejilla.
    count = int((len(onsets) - 1) / period)

    def strength(offset: float) -> float:
        return sum(onsets[round(offset + k * period)] for k in range(count) if round(offset + k * period) < len(onsets))

    phase = max((o / 4 for o in range(int(period * 4))), key=strength)
    beats = tuple(round((phase + k * period) / rate, 3) for k in range(count + 1)
                  if (phase + k * period) / rate <= duration)
    return round(60 * rate / period, 1), beats


def _loudness_per_second(samples: array.array) -> list[float]:
    """Volumen de cada segundo en dBFS (−90 = silencio)."""
    values = []
    for start in range(0, len(samples), AUDIO_RATE):
        chunk = samples[start:start + AUDIO_RATE]
        rms = math.sqrt(sum(x * x for x in chunk) / max(1, len(chunk))) / 32768
        values.append(20 * math.log10(rms) if rms > 0 else -90.0)
    return values


def _saliency_columns(path: Path) -> list[tuple[float, list[float]]]:
    """Por miniatura en gris: (segundo, peso de cada columna) según movimiento y bordes."""
    width, height = SALIENCY_SIZE
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", str(path), "-an",
         "-vf", f"fps={SALIENCY_FPS},scale={width}:{height},format=gray", "-f", "rawvideo", "pipe:1"],
        capture_output=True,
    )
    if result.returncode != 0:
        return []
    size = width * height
    frames = [result.stdout[i:i + size] for i in range(0, len(result.stdout) - size + 1, size)]
    columns, previous = [], None
    for index, frame in enumerate(frames):
        weights = [0.0] * width
        for y in range(height):
            row = frame[y * width:(y + 1) * width]
            for x in range(1, width):
                weights[x] += abs(row[x] - row[x - 1])  # bordes: donde hay forma
            if previous is not None:
                old = previous[y * width:(y + 1) * width]
                for x in range(width):
                    weights[x] += 2 * abs(row[x] - old[x])  # movimiento: donde pasa algo
        columns.append((index / SALIENCY_FPS, weights))
        previous = frame
    return columns


# --- 2. Elegir candidatos ---------------------------------------------------


def _normalize(values: list[float]) -> list[float]:
    low, high = min(values, default=0.0), max(values, default=0.0)
    return [0.5] * len(values) if high - low < 1e-9 else [(v - low) / (high - low) for v in values]


def _window(values: list[float], start: float, seconds: float, per_second: float) -> list[float]:
    first = int(start * per_second)
    return values[first:max(first + 1, int((start + seconds) * per_second))]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _focus(columns: list[tuple[float, list[float]]], start: float, seconds: float) -> float:
    """El centro de la acción a lo ancho dentro de la ventana (0.5 si no se sabe)."""
    totals = [0.0] * SALIENCY_SIZE[0]
    for t, weights in columns:
        if start <= t < start + seconds:
            totals = [a + b for a, b in zip(totals, weights)]
    mass = sum(totals)
    if mass <= 0:
        return 0.5
    centre = sum(x * w for x, w in enumerate(totals)) / mass / (SALIENCY_SIZE[0] - 1)
    return round(min(0.85, max(0.15, centre)), 2)


def _candidates(duration: float, frames: list[dict[str, float]], loudness: list[float] | None,
                onsets: list[float] | None, beats: tuple[float, ...], cuts: tuple[float, ...],
                columns: list[tuple[float, list[float]]]) -> tuple[Candidate, ...]:
    light = [f.get("light", 128.0) / 255 for f in frames]
    blur = _normalize([f.get("blur", 0.0) for f in frames])
    motion = _normalize([f.get("motion", 0.0) for f in frames])
    loud = _normalize(loudness) if loudness else None
    punch = _normalize(onsets) if onsets else None
    rate = AUDIO_RATE / HOP

    # Dónde puede empezar un fragmento: en los golpes del pulso, en los cambios de toma
    # y, si no hay pulso, cada medio segundo.
    starts = sorted(set([0.0, *cuts, *(beats or [i / 2 for i in range(int(duration * 2))])]))
    options = []
    for seconds in CANDIDATE_SECONDS:
        if seconds > duration:
            continue
        for start in starts:
            if start + seconds > duration + 0.05:
                break
            parts = {
                "sharp": 1 - _mean(_window(blur, start, seconds, VIDEO_FPS)),
                "light": 1 - min(1.0, abs(_mean(_window(light, start, seconds, VIDEO_FPS)) - 0.5) / 0.3),
                "life": _mean(_window(motion, start, seconds, VIDEO_FPS)),
            }
            weights = {"sharp": 0.25, "light": 0.2, "life": 0.15}
            if loud is not None and punch is not None:
                parts["energy"] = _mean(_window(loud, start, seconds, 1))
                parts["punch"] = _mean(_window(punch, start, seconds, rate))
                weights.update(energy=0.25, punch=0.15)
            score = sum(parts[k] * w for k, w in weights.items()) / sum(weights.values())
            # Un fragmento que cruza un cambio de toma a la mitad se siente cortado.
            if any(start + 0.5 < cut < start + seconds - 0.5 for cut in cuts):
                score -= 0.08
            options.append((score, start, seconds, parts))

    chosen: list[tuple[float, float, float, dict]] = []
    for option in sorted(options, key=lambda o: -o[0]):
        _, start, seconds, _ = option
        overlaps = any(min(start + seconds, s + d) - max(start, s) > MAX_OVERLAP * min(seconds, d)
                       for _, s, d, _ in chosen)
        if not overlaps:
            chosen.append(option)
        if len(chosen) == MAX_CANDIDATES:
            break
    chosen.sort(key=lambda o: o[1])  # en el orden del video

    names = {"energy": "sonido con energía", "punch": "golpes marcados", "sharp": "nítido",
             "light": "buena luz", "life": "con movimiento"}
    result = []
    for number, (score, start, seconds, parts) in enumerate(chosen, start=1):
        good = [names[k] for k, v in sorted(parts.items(), key=lambda kv: -kv[1]) if v >= 0.6][:3]
        issues = [text for key, text in (("sharp", "algo borroso"), ("light", "luz difícil")) if parts[key] < 0.35]
        result.append(Candidate(f"C{number}", round(start, 2), round(seconds, 2), round(max(0.0, score), 2),
                                _focus(columns, start, seconds), tuple(good + issues)))
    return tuple(result)


# --- 3. Calcular o leer el mapa ---------------------------------------------


def _cache_path(info: MediaInfo, media_dir: Path) -> Path:
    return Path(media_dir) / "analysis" / f"{info.id}.json"


def analyze_video(info: MediaInfo, media_dir: str | Path) -> VideoMap:
    """El mapa del video: lo lee de disco si ya se calculó para este mismo archivo.

    También acepta una pista de audio: entonces solo mide el sonido y el pulso
    (sirve para cortar el reel al ritmo de esa música).
    """
    if info.kind not in ("video", "audio"):
        raise MediaError(f"{info.id} no es un video ni una pista de audio")
    media_dir = Path(media_dir)
    cache = _cache_path(info, media_dir)
    if cache.exists():
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
            if data.get("version") == ANALYSIS_VERSION and data.get("sha256") == info.sha256:
                return _from_dict(data)
        except (ValueError, KeyError, TypeError):
            pass  # Un mapa dañado se vuelve a calcular.

    source = media_dir / info.working_path
    duration = float(info.duration_seconds or 0.0)
    frames = _frame_metrics(source) if info.kind == "video" else []
    if info.kind == "video" and not frames:
        raise MediaError(f"no se pudo medir el video {info.id}")
    cuts = tuple(round(f["t"], 2) for f in frames if f.get("scene", 0.0) >= SCENE_THRESHOLD and f["t"] > 0.3)
    samples = _audio_samples(source) if (info.kind == "audio" or info.has_audio) else None
    loudness = onsets = None
    tempo, beats, loudest = None, (), None
    if samples is not None:
        loudness = _loudness_per_second(samples)
        onsets = _onsets(samples)
        tempo, beats = _tempo_and_beats(onsets, duration)
        if len(loudness) >= 4:
            peak = max(range(len(loudness) - 3), key=lambda s: sum(loudness[s:s + 4]))
            loudest = (float(peak), float(min(duration, peak + 4)))
    motions = sorted(f.get("motion", 0.0) for f in frames) or [0.0]
    video_map = VideoMap(
        version=ANALYSIS_VERSION, media_id=info.id, sha256=info.sha256, duration=duration,
        has_audio=samples is not None, tempo=tempo, beats=beats, scene_cuts=cuts, loudest=loudest,
        shaky=motions[len(motions) // 2] >= SHAKY_MOTION and len(cuts) < max(1, duration / 4),
        brightness=round(_mean([f.get("light", 128.0) for f in frames]) / 255, 3),
        candidates=_candidates(duration, frames, loudness, onsets, beats, cuts, _saliency_columns(source))
        if frames else (),
    )
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(asdict(video_map), ensure_ascii=False), encoding="utf-8")
    return video_map


def _from_dict(data: dict) -> VideoMap:
    return VideoMap(
        version=data["version"], media_id=data["media_id"], sha256=data["sha256"], duration=data["duration"],
        has_audio=data["has_audio"], tempo=data["tempo"], beats=tuple(data["beats"]),
        scene_cuts=tuple(data["scene_cuts"]), loudest=tuple(data["loudest"]) if data["loudest"] else None,
        shaky=data["shaky"], brightness=data["brightness"],
        candidates=tuple(Candidate(**{**c, "reasons": tuple(c["reasons"])}) for c in data["candidates"]),
    )


# --- 4. Ritmo: cortes que caen en el golpe ----------------------------------


def snap_to_beat(seconds: float, beats: tuple[float, ...]) -> float:
    """El golpe más cercano a `seconds` (el mismo valor si no hay pulso)."""
    return min(beats, key=lambda b: abs(b - seconds)) if beats else seconds


def beat_length(seconds: float, tempo: float | None, minimum: float = 1.0) -> float:
    """Una duración redondeada a golpes completos (de 2 en 2 si caben), para que el corte caiga a tiempo."""
    if not tempo:
        return seconds
    beat = 60.0 / tempo
    # Redondeo "hacia arriba en el medio" (round() de Python redondea 2.5 a 2: poco predecible).
    count = max(1, math.floor(seconds / beat + 0.5))
    if count >= 4:
        count = 2 * math.floor(count / 2 + 0.5)  # frases de 2 golpes: se sienten más naturales
    while count * beat < minimum:
        count += 1
    return round(count * beat, 3)


# --- 5. En texto, para el modelo --------------------------------------------


def describe_map(video_map: VideoMap) -> str:
    """El mapa en pocas líneas, con los candidatos listos para usar en un montaje."""
    lines = [f"Mapa de {video_map.media_id} ({video_map.duration:.1f} s, medido por Genevieve, no adivinado):"]
    if video_map.tempo:
        lines.append(f"  Pulso: ~{video_map.tempo:g} BPM, {len(video_map.beats)} golpes. Los cortes caerán en el golpe.")
    elif video_map.has_audio:
        lines.append("  Pulso: no hay un ritmo claro (voz, ambiente o música libre).")
    else:
        lines.append("  Sin sonido propio.")
    if video_map.loudest:
        lines.append(f"  Sonido más fuerte: {video_map.loudest[0]:g}–{video_map.loudest[1]:g} s (posible coro o clímax).")
    if video_map.scene_cuts:
        lines.append("  Cambios de toma: " + ", ".join(f"{c:g} s" for c in video_map.scene_cuts[:12]))
    lines.append(f"  Luz media: {round(video_map.brightness * 100)} %" + (" · se ve movido: se estabilizará" if video_map.shaky else ""))
    lines.append("Fragmentos candidatos (úsalos en assemble_reel como {\"media_id\": …, \"candidate\": \"C1\"}; "
                 "el mejor gancho va primero):")
    for c in video_map.candidates:
        why = ", ".join(c.reasons) or "sin rasgos destacados"
        lines.append(f"  {c.id} · {c.start:g}–{c.start + c.seconds:g} s ({c.seconds:g} s) · puntaje {c.score:.2f} · "
                     f"{why} · acción en x={c.focus_x:g}")
    return "\n".join(lines)
