"""Parámetros de edición ajustables, con versiones y vuelta atrás (Paso 33).

Por qué existe:
    Para que Genevieve mejore sola SIN arriesgar nada (mejora continua supervisada):
      - lo único que puede cambiar son estos números, nunca su código;
      - cada número tiene topes fijos AQUÍ, en el código (la búsqueda no los puede mover);
      - un cambio solo se usa cuando la creadora lo aprueba;
      - cada versión aprobada se guarda entera y se puede volver a cualquiera.

Cómo se usa:
    value("color.strength") devuelve el valor de la versión ACTIVA (o el de fábrica).
    El worker lo lee en cada trabajo: una versión aprobada se nota sin reiniciar nada.

Archivos (en la carpeta compartida, dentro de las copias de seguridad):
    tuning/versions/v0001.json …   cada versión aprobada, completa, con quién y por qué
    tuning/active.json            qué versión se usa ahora
    tuning/proposals/PROP-….json  propuestas pendientes (ver self_improve.py)
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from genevieve.paths import PRIVATE_DIR

# La misma carpeta compartida que workspace.DEFAULT_SHARED_ROOT (sin importarlo: evita un ciclo de imports).
DEFAULT_SHARED_ROOT = PRIVATE_DIR / "shared"


@dataclass(frozen=True)
class Parameter:
    name: str
    default: float
    low: float
    high: float
    step: float        # el paso con que la búsqueda prueba variaciones
    meaning: str       # qué cambia, dicho para la creadora


# Topes conservadores: incluso el peor valor permitido sigue siendo una edición sobria.
PARAMETERS: dict[str, Parameter] = {p.name: p for p in (
    Parameter("color.strength", 0.6, 0.3, 0.85, 0.05,
              "Cuánto de la dominante de color se corrige en una edición (1 = toda)"),
    Parameter("color.montage_strength", 0.8, 0.5, 0.95, 0.05,
              "Cuánto se igualan los clips de un reel entre sí"),
    Parameter("color.target_contrast", 0.75, 0.6, 0.85, 0.025,
              "Contraste al que se lleva una toma lavada"),
    Parameter("color.target_saturation", 0.30, 0.2, 0.4, 0.02,
              "Nivel de color al que se acerca cada toma"),
    Parameter("color.target_warmth", 0.03, 0.0, 0.08, 0.01,
              "Toque cálido del estándar (0 = neutro)"),
)}


class TuningError(ValueError):
    """Un valor fuera de sus topes, un parámetro desconocido o una versión que no existe."""


def folder(shared_root: Path | None = None) -> Path:
    root = Path(shared_root) if shared_root else Path(os.environ.get("GENEVIEVE_SHARED_ROOT", DEFAULT_SHARED_ROOT))
    return root / "tuning"


def defaults() -> dict[str, float]:
    return {name: p.default for name, p in PARAMETERS.items()}


def check(values: dict[str, float]) -> dict[str, float]:
    """Comprueba que cada valor exista y esté dentro de sus topes; devuelve la versión completa."""
    unknown = sorted(set(values) - set(PARAMETERS))
    if unknown:
        raise TuningError(f"parámetros desconocidos: {', '.join(unknown)}")
    full = {**defaults(), **values}
    for name, number in full.items():
        p = PARAMETERS[name]
        if not isinstance(number, (int, float)) or not p.low <= number <= p.high:
            raise TuningError(f"{name}={number!r} está fuera de sus topes ({p.low}–{p.high})")
    return {name: round(float(number), 4) for name, number in full.items()}


# --- Leer la versión activa (con caché por fecha de modificación) -------------------

_cache: dict[Path, tuple[float, dict[str, float]]] = {}


def active_values(shared_root: Path | None = None) -> dict[str, float]:
    """Los valores en uso. Si no hay versión aprobada, o el archivo está dañado, los de fábrica."""
    pointer = folder(shared_root) / "active.json"
    try:
        stamp = pointer.stat().st_mtime
    except FileNotFoundError:
        return defaults()
    cached = _cache.get(pointer)
    if cached and cached[0] == stamp:
        return cached[1]
    try:
        version = json.loads(pointer.read_text(encoding="utf-8"))["version"]
        values = check(json.loads((folder(shared_root) / "versions" / f"{version}.json").read_text(
            encoding="utf-8"))["values"])
    except (OSError, ValueError, KeyError, TypeError):
        # Nunca se edita con valores raros: ante cualquier duda, los de fábrica.
        values = defaults()
    _cache[pointer] = (stamp, values)
    return values


def value(name: str, shared_root: Path | None = None) -> float:
    return active_values(shared_root)[name]


# --- Versiones -------------------------------------------------------------------------


def versions(shared_root: Path | None = None) -> list[dict]:
    """Todas las versiones aprobadas, de la más vieja a la más nueva."""
    found = sorted((folder(shared_root) / "versions").glob("v*.json"))
    return [json.loads(path.read_text(encoding="utf-8")) for path in found]


def active_version(shared_root: Path | None = None) -> str | None:
    try:
        return json.loads((folder(shared_root) / "active.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return None


def _write(path: Path, data: dict) -> None:
    """Escribe de forma atómica: primero un temporal y luego se renombra (nunca queda a medias)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def adopt(values: dict[str, float], reason: str, approved_by: str, shared_root: Path | None = None,
          now: datetime | None = None) -> str:
    """Guarda una versión NUEVA con estos valores y la activa. Devuelve su nombre (v0003…)."""
    checked = check(values)
    number = len(versions(shared_root)) + 1
    name = f"v{number:04d}"
    _write(folder(shared_root) / "versions" / f"{name}.json", {
        "version": name, "values": checked, "reason": reason, "approved_by": approved_by,
        "approved_at": (now or datetime.now(timezone.utc)).isoformat()})
    _write(folder(shared_root) / "active.json", {"version": name})
    return name


def activate(version: str, shared_root: Path | None = None) -> None:
    """Vuelve a usar una versión anterior (sin borrar ninguna)."""
    if not (folder(shared_root) / "versions" / f"{version}.json").exists():
        raise TuningError(f"no existe la versión {version}")
    _write(folder(shared_root) / "active.json", {"version": version})


def factory_reset(shared_root: Path | None = None) -> None:
    """Vuelve a los valores de fábrica (sin borrar el historial)."""
    pointer = folder(shared_root) / "active.json"
    if pointer.exists():
        pointer.unlink()
    _cache.pop(pointer, None)
