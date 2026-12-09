"""Subtítulos automáticos de la voz del video, sin llenar la memoria del servidor (Paso 32).

Qué hace:
    Escucha la voz del fragmento que se usa (Whisper, local y gratis: nada sale del
    servidor) y la convierte en frases cortas con su tiempo. Los subtítulos solo
    transcriben lo que la artista DIJO: no inventan ni resumen nada.

Por qué no llena la memoria (el servidor tiene 1.8 GB y ffmpeg ya usa ~600 MB):
    1. Whisper corre en un PROCESO APARTE que termina al acabar: toda su memoria
       vuelve al sistema. Nunca está cargado mientras se dibuja un video.
    2. Modelo cuantizado (int8, faster-whisper/CTranslate2): ~4 veces menos memoria
       que el original, con casi la misma precisión.
    3. Se escucha solo el fragmento usado, como audio de 16 kHz en mono (lo que
       Whisper necesita): un minuto pesa ~2 MB.
    4. Búsqueda simple (beam_size=1) y filtro de silencios (VAD): menos memoria y tiempo.
    5. Un candado de archivo: dos transcripciones nunca corren a la vez.
    6. Se guarda en caché (media/analysis/): repetir la edición no vuelve a escuchar.
    Al dibujar, todas las frases forman UNA pista que ffmpeg lee de una en una
    (edits.caption_track): la memoria no crece con el número de frases.

Si Whisper no está instalado o falla, la edición sigue sin subtítulos y lo dice.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from genevieve.media import MediaError, run_ffmpeg

# Modelo: "base" es el punto medio para español (medido en el Paso 32). Se puede cambiar
# con GENEVIEVE_WHISPER_MODEL (p. ej. "tiny" si la memoria aprieta, "small" con más RAM).
DEFAULT_MODEL = "base"
# Cuánto puede tardar una transcripción antes de rendirse (segundos).
TIMEOUT = 600
# Frases: como en los reels, cortas y legibles de un vistazo.
MAX_CHARS = 32          # caracteres por frase (cabe en 1–2 líneas grandes)
MAX_SECONDS = 2.8       # una frase no se queda más de esto en pantalla
PAUSE_SPLIT = 0.5       # un silencio así entre palabras empieza otra frase
MIN_SECONDS = 0.6       # una frase dura al menos esto (para alcanzar a leerla)
CACHE_VERSION = 1


@dataclass(frozen=True)
class Caption:
    """Una frase del subtítulo: de start a end (segundos desde el inicio del fragmento)."""

    start: float
    end: float
    text: str


def model_name() -> str:
    return os.environ.get("GENEVIEVE_WHISPER_MODEL", DEFAULT_MODEL)


def available() -> bool:
    """¿Está instalado Whisper? (Si no, las ediciones siguen sin subtítulos.)"""
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


# --- 1. Escuchar (en un proceso aparte) ---------------------------------------


def _cache_path(media_dir: Path, source: Path, start: float, seconds: float, language: str | None) -> Path:
    digest = hashlib.sha256()
    with open(source, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    key = f"{digest.hexdigest()}:{start:.2f}:{seconds:.2f}:{language}:{model_name()}:{CACHE_VERSION}"
    return Path(media_dir) / "analysis" / f"subtitulos-{hashlib.sha256(key.encode()).hexdigest()[:20]}.json"


def transcribe(source: Path, media_dir: Path, start: float, seconds: float,
               language: str | None = None) -> tuple[Caption, ...]:
    """Las frases de la voz entre start y start+seconds. Lanza MediaError si no se puede."""
    if not available():
        raise MediaError("los subtítulos no están disponibles en este servidor")
    cache = _cache_path(media_dir, source, start, seconds, language)
    if cache.exists():
        return tuple(Caption(**c) for c in json.loads(cache.read_text(encoding="utf-8")))
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / "voz.wav"
        # Solo el fragmento, a 16 kHz en mono: lo que Whisper escucha.
        run_ffmpeg(["-ss", f"{start:.3f}", "-t", f"{seconds:.3f}", "-i", str(source), "-vn",
                    "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio)])
        with open(cache.parent / ".subtitulos.lock", "w") as lock:
            # Candado: si otra transcripción está corriendo, se espera a que termine.
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "genevieve.subtitles", str(audio), language or "", model_name()],
                    capture_output=True, text=True, timeout=TIMEOUT)
            except subprocess.TimeoutExpired as error:
                raise MediaError("la transcripción tardó demasiado") from error
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
    if result.returncode != 0:
        # Solo la última línea del error (nunca datos de la artista).
        tail = (result.stderr.strip().splitlines() or ["sin detalle"])[-1][:200]
        raise MediaError(f"no se pudo transcribir la voz: {tail}")
    words = [tuple(w) for w in json.loads(result.stdout)]
    captions = group_words(words, seconds)
    cache.write_text(json.dumps([vars(c) for c in captions], ensure_ascii=False), encoding="utf-8")
    return captions


def _listen(audio: str, language: str, model: str) -> None:
    """Lo que corre en el proceso aparte: carga Whisper, escucha y escribe las palabras en JSON."""
    from faster_whisper import WhisperModel

    whisper = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=2,
                           download_root=os.environ.get("GENEVIEVE_WHISPER_DIR") or None)
    segments, _ = whisper.transcribe(audio, language=language or None, beam_size=1, vad_filter=True,
                                     word_timestamps=True, condition_on_previous_text=False)
    words = [(round(w.start, 2), round(w.end, 2), w.word.strip())
             for segment in segments for w in (segment.words or []) if w.word.strip()]
    json.dump(words, sys.stdout, ensure_ascii=False)


# --- 2. Partir en frases --------------------------------------------------------


def group_words(words: list[tuple[float, float, str]], total: float) -> tuple[Caption, ...]:
    """Agrupa palabras (inicio, fin, texto) en frases cortas para la pantalla.

    Una frase nueva empieza si la actual ya no cabe (MAX_CHARS), si duraría demasiado
    (MAX_SECONDS), si hay una pausa (PAUSE_SPLIT) o después de un punto.
    """
    captions: list[Caption] = []
    current: list[tuple[float, float, str]] = []

    def close():
        if current:
            start, end = current[0][0], current[-1][1]
            captions.append(Caption(start, end, " ".join(w[2] for w in current)))
            current.clear()

    for word in words:
        if current:
            text = " ".join(w[2] for w in current + [word])
            if (len(text) > MAX_CHARS or word[1] - current[0][0] > MAX_SECONDS
                    or word[0] - current[-1][1] > PAUSE_SPLIT or current[-1][2][-1:] in ".?!…"):
                close()
        current.append(word)
    close()
    # Cada frase dura al menos MIN_SECONDS, sin pisar a la siguiente ni salirse del fragmento.
    fixed = []
    for i, caption in enumerate(captions):
        limit = captions[i + 1].start if i + 1 < len(captions) else total
        end = min(max(caption.end, caption.start + MIN_SECONDS), limit)
        fixed.append(Caption(round(max(caption.start, 0.0), 2), round(max(end, caption.start), 2), caption.text))
    return tuple(c for c in fixed if c.end > c.start)


def shift(captions: tuple[Caption, ...], offset: float) -> tuple[Caption, ...]:
    """Las mismas frases movidas `offset` segundos (para un clip dentro de un montaje)."""
    return tuple(Caption(round(c.start + offset, 2), round(c.end + offset, 2), c.text) for c in captions)


if __name__ == "__main__":
    _listen(sys.argv[1], sys.argv[2], sys.argv[3])
