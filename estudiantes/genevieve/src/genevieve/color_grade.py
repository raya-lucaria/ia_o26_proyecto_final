"""Estándar de color de Genevieve: medir el "look" de un clip y corregirlo hacia una meta (Paso 30).

Por qué existe:
    La única corrección de imagen era el brillo. Un clip azulado junto a uno cálido,
    o uno lavado junto a uno contrastado, hacían que el reel se viera disparejo y
    poco profesional. Aquí se mide cada clip (en el fragmento EXACTO que se usa) y se
    calcula una corrección hacia una meta común: el estándar de Genevieve, ajustado
    al estilo de cada artista (StyleTarget).

Qué corrige (filtros documentados de ffmpeg; nada se inventa):
    - balance de blancos: quita la dominante de color ("mundo gris": ganancia por canal);
    - contraste: estira un clip lavado, sin quemar luces ni empastar sombras (eq);
    - saturación: acerca el color a un nivel común (eq), sin tocar lo que es casi
      blanco y negro a propósito;
    - luz: en un reel, todos los clips hacia la MISMA luz (gamma), para que no brinque.

Cuánto corrige: una fracción (STRENGTH), no el 100 %. La meta es que se vea
cuidado y parejo, no borrar el carácter de la toma; y nunca más allá de los topes.
"""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

from genevieve import tuning
from genevieve.media import MediaError, ffmpeg_exe

# Cuánto de la diferencia con la meta se corrige (1 = todo). Un reel iguala más.
# Valores de fábrica: los que se usan salen de la versión aprobada de tuning.py (Paso 33).
STRENGTH = 0.6
MONTAGE_STRENGTH = 0.8
# Topes de cada corrección: más allá, la imagen deja de parecer la original.
GAIN_RANGE = (0.8, 1.25)    # ganancia de cada canal en el balance de blancos
CONTRAST_RANGE = (1.0, 1.3)  # solo se estira; no se aplana una toma contrastada
SATURATION_RANGE = (0.85, 1.35)
GAMMA_RANGE = (0.6, 2.2)     # cuánto se puede aclarar u oscurecer un clip para igualarlo a los demás
# Por debajo de esta saturación se considera blanco y negro (o casi) a propósito: no se colorea.
MONOCHROME = 0.05


@dataclass(frozen=True)
class Look:
    """Cómo se ve un clip, medido en miniaturas RGB. Todo de 0 a 1."""

    brightness: float   # luz media
    low: float          # sombras: percentil 5 de la luz
    high: float         # luces: percentil 95 de la luz
    red: float          # promedio de cada canal (mundo gris: en una toma neutra son parecidos)
    green: float
    blue: float
    saturation: float   # color medio: (máx − mín) / máx de cada píxel

    @property
    def contrast(self) -> float:
        return self.high - self.low


@dataclass(frozen=True)
class StyleTarget:
    """La meta del color. STANDARD es la de Genevieve; cada artista la mueve hacia su estética."""

    brightness: float = 0.50
    contrast: float = 0.75
    saturation: float = 0.30
    warmth: float = 0.03      # positivo = un poco cálido (más rojo, menos azul); 0 = neutro


STANDARD = StyleTarget()   # el estándar de fábrica


def standard() -> StyleTarget:
    """El estándar EN USO: el de fábrica con los ajustes de la versión aprobada (Paso 33)."""
    values = tuning.active_values()
    return StyleTarget(contrast=values["color.target_contrast"], saturation=values["color.target_saturation"],
                       warmth=values["color.target_warmth"])


def current_strength(montage: bool = False) -> float:
    """Cuánto se corrige EN USO (versión aprobada de tuning.py)."""
    return tuning.value("color.montage_strength" if montage else "color.strength")


@dataclass(frozen=True)
class Grade:
    """La corrección de color de un clip (lo que se guarda en la receta)."""

    red_gain: float = 1.0     # balance de blancos: ganancia de cada canal
    green_gain: float = 1.0
    blue_gain: float = 1.0
    contrast: float = 1.0
    saturation: float = 1.0
    gamma: float = 1.0        # luz: >1 aclara, <1 oscurece (solo para igualar clips)

    @property
    def is_neutral(self) -> bool:
        return Grade() == self

    @property
    def balances(self) -> bool:
        return (self.red_gain, self.green_gain, self.blue_gain) != (1.0, 1.0, 1.0)

    def ffmpeg(self) -> list[str]:
        """Los filtros de ffmpeg de esta corrección (vacío si no cambia nada)."""
        steps = []
        if self.balances:
            steps.append(f"colorchannelmixer=rr={self.red_gain}:gg={self.green_gain}:bb={self.blue_gain}")
        # Primero la luz y DESPUÉS el contraste: el contraste estira alrededor del gris medio, así que
        # aplicado a un clip oscuro antes de aclararlo lo oscurecería todavía más.
        if self.gamma != 1.0:
            steps.append(f"eq=gamma={self.gamma}")
        if self.contrast != 1.0 or self.saturation != 1.0:
            steps.append(f"eq=contrast={self.contrast}:saturation={self.saturation}")
        return steps

    def describe(self) -> str:
        parts = []
        if self.balances:
            parts.append("balance de blancos")
        if self.contrast > 1.0:
            parts.append("más contraste")
        if self.saturation > 1.0:
            parts.append("más color")
        elif self.saturation < 1.0:
            parts.append("color más sobrio")
        if self.gamma != 1.0:
            parts.append("luz igualada")
        return ", ".join(parts)


# --- 1. Medir ---------------------------------------------------------------

# Miniaturas para medir: pequeñas (rápido) y suficientes (2 por segundo, hasta 60).
SAMPLE_SIZE = (64, 36)


def measure_look(path: Path, start: float | None = None, seconds: float | None = None) -> Look:
    """El look de un archivo (o del fragmento start…start+seconds de un video)."""
    window = []
    if start is not None:
        window += ["-ss", f"{start:.3f}"]
    if seconds is not None:
        window += ["-t", f"{seconds:.3f}"]
    width, height = SAMPLE_SIZE
    # Una foto es un solo fotograma: el filtro fps no devolvería nada.
    still = path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
    sampling = "" if still else "fps=2,"
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", *window, "-i", str(path), "-an",
         "-vf", f"{sampling}scale={width}:{height},format=rgb24", "-frames:v", "1" if still else "60",
         "-f", "rawvideo", "pipe:1"],
        capture_output=True,
    )
    data = result.stdout
    if result.returncode != 0 or len(data) < 3:
        raise MediaError(f"no se pudo medir el color de {path.name}")
    total_r = total_g = total_b = total_sat = 0.0
    lumas = []
    for i in range(0, len(data) - 2, 3):
        r, g, b = data[i], data[i + 1], data[i + 2]
        total_r += r
        total_g += g
        total_b += b
        high = max(r, g, b)
        total_sat += (high - min(r, g, b)) / high if high else 0.0
        lumas.append(0.299 * r + 0.587 * g + 0.114 * b)  # luz percibida (Rec. 601)
    count = len(lumas)
    lumas.sort()
    return Look(brightness=round(sum(lumas) / count / 255, 4),
                low=round(lumas[int(count * 0.05)] / 255, 4), high=round(lumas[int(count * 0.95)] / 255, 4),
                red=round(total_r / count / 255, 4), green=round(total_g / count / 255, 4),
                blue=round(total_b / count / 255, 4), saturation=round(total_sat / count, 4))


# --- 2. Calcular la corrección ----------------------------------------------


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def plan_grade(look: Look, target: StyleTarget | None = None, strength: float | None = None,
               match_brightness: float | None = None) -> Grade:
    """La corrección que acerca `look` a `target` (una fracción `strength` de la diferencia).

    target y strength: sin darlos, los EN USO (estándar y fuerza de la versión aprobada).
    match_brightness: en un reel, la luz común a la que se llevan todos los clips.
    """
    target = target or standard()
    strength = current_strength() if strength is None else strength
    # Balance de blancos (mundo gris): cada canal hacia el gris medio, con un toque de calidez.
    gray = (look.red + look.green + look.blue) / 3
    gains = [1.0, 1.0, 1.0]
    if gray > 0.03 and look.saturation >= MONOCHROME:
        wanted = (gray * (1 + target.warmth), gray, gray * (1 - target.warmth))
        for i, (channel, goal) in enumerate(zip((look.red, look.green, look.blue), wanted)):
            if channel > 0.01:
                gains[i] = _clamp((goal / channel) ** strength, *GAIN_RANGE)
    # Contraste: solo se estira lo lavado, nunca se aplana.
    contrast = 1.0
    if look.contrast > 0.05:
        contrast = _clamp(1 + (target.contrast / look.contrast - 1) * strength, *CONTRAST_RANGE)
    # Saturación: casi blanco y negro se respeta tal cual.
    saturation = 1.0
    if look.saturation >= MONOCHROME:
        saturation = _clamp(1 + (target.saturation / look.saturation - 1) * strength, *SATURATION_RANGE)
    # Luz común (solo en un reel): gamma que lleva su luz a la de los demás clips.
    gamma = 1.0
    if match_brightness is not None and 0.02 < look.brightness < 0.98:
        goal = _clamp(look.brightness + (match_brightness - look.brightness) * strength, 0.02, 0.98)
        # eq aplica v ** (1 / gamma): para llevar b a goal, gamma = ln(b) / ln(goal).
        gamma = _clamp(math.log(look.brightness) / math.log(goal), *GAMMA_RANGE)
    return Grade(red_gain=round(gains[0], 3), green_gain=round(gains[1], 3), blue_gain=round(gains[2], 3),
                 contrast=round(contrast, 3), saturation=round(saturation, 3), gamma=round(gamma, 3))


def common_brightness(looks: list[Look], target: StyleTarget | None = None) -> float:
    """La luz a la que se igualan los clips de un reel: su promedio, acercado a la meta y dentro de lo sano."""
    target = target or standard()
    mean = sum(look.brightness for look in looks) / len(looks)
    return round(_clamp((mean + target.brightness) / 2, 0.38, 0.62), 4)
