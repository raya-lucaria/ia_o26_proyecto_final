"""Fundidos de entrada y salida para los videos que edita Genevieve.

Qué hace este módulo:
    Arma los filtros de ffmpeg para que un clip aparezca desde negro (y su
    sonido desde silencio) al empezar, y se apague igual al terminar. Un
    corte seco al final es lo que más delata una edición automática; un
    fundido corto lo suaviza sin cambiar la obra.

Qué NO hace, a propósito:
    - No corre ffmpeg: solo devuelve el texto de los filtros. Así se puede
      probar sin videos y conectarlo después a edits.py sin sorpresas.
    - No inventa nada: un fundido solo oscurece y baja el volumen de lo que
      ya está en el clip.

Reglas:
    1. El fundido dura por defecto medio segundo y nunca más de un segundo.
    2. Nunca dura más de la mitad del clip: así el de entrada y el de salida
       no se enciman.
    3. Una duración imposible (cero, negativa, infinita o que no es número)
       es un error claro, no un video raro.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Medio segundo: se nota sin robarle tiempo a la obra.
DEFAULT_FADE_SECONDS = 0.5
# Más de un segundo ya se siente lento en un reel.
MAX_FADE_SECONDS = 1.0


class FadeError(ValueError):
    """Una duración imposible (cero, negativa o no numérica)."""


@dataclass(frozen=True)
class Fades:
    """Los filtros listos para ffmpeg.

    seconds: los segundos de fundido que de verdad se usan (ya con los topes).
    video:   filtro para -vf; "null" (no hace nada) si no hay fundido.
    audio:   filtro para -af; "anull" si no hay fundido; None si el clip no tiene audio.
    """

    seconds: float
    video: str
    audio: str | None


def _number(value: object, what: str) -> float:
    """Convierte a float o lanza FadeError. True/False no cuentan como números."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FadeError(f"{what} debe ser un número")
    number = float(value)
    if math.isnan(number):
        raise FadeError(f"{what} no es un número válido")
    return number


def fade_filters(duration: float, seconds: float = DEFAULT_FADE_SECONDS, has_audio: bool = True) -> Fades:
    """Filtros de fundido de entrada y salida para un clip de `duration` segundos.

    Ejemplo: un clip de 10 s con el valor por defecto da
        fade=t=in:st=0:d=0.500,fade=t=out:st=9.500:d=0.500
    """
    duration = _number(duration, "la duración del clip")
    if duration <= 0 or math.isinf(duration):
        raise FadeError("la duración del clip debe ser mayor que cero")
    seconds = _number(seconds, "los segundos del fundido")
    if seconds < 0:
        raise FadeError("los segundos del fundido no pueden ser negativos")

    # Los tres topes a la vez: lo pedido, el máximo y la mitad del clip.
    used = min(seconds, MAX_FADE_SECONDS, duration / 2)
    if used == 0:
        # "null" y "anull" son los filtros de ffmpeg que dejan todo igual.
        return Fades(0.0, "null", "anull" if has_audio else None)

    # El fundido de salida empieza justo a tiempo para terminar con el clip.
    out_start = duration - used
    d, st = f"{used:.3f}", f"{out_start:.3f}"
    video = f"fade=t=in:st=0:d={d},fade=t=out:st={st}:d={d}"
    audio = f"afade=t=in:st=0:d={d},afade=t=out:st={st}:d={d}"
    return Fades(used, video, audio if has_audio else None)
