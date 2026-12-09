"""Mejora continua en modo seguro: Genevieve propone, la creadora decide (Paso 33).

La idea (recursive self-improvement, pero supervisada):
    1. Un BANCO DE PRUEBAS fijo con la respuesta correcta conocida: escenas sintéticas
       limpias (nunca obra de una artista) que se estropean a propósito (dominante azul,
       subexpuesta, lavada…). Como se sabe cómo era la escena limpia, se mide con un
       número qué tan bien la corrige Genevieve. Hay casos que NO deben tocarse (blanco y
       negro a propósito, un escenario rojo): castigan la sobre-edición.
    2. Genevieve BUSCA variaciones de sus parámetros (tuning.py), siempre dentro de los
       topes fijos del código, y las mide en el banco.
    3. COMPUERTA: una propuesta solo sale si mejora el total Y ningún caso empeora más de
       un margen pequeño (sin retrocesos escondidos en un promedio).
    4. La creadora la ve con su antes y después y DECIDE. Aprobada, se vuelve la versión
       activa y la base de la siguiente búsqueda (por eso es recursiva). Siempre se puede
       volver a cualquier versión anterior.

Lo que NUNCA hace: cambiar su código, usar obra o textos de artistas, llamar a un modelo
(cuesta $0), ni usar algo que la creadora no aprobó.
"""

from __future__ import annotations

import json
import random
import secrets
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageStat

from genevieve import tuning
from genevieve.color_grade import Look, StyleTarget, common_brightness, measure_look, plan_grade
from genevieve.edits import apply_grade_to_image

SIZE = (160, 90)
# Compuerta: mejora mínima del total y cuánto puede empeorar, como mucho, un caso.
MIN_GAIN = 0.02            # 2 % menos error en total
MAX_CASE_REGRESSION = 0.10  # ningún caso más de 10 % peor…
CASE_SLACK = 0.002         # …salvo cambios minúsculos (error absoluto)
# Casos que NO deben tocarse (respetar lo que la artista hizo a propósito): casi sin margen.
PROTECTED = frozenset({"neutra", "blanco_y_negro", "escenario_rojo"})
PROTECTED_REGRESSION = 0.02
PROTECTED_SLACK = 0.0005
MAX_ROUNDS = 6
BENCHMARK_VERSION = 1


# --- 1. El banco de pruebas --------------------------------------------------------


def _scene(seed: int, palette: tuple[tuple[int, int, int], ...] | None = None) -> Image.Image:
    """Una escena sintética "limpia": cielo degradado, suelo, figuras de color y textura."""
    rng = random.Random(seed)
    w, h = SIZE
    image = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(image)
    top, bottom = (rng.randint(90, 150), rng.randint(130, 180), rng.randint(170, 220)), (205, 200, 190)
    for y in range(h // 2):
        t = y / (h / 2)
        draw.line([(0, y), (w, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    draw.rectangle([0, h // 2, w, h], fill=(rng.randint(70, 110), rng.randint(80, 110), rng.randint(60, 90)))
    colors = palette or ((200, 60, 50), (60, 120, 200), (230, 190, 60), (40, 40, 45), (240, 240, 235))
    for color in colors:
        x, y = rng.randint(0, w - 30), rng.randint(10, h - 25)
        draw.ellipse([x, y, x + rng.randint(15, 40), y + rng.randint(12, 30)], fill=color)
    # Textura con la MISMA semilla: el banco da siempre los mismos números.
    noise = Image.frombytes("L", SIZE, bytes(rng.randrange(256) for _ in range(w * h))).convert("RGB")
    return ImageChops.add(ImageChops.multiply(image, Image.new("RGB", SIZE, (235, 235, 235))),
                          ImageChops.multiply(noise, Image.new("RGB", SIZE, (20, 20, 20)))).filter(ImageFilter.SMOOTH)


def _gains(image: Image.Image, r: float, g: float, b: float) -> Image.Image:
    channels = [band.point(lambda v, k=k: min(255, round(v * k))) for band, k in zip(image.split(), (r, g, b))]
    return Image.merge("RGB", channels)


def _gamma(image: Image.Image, power: float) -> Image.Image:
    table = [round(255 * (i / 255) ** power) for i in range(256)]
    return image.point(table * 3)


@dataclass(frozen=True)
class Case:
    name: str
    meaning: str
    degraded: Image.Image     # lo que recibe Genevieve
    reference: Image.Image    # cómo debería verse (la escena limpia, o la misma si no hay que tocarla)


def build_cases() -> tuple[Case, ...]:
    """Los casos del banco (siempre los mismos: semillas fijas)."""
    clean = [_scene(seed) for seed in (1, 2, 3)]
    red_stage = _scene(7, palette=((220, 40, 40), (180, 20, 30), (250, 120, 90)))
    red_stage = _gains(red_stage, 1.15, 0.8, 0.8)
    mono = ImageOps.grayscale(clean[2]).convert("RGB")
    return (
        Case("azulada", "dominante azul (luz fría)", _gains(clean[0], 0.85, 1.0, 1.2), clean[0]),
        Case("calida", "dominante naranja (foco de casa)", _gains(clean[1], 1.2, 1.0, 0.8), clean[1]),
        Case("verdosa", "dominante verde (luz fluorescente)", _gains(clean[2], 0.95, 1.15, 0.95), clean[2]),
        Case("lavada", "poco contraste", ImageEnhance.Contrast(clean[0]).enhance(0.6), clean[0]),
        Case("apagada", "poco color", ImageEnhance.Color(clean[1]).enhance(0.6), clean[1]),
        Case("chillona", "color de más", ImageEnhance.Color(clean[2]).enhance(1.5), clean[2]),
        Case("neutra", "ya está bien: casi no debe cambiar", clean[0], clean[0]),
        Case("blanco_y_negro", "blanco y negro a propósito: no se colorea", mono, mono),
        Case("escenario_rojo", "luz roja a propósito: no se borra su carácter", red_stage, red_stage),
    )


def build_reel() -> tuple[Case, Case]:
    """Un reel de dos clips de la misma escena, uno oscuro y uno claro: deben quedar parejos."""
    clean = _scene(4)
    return (Case("reel_oscuro", "clip subexpuesto en un reel", _gamma(clean, 1.6), clean),
            Case("reel_claro", "clip sobreexpuesto en un reel", _gamma(clean, 0.7), clean))


def _difference(a: Image.Image, b: Image.Image) -> float:
    """Error medio por canal entre dos imágenes, de 0 (iguales) a 1."""
    return round(sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3 / 255, 5)


class Benchmark:
    """El banco listo para medir: las miradas (Look) se miden UNA vez con ffmpeg."""

    def __init__(self):
        self.cases = build_cases()
        self.reel = build_reel()
        with tempfile.TemporaryDirectory() as tmp:
            self.looks: dict[str, Look] = {}
            for case in (*self.cases, *self.reel):
                path = Path(tmp) / f"{case.name}.png"
                case.degraded.save(path)
                self.looks[case.name] = measure_look(path)

    def evaluate(self, values: dict[str, float]) -> dict[str, float]:
        """El error de cada caso con estos parámetros (menos es mejor) y el total."""
        target = StyleTarget(contrast=values["color.target_contrast"], saturation=values["color.target_saturation"],
                             warmth=values["color.target_warmth"])
        errors = {}
        for case in self.cases:
            grade = plan_grade(self.looks[case.name], target, values["color.strength"])
            errors[case.name] = _difference(apply_grade_to_image(case.degraded, grade), case.reference)
        looks = [self.looks[c.name] for c in self.reel]
        shared = common_brightness(looks, target)
        outputs = []
        for case in self.reel:
            grade = plan_grade(self.looks[case.name], target, values["color.montage_strength"],
                               match_brightness=shared)
            outputs.append(apply_grade_to_image(case.degraded, grade))
            errors[case.name] = _difference(outputs[-1], case.reference)
        # Lo que más importa en un reel: que los clips se parezcan entre sí.
        errors["reel_parejo"] = _difference(outputs[0], outputs[1])
        errors["total"] = round(sum(errors.values()) / len(errors), 5)
        return errors


# --- 2. Buscar una mejora ------------------------------------------------------------


def _too_worse(name: str, old: float, new: float) -> bool:
    if name in PROTECTED:
        return new > old * (1 + PROTECTED_REGRESSION) + PROTECTED_SLACK
    return new > old * (1 + MAX_CASE_REGRESSION) + CASE_SLACK


def passes_gate(before: dict[str, float], after: dict[str, float]) -> tuple[bool, str]:
    """¿La propuesta mejora el total sin empeorar ningún caso de más (y casi nada los protegidos)?"""
    if after["total"] > before["total"] * (1 - MIN_GAIN):
        return False, "no mejora lo suficiente el total"
    for name, old in before.items():
        if name != "total" and _too_worse(name, old, after[name]):
            return False, f"empeora el caso «{name}»"
    return True, "mejora el total, ningún caso empeora de más y respeta lo hecho a propósito"


def search(benchmark: Benchmark, start: dict[str, float]) -> dict[str, float]:
    """Búsqueda por coordenadas: prueba subir y bajar cada parámetro un paso, se queda con lo
    que mejora el total sin violar la compuerta, y repite. Nunca sale de los topes."""
    baseline = benchmark.evaluate(start)
    best, best_score = dict(start), baseline
    for _ in range(MAX_ROUNDS):
        improved = False
        for name, p in tuning.PARAMETERS.items():
            for direction in (-1, 1):
                candidate = dict(best)
                candidate[name] = round(min(p.high, max(p.low, best[name] + direction * p.step)), 4)
                if candidate[name] == best[name]:
                    continue
                score = benchmark.evaluate(candidate)
                # Cada paso se compara con la versión ACTIVA (no solo con el anterior):
                # así muchos pasos pequeños no pueden empeorar un caso poco a poco.
                ok_case = not any(_too_worse(k, baseline[k], score[k]) for k in baseline if k != "total")
                if ok_case and score["total"] < best_score["total"] - 1e-5:
                    best, best_score, improved = candidate, score, True
        if not improved:
            break
    return best


def proposals_dir(shared_root: Path | None = None) -> Path:
    return tuning.folder(shared_root) / "proposals"


def propose(shared_root: Path | None = None, now: datetime | None = None) -> dict | None:
    """Corre el banco y la búsqueda. Si hay una mejora que pasa la compuerta, la guarda como
    propuesta PENDIENTE y la devuelve; si no, None. Nunca cambia la versión activa."""
    benchmark = Benchmark()
    current = tuning.active_values(shared_root)
    candidate = search(benchmark, current)
    before, after = benchmark.evaluate(current), benchmark.evaluate(candidate)
    ok, verdict = passes_gate(before, after)
    if not ok or candidate == current:
        return None
    proposal = {
        "id": f"PROP-{secrets.token_hex(4)}", "status": "pendiente",
        "created_at": (now or datetime.now(timezone.utc)).isoformat(),
        "benchmark_version": BENCHMARK_VERSION,
        "base_version": tuning.active_version(shared_root) or "fábrica",
        "base_values": current, "values": candidate,
        "before": before, "after": after, "verdict": verdict,
        "gain": round(1 - after["total"] / before["total"], 4),
        "cases": {c.name: c.meaning for c in (*benchmark.cases, *benchmark.reel)}
                 | {"reel_parejo": "los dos clips del reel se parecen entre sí"},
    }
    tuning._write(proposals_dir(shared_root) / f"{proposal['id']}.json", proposal)
    return proposal


def list_proposals(shared_root: Path | None = None, status: str | None = "pendiente") -> list[dict]:
    found = []
    for path in sorted(proposals_dir(shared_root).glob("PROP-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if status is None or data.get("status") == status:
            found.append(data)
    return sorted(found, key=lambda d: d["created_at"])


def decide(proposal_id: str, approve: bool, decided_by: str, shared_root: Path | None = None) -> str | None:
    """Aprueba (se vuelve versión activa) o descarta una propuesta pendiente.

    Una propuesta hecha sobre otra versión ya no se aprueba: el banco hay que correrlo de nuevo
    sobre la versión actual (si no, se aprobaría a ciegas). Devuelve la versión nueva o None.
    """
    path = proposals_dir(shared_root) / f"{proposal_id}.json"
    if not proposal_id.startswith("PROP-") or not path.exists():
        raise tuning.TuningError("no existe esa propuesta")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["status"] != "pendiente":
        raise tuning.TuningError("esa propuesta ya se decidió")
    version = None
    if approve:
        if data["base_values"] != tuning.active_values(shared_root):
            raise tuning.TuningError("la versión activa cambió desde esta propuesta; busca mejoras de nuevo")
        version = tuning.adopt(data["values"], f"{proposal_id}: {data['gain'] * 100:.1f} % menos error en el banco",
                               decided_by, shared_root)
    data.update(status="aprobada" if approve else "descartada", decided_by=decided_by,
                decided_at=datetime.now(timezone.utc).isoformat(), version=version)
    tuning._write(path, data)
    return version


# --- 3. Señales de uso (solo números, nunca contenido) -----------------------------------


def usage_signals(engine, data_root=None, days: int = 30, now: datetime | None = None) -> dict[str, int]:
    """Cuántos trabajos terminaron en cada estado en los últimos `days` días, entre TODAS las cuentas.

    Solo cuenta: no lee pedidos, textos ni obras. Sirve para ver dónde falla Genevieve
    (p. ej. muchos "error") y decidir qué agregar al banco de pruebas.

    Desde el Paso 45 los trabajos viven en la base de cada celda: la recepción
    (engine) dice qué cuentas existen y se suman los conteos de cada celda.
    """
    from collections import Counter
    from datetime import timedelta

    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from genevieve.accounts import list_accounts
    from genevieve.cells import CellError, cell_for
    from genevieve.jobs import JobRecord
    from genevieve.workspace import DEFAULT_DATA_ROOT

    since = (now or datetime.now(timezone.utc)) - timedelta(days=days)
    totals: Counter[str] = Counter()
    for account in list_accounts(engine):
        try:
            cell = cell_for(account.id, data_root or DEFAULT_DATA_ROOT)
        except CellError:
            continue
        with Session(cell.engine) as session:
            rows = session.execute(select(JobRecord.status, func.count()).where(JobRecord.created_at >= since)
                                   .group_by(JobRecord.status)).all()
        totals.update(dict(rows))
    return dict(sorted(totals.items()))


if __name__ == "__main__":
    # Uso: python -m genevieve.self_improve   (solo propone; nunca activa nada)
    result = propose()
    print("Sin propuesta: los parámetros activos ya son los mejores que encontró la búsqueda."
          if result is None else f"Propuesta {result['id']}: {result['gain'] * 100:.1f} % menos error (pendiente).")
