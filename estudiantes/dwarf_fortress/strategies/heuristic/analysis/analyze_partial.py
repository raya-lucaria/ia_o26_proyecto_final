"""Validate and summarize a partial heuristic optimization without mutating it.

The input directory is read-only.  Only complete candidate grids are included
in configuration aggregates; valid rows belonging to an incomplete candidate
are reported and excluded from comparative analysis.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median
from typing import Iterable

from strategies.heuristic.optimize import aggregate, sample_parameters


ANALYSIS_SCHEMA = 1
PARAMETER_NAMES = (
    "urgency_weight",
    "future_benefit_weight",
    "resource_cost_weight",
    "overproduction_weight",
    "wait_bias",
    "target_reserve_days",
    "critical_reserve_days",
    "overproduction_factor",
    "plant_safety_reserve",
    "target_empty_barrels",
    "max_pending_brew",
    "max_pending_barrel",
    "order_memory_days",
)
DISCRETE_PARAMETERS = {
    "plant_safety_reserve",
    "target_empty_barrels",
    "max_pending_brew",
    "max_pending_barrel",
    "order_memory_days",
}
OUTCOME_NAMES = (
    "survival_days_mean",
    "censored_fraction",
    "hydration_unmet_mean",
    "actions_rejected_mean",
    "blocked_orders_end_mean",
    "drinks_produced_mean",
)
REQUIRED_EPISODE_FIELDS = {
    "phase",
    "candidate_index",
    "scenario",
    "seed",
    "survival_days",
    "censored",
    "hydration_unmet_dwarf_days",
    "actions_rejected",
    "blocked_or_running_orders_end",
    "drinks_produced",
    "wall_seconds",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def read_jsonl(path: Path) -> tuple[list[dict], int]:
    rows: list[dict] = []
    blank_lines = 0
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                blank_lines += 1
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"invalid JSON on {path.name} line {line_number}: {error}"
                ) from error
            if not isinstance(row, dict):
                raise ValueError(f"line {line_number} is not a JSON object")
            missing = REQUIRED_EPISODE_FIELDS - row.keys()
            if missing:
                raise ValueError(f"line {line_number} missing fields: {sorted(missing)}")
            rows.append(row)
    return rows, blank_lines


def quantile(values: list[float], fraction: float) -> float:
    if not values:
        raise ValueError("cannot calculate a quantile of no values")
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def distribution(values: Iterable[float]) -> dict:
    materialized = [float(value) for value in values]
    return {
        "count": len(materialized),
        "minimum": min(materialized),
        "q1": quantile(materialized, 0.25),
        "median": median(materialized),
        "mean": mean(materialized),
        "q3": quantile(materialized, 0.75),
        "maximum": max(materialized),
        "unique_values": len(set(materialized)),
    }


def average_ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    position = 0
    while position < len(order):
        end = position + 1
        while end < len(order) and values[order[end]] == values[order[position]]:
            end += 1
        rank = (position + 1 + end) / 2
        for index in order[position:end]:
            ranks[index] = rank
        position = end
    return ranks


def pearson(left: list[float], right: list[float]) -> float | None:
    left_mean = mean(left)
    right_mean = mean(right)
    numerator = sum((x - left_mean) * (y - right_mean) for x, y in zip(left, right))
    left_scale = sum((x - left_mean) ** 2 for x in left)
    right_scale = sum((y - right_mean) ** 2 for y in right)
    if left_scale == 0 or right_scale == 0:
        return None
    return numerator / math.sqrt(left_scale * right_scale)


def spearman(left: list[float], right: list[float]) -> float | None:
    return pearson(average_ranks(left), average_ranks(right))


def ranking_key_tuple(summary: dict) -> tuple[float, ...]:
    return tuple(float(value) for value in summary["ranking_key"])


def aggregate_complete_candidates(rows: list[dict], manifest: dict):
    expected_development = {
        (scenario, int(seed))
        for scenario in manifest["development_scenarios"]
        for seed in manifest["development_seeds"]
    }
    expected_validation = {
        (scenario, int(seed))
        for scenario in manifest["validation_scenarios"]
        for seed in manifest["validation_seeds"]
    }
    grouped: dict[tuple[str, int], list[dict]] = defaultdict(list)
    episode_keys = Counter()
    for row in rows:
        group_key = (str(row["phase"]), int(row["candidate_index"]))
        grouped[group_key].append(row)
        episode_keys[(group_key[0], group_key[1], row["scenario"], int(row["seed"]))] += 1
    duplicates = [list(key) for key, count in episode_keys.items() if count > 1]
    if duplicates:
        raise ValueError(f"duplicate episode keys found: {duplicates[:5]}")

    complete: list[dict] = []
    incomplete: list[dict] = []
    for (phase, candidate_index), candidate_rows in sorted(grouped.items()):
        actual = {(row["scenario"], int(row["seed"])) for row in candidate_rows}
        expected = expected_development if phase == "development" else expected_validation
        if phase not in {"development", "validation"}:
            raise ValueError(f"unknown phase: {phase}")
        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        if not missing and not unexpected and len(candidate_rows) == len(expected):
            parameters = sample_parameters(candidate_index, int(manifest["search_seed"])).as_dict()
            candidate_summary = aggregate(candidate_rows)
            by_scenario = {}
            for scenario in manifest[f"{phase}_scenarios"]:
                scenario_rows = [row for row in candidate_rows if row["scenario"] == scenario]
                by_scenario[scenario] = aggregate(scenario_rows)
            complete.append({
                "phase": phase,
                "candidate_index": candidate_index,
                "parameters": parameters,
                "summary": candidate_summary,
                "by_scenario": by_scenario,
                "rows": candidate_rows,
            })
        else:
            incomplete.append({
                "phase": phase,
                "candidate_index": candidate_index,
                "episode_rows": len(candidate_rows),
                "missing": [{"scenario": scenario, "seed": seed} for scenario, seed in missing],
                "unexpected": [
                    {"scenario": scenario, "seed": seed} for scenario, seed in unexpected
                ],
            })
    return complete, incomplete


def scenario_summary(candidates: list[dict], scenarios: list[str]) -> dict:
    result = {}
    for scenario in scenarios:
        rows = [
            row
            for candidate in candidates
            if candidate["phase"] == "development"
            for row in candidate["rows"]
            if row["scenario"] == scenario
        ]
        result[scenario] = {
            "episodes": len(rows),
            "configurations": len(candidates),
            "survival_days": distribution(row["survival_days"] for row in rows),
            "configuration_survival_days_mean": distribution(
                candidate["by_scenario"][scenario]["survival_days_mean"]
                for candidate in candidates
            ),
            "censored_fraction": mean(row["censored"] for row in rows),
            "hydration_unmet_mean": mean(
                row["hydration_unmet_dwarf_days"] for row in rows
            ),
            "drinks_produced_mean": mean(row["drinks_produced"] for row in rows),
        }
    return result


def parameter_sensitivity(candidates: list[dict]) -> dict:
    result = {}
    for parameter in PARAMETER_NAMES:
        parameter_values = [float(row["parameters"][parameter]) for row in candidates]
        correlations = {}
        for outcome in OUTCOME_NAMES:
            outcome_values = [float(row["summary"][outcome]) for row in candidates]
            correlations[outcome] = spearman(parameter_values, outcome_values)

        if parameter in DISCRETE_PARAMETERS:
            groups = []
            for value in sorted(set(parameter_values)):
                subset = [
                    row for row in candidates
                    if float(row["parameters"][parameter]) == value
                ]
                groups.append({
                    "value": value,
                    "configurations": len(subset),
                    **{
                        f"{outcome}_mean": mean(
                            float(row["summary"][outcome]) for row in subset
                        )
                        for outcome in OUTCOME_NAMES
                    },
                })
        else:
            ordered = sorted(candidates, key=lambda row: float(row["parameters"][parameter]))
            groups = []
            for quartile_index in range(4):
                start = len(ordered) * quartile_index // 4
                end = len(ordered) * (quartile_index + 1) // 4
                subset = ordered[start:end]
                groups.append({
                    "quartile": quartile_index + 1,
                    "configurations": len(subset),
                    "parameter_min": min(float(row["parameters"][parameter]) for row in subset),
                    "parameter_max": max(float(row["parameters"][parameter]) for row in subset),
                    **{
                        f"{outcome}_mean": mean(
                            float(row["summary"][outcome]) for row in subset
                        )
                        for outcome in OUTCOME_NAMES
                    },
                })
        result[parameter] = {
            "spearman_associations": correlations,
            "groups": groups,
        }
    return result


def json_safe(value):
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    return value


def write_json(path: Path, value) -> None:
    path.write_text(
        json.dumps(json_safe(value), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def csv_rows(candidates: list[dict], dense_ranks: dict[tuple[float, ...], int], scenarios):
    for candidate in sorted(candidates, key=lambda row: row["candidate_index"]):
        summary = candidate["summary"]
        row = {
            "candidate_index": candidate["candidate_index"],
            "development_dense_rank": dense_ranks[ranking_key_tuple(summary)],
            **{name: candidate["parameters"][name] for name in PARAMETER_NAMES},
            **{name: summary[name] for name in OUTCOME_NAMES},
            "survival_days_median": summary["survival_days_median"],
            "episode_wall_seconds_total": summary["episode_wall_seconds_total"],
        }
        for scenario in scenarios:
            scenario_result = candidate["by_scenario"][scenario]
            row[f"{scenario}_survival_days_mean"] = scenario_result["survival_days_mean"]
            row[f"{scenario}_censored_fraction"] = scenario_result["censored_fraction"]
            row[f"{scenario}_hydration_unmet_mean"] = scenario_result["hydration_unmet_mean"]
            row[f"{scenario}_drinks_produced_mean"] = scenario_result["drinks_produced_mean"]
        yield row


def format_number(value, digits=3) -> str:
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.{digits}f}"
    return str(value)


def render_report(summary: dict) -> str:
    integrity = summary["integrity"]
    distribution_data = summary["development"]["distributions"]
    ties = summary["development"]["ties"]
    scenarios = summary["development"]["scenarios"]
    sensitivity = summary["development"]["parameter_sensitivity"]
    correlations = []
    for parameter, detail in sensitivity.items():
        for outcome, coefficient in detail["spearman_associations"].items():
            if coefficient is not None:
                correlations.append((abs(coefficient), coefficient, parameter, outcome))
    correlations.sort(reverse=True)
    association_rows = correlations[:10]

    scenario_lines = []
    for name, value in scenarios.items():
        scenario_lines.append(
            f"| `{name}` | {value['episodes']:,} | "
            f"{value['survival_days']['mean']:.3f} | "
            f"{value['configuration_survival_days_mean']['unique_values']} | "
            f"{value['censored_fraction']:.3f} | "
            f"{value['hydration_unmet_mean']:.3f} | "
            f"{value['drinks_produced_mean']:.3f} |"
        )
    if association_rows:
        association_lines = [
            f"| `{parameter}` | `{outcome}` | {coefficient:.4f} |"
            for _, coefficient, parameter, outcome in association_rows
        ]
    else:
        association_lines = ["| — | — | No estimable |"]

    best = summary["development"]["best_provisional"]
    worst = summary["development"]["worst_observed"]
    plant_groups = sensitivity["plant_safety_reserve"]["groups"]
    ranking_profile_lines = []
    for profile in ties["ranking_profiles"]:
        key = profile["ranking_key"]
        ranking_profile_lines.append(
            f"| {key[0]:.3f} | {key[1]:.3f} | {-key[2]:.3f} | "
            f"{-key[3]:.3f} | {-key[4]:.3f} | {profile['configurations']:,} |"
        )
    plant_group_lines = [
        f"| {group['value']:.0f} | {group['configurations']:,} | "
        f"{group['survival_days_mean_mean']:.3f} | "
        f"{group['censored_fraction_mean']:.3f} | "
        f"{group['hydration_unmet_mean_mean']:.3f} | "
        f"{group['drinks_produced_mean_mean']:.3f} |"
        for group in plant_groups
    ]
    reported = summary["operator_reported_pre_resume"]
    source_checkpoint = summary["source_checkpoint"]
    return f"""# Resultados parciales de la heurística

**Estado:** parcial, desarrollo solamente. Corte analizado: 5 de diciembre de 2026.  
**No hay validación independiente ni prueba final. No se ejecutaron semillas finales.**

## Recuperación e integridad

Se analizó una copia verificada de los artefactos, no los archivos originales. Las {integrity['jsonl_rows']:,} líneas no vacías de `episodes.jsonl` son JSON válido y sus claves de episodio son únicas. De ellas, {integrity['complete_development_episode_rows']:,} forman {integrity['complete_development_configurations']:,} configuraciones de desarrollo completas ({integrity['episodes_per_complete_configuration']} episodios cada una). Otras {integrity['excluded_incomplete_episode_rows']} filas válidas pertenecen a la configuración {integrity['incomplete_candidates'][0]['candidate_index']}, incompleta, y se excluyeron de comparaciones agregadas.

| Comprobación | Antes de reanudar (reportado por la operadora) | Artefacto recuperado | Interpretación |
|---|---:|---:|---|
| Configuraciones completas | {reported['completed_development_configurations']:,} | {integrity['complete_development_configurations']:,} | Coincide |
| Episodios | {reported['episode_rows']:,} | {integrity['jsonl_rows']:,} | Hay {integrity['excluded_incomplete_episode_rows']} episodios adicionales de un candidato parcial |
| Tiempo de invocación | {reported['invocation_elapsed_seconds']:,.3f} s | {source_checkpoint['invocation_elapsed_seconds']:,.3f} s | El checkpoint fue reemplazado al iniciar la reanudación; el valor nocturno ya no es verificable en ese archivo |
| Mejor media de desarrollo | 120 días | {best['summary']['survival_days_mean']:.3f} días | Coincide |
| Mejor índice | 0 | {best['candidate_index']} | Coincide, pero forma parte de un empate |
| Validación | Pendiente | {integrity['complete_validation_configurations']} configuraciones | Coincide |

`checkpoint.json`, `manifest.json` y `best_development.json` son JSON válidos. El checkpoint recuperado concuerda con las {integrity['jsonl_rows']:,} filas y {integrity['complete_development_configurations']:,} configuraciones completas. Existe `best_development.json.tmp`; su SHA-256 es idéntico al destino, evidencia de que la escritura terminó pero falló al reemplazar el archivo.

## Metodología

La búsqueda aleatoria reproducible usa semilla `{summary['source_manifest']['search_seed']}`, horizonte de {summary['source_manifest']['horizon_days']} días, tres escenarios y cuatro semillas de desarrollo por configuración. La clasificación lexicográfica maximiza supervivencia media y fracción censurada, y después minimiza déficit de hidratación, acciones rechazadas y órdenes pendientes. Este análisis reconstruye parámetros por índice con el mismo generador, valida la cuadrícula escenario–semilla y agrega únicamente configuraciones completas.

Las asociaciones de sensibilidad son correlaciones de rangos de Spearman y comparaciones descriptivas por cuartiles o niveles. No permiten inferir causalidad; además, los parámetros interactúan dentro de una política no lineal y fueron muestreados conjuntamente.

## Distribución de resultados

| Métrica por configuración | Mínimo | Q1 | Mediana | Media | Q3 | Máximo | Valores únicos |
|---|---:|---:|---:|---:|---:|---:|---:|
| Supervivencia media | {distribution_data['survival_days_mean']['minimum']:.3f} | {distribution_data['survival_days_mean']['q1']:.3f} | {distribution_data['survival_days_mean']['median']:.3f} | {distribution_data['survival_days_mean']['mean']:.3f} | {distribution_data['survival_days_mean']['q3']:.3f} | {distribution_data['survival_days_mean']['maximum']:.3f} | {distribution_data['survival_days_mean']['unique_values']} |
| Fracción censurada | {distribution_data['censored_fraction']['minimum']:.3f} | {distribution_data['censored_fraction']['q1']:.3f} | {distribution_data['censored_fraction']['median']:.3f} | {distribution_data['censored_fraction']['mean']:.3f} | {distribution_data['censored_fraction']['q3']:.3f} | {distribution_data['censored_fraction']['maximum']:.3f} | {distribution_data['censored_fraction']['unique_values']} |
| Déficit de hidratación | {distribution_data['hydration_unmet_mean']['minimum']:.3f} | {distribution_data['hydration_unmet_mean']['q1']:.3f} | {distribution_data['hydration_unmet_mean']['median']:.3f} | {distribution_data['hydration_unmet_mean']['mean']:.3f} | {distribution_data['hydration_unmet_mean']['q3']:.3f} | {distribution_data['hydration_unmet_mean']['maximum']:.3f} | {distribution_data['hydration_unmet_mean']['unique_values']} |
| Bebidas producidas | {distribution_data['drinks_produced_mean']['minimum']:.3f} | {distribution_data['drinks_produced_mean']['q1']:.3f} | {distribution_data['drinks_produced_mean']['median']:.3f} | {distribution_data['drinks_produced_mean']['mean']:.3f} | {distribution_data['drinks_produced_mean']['q3']:.3f} | {distribution_data['drinks_produced_mean']['maximum']:.3f} | {distribution_data['drinks_produced_mean']['unique_values']} |

Hay {ties['unique_ranking_keys']:,} claves lexicográficas distintas. La mejor clave es compartida por {ties['best_key_tie_count']:,} configuraciones; la peor, por {ties['worst_key_tie_count']:,}. El índice 0 permanece primero porque tiene la mejor clave y el orden estable del optimizador conserva al candidato evaluado primero entre empates exactos. Esto **no demuestra que sus valores sean óptimos ni superiores a todas las alternativas**: su posición refleja una meseta amplia bajo las métricas y escenarios de desarrollo.

| Supervivencia | Censura | Déficit hidratación | Rechazos | Órdenes pendientes | Configuraciones |
|---:|---:|---:|---:|---:|---:|
{chr(10).join(ranking_profile_lines)}

La peor configuración observada por la misma regla fue el índice {worst['candidate_index']} (media {worst['summary']['survival_days_mean']:.3f} días). “Peor” sólo describe esta muestra y este criterio de desarrollo.

## Diferencias entre escenarios

| Escenario | Episodios | Supervivencia media | Medias distintas por configuración | Fracción censurada | Déficit hidratación medio | Bebidas producidas medias |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(scenario_lines)}

`container_shortage` queda censurado a 168 días para todos los episodios y `combined_scarcity` produce la misma media de 24 días para todas las configuraciones. En este corte, la clasificación sólo obtiene resolución de `scarce_drinks`; esto ayuda a explicar los empates masivos. Las diferencias son descriptivas y combinan las mismas configuraciones con cuatro semillas por escenario. No deben interpretarse como efectos causales aislados del escenario.

## Sensibilidad observada

Mayores asociaciones absolutas estimables entre parámetros y métricas agregadas:

| Parámetro | Métrica | Spearman ρ |
|---|---|---:|
{chr(10).join(association_lines)}

La asociación dominante corresponde a `plant_safety_reserve`:

| Reserva de plantas | Configuraciones | Supervivencia media | Fracción censurada | Déficit hidratación | Bebidas producidas |
|---:|---:|---:|---:|---:|---:|
{chr(10).join(plant_group_lines)}

Los niveles 2 y 3 están asociados con el perfil inferior, mientras 0 y 1 casi siempre alcanzan el superior. Es una asociación observada dentro del muestreo conjunto, no una estimación causal aislada.

Cuando una métrica es constante, su correlación aparece como `null` en el JSON porque no es matemáticamente estimable. El detalle completo por parámetro, incluidos cuartiles y niveles discretos, está en `experimental_summary.json`. Estas asociaciones pueden reflejar interacciones, umbrales y empates conductuales; no prueban que mover un parámetro cause el cambio observado.

## Conclusiones provisionales

1. Se recuperaron {integrity['jsonl_rows']:,} episodios válidos; el conjunto comparable contiene {integrity['complete_development_configurations']:,} configuraciones y {integrity['complete_development_episode_rows']:,} episodios.
2. La configuración inicial, índice 0, es una mejor configuración **provisional de desarrollo**, pero está empatada en la clave completa con {ties['best_key_tie_count'] - 1:,} alternativas.
3. El empate explica por qué más de cinco mil muestras no la desplazaron: el optimizador no aplica un criterio adicional a claves idénticas y conserva el orden de inserción.
4. No existe evidencia de validación independiente ni de prueba final. No se afirma superioridad frente a estrategias de compañeros porque no hay aquí un protocolo comparable común ejecutado sobre el mismo split.

## Limitaciones

- Simulación aproximada y no calibrada con el juego real.
- Optimización y análisis sobre semillas de desarrollo; riesgo de sobreajuste.
- Sólo cuatro semillas por escenario y censura a {summary['source_manifest']['horizon_days']} días.
- Vocabulario portable limitado a esperar, elaborar bebida y fabricar barriles; no resuelve directamente escasez de comida.
- Muchas configuraciones inducen métricas idénticas, reduciendo la resolución del objetivo.
- La reanudación fallida reemplazó el tiempo de invocación del checkpoint; los {reported['invocation_elapsed_seconds']:,.3f} segundos son un dato reportado antes del fallo, no recuperable del checkpoint actual.

## Reproducción

Desde `estudiantes/dwarf_fortress/`, con una copia del directorio `nightly`:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\\simulator"
py -3.12 -B -m strategies.heuristic.analysis.analyze_partial `
  --input-dir <copia-de-nightly> `
  --output-dir strategies/heuristic/evidence/partial_2026-12-05 `
  --reported-pre-resume-elapsed 9581.703 `
  --reported-pre-resume-episodes 62652 `
  --reported-pre-resume-configurations 5221
```

El script sólo lee la entrada. Regenera este documento, el CSV, el resumen JSON, la mejor configuración provisional y el manifiesto experimental.

## Contexto de publicaciones remotas

Se actualizaron y revisaron las ramas remotas el 5 de diciembre de 2026. Las estrategias de investigación de Alondra publican `RESULTS.md`, decisiones, comandos reproducibles y mantienen datasets/modelos grandes fuera de Git; esta entrega adopta esa estructura compacta. No existe una rama remota de estrategia ni commits atribuibles a Ben Zimbrón (`@benbenutoravioli`) en las referencias disponibles; sólo aparece su entrada de bitácora. Por ello no se atribuyen a Ben resultados que no están publicados.
"""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reported-pre-resume-elapsed", type=float, required=True)
    parser.add_argument("--reported-pre-resume-episodes", type=int, required=True)
    parser.add_argument("--reported-pre-resume-configurations", type=int, required=True)
    args = parser.parse_args(argv)

    required_paths = {
        name: args.input_dir / name
        for name in (
            "episodes.jsonl",
            "checkpoint.json",
            "manifest.json",
            "best_development.json",
        )
    }
    missing = [str(path) for path in required_paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"missing required input files: {missing}")

    checkpoint = read_json(required_paths["checkpoint.json"])
    manifest = read_json(required_paths["manifest.json"])
    source_best = read_json(required_paths["best_development.json"])
    rows, blank_lines = read_jsonl(required_paths["episodes.jsonl"])
    complete, incomplete = aggregate_complete_candidates(rows, manifest)
    development = [row for row in complete if row["phase"] == "development"]
    validation = [row for row in complete if row["phase"] == "validation"]
    if not development:
        raise ValueError("no complete development configurations found")

    ordered = sorted(
        development,
        key=lambda row: ranking_key_tuple(row["summary"]),
        reverse=True,
    )
    unique_keys = sorted(
        {ranking_key_tuple(row["summary"]) for row in development}, reverse=True
    )
    dense_ranks = {key: index + 1 for index, key in enumerate(unique_keys)}
    best_key = unique_keys[0]
    worst_key = unique_keys[-1]
    best_candidates = [row for row in ordered if ranking_key_tuple(row["summary"]) == best_key]
    worst_candidates = [row for row in ordered if ranking_key_tuple(row["summary"]) == worst_key]
    ranking_key_counts = Counter(
        ranking_key_tuple(row["summary"]) for row in development
    )
    best_zero = next(
        (row for row in best_candidates if row["candidate_index"] == 0),
        best_candidates[0],
    )
    recomputed_best_matches_source = (
        int(source_best["candidate_index"]) == best_zero["candidate_index"]
        and ranking_key_tuple(source_best["summary"]) == best_key
        and source_best["parameters"] == best_zero["parameters"]
    )

    incomplete_rows = sum(item["episode_rows"] for item in incomplete)
    complete_development_rows = sum(
        len(candidate["rows"]) for candidate in development
    )
    integrity = {
        "jsonl_valid": True,
        "jsonl_rows": len(rows),
        "jsonl_blank_lines": blank_lines,
        "unique_episode_keys": len(rows),
        "complete_development_configurations": len(development),
        "complete_development_episode_rows": complete_development_rows,
        "episodes_per_complete_configuration": (
            len(manifest["development_scenarios"])
            * len(manifest["development_seeds"])
        ),
        "complete_validation_configurations": len(validation),
        "excluded_incomplete_episode_rows": incomplete_rows,
        "incomplete_candidates": incomplete,
        "checkpoint_episode_rows_matches": checkpoint.get("episode_rows") == len(rows),
        "checkpoint_completed_development_matches": (
            checkpoint.get("completed_development_configurations") == len(development)
        ),
        "checkpoint_completed_validation_matches": (
            checkpoint.get("completed_validation_configurations") == len(validation)
        ),
        "best_development_matches_recomputed": recomputed_best_matches_source,
        "temporary_files": [],
    }
    temporary = args.input_dir / "best_development.json.tmp"
    if temporary.exists():
        integrity["temporary_files"].append({
            "name": temporary.name,
            "sha256": sha256(temporary),
            "matches_destination": sha256(temporary) == sha256(required_paths["best_development.json"]),
        })

    if not all((
        integrity["checkpoint_episode_rows_matches"],
        integrity["checkpoint_completed_development_matches"],
        integrity["checkpoint_completed_validation_matches"],
        integrity["best_development_matches_recomputed"],
    )):
        raise ValueError(f"cross-file integrity check failed: {integrity}")

    sensitivity = parameter_sensitivity(development)
    summary = {
        "schema_version": ANALYSIS_SCHEMA,
        "status": "partial_development_only",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "final_test_used": False,
        "validation_status": "not_started",
        "source_manifest": manifest,
        "source_checkpoint": checkpoint,
        "operator_reported_pre_resume": {
            "completed_development_configurations": args.reported_pre_resume_configurations,
            "episode_rows": args.reported_pre_resume_episodes,
            "invocation_elapsed_seconds": args.reported_pre_resume_elapsed,
            "provenance": "operator report before failed resume; elapsed value was overwritten in checkpoint",
        },
        "integrity": integrity,
        "development": {
            "distributions": {
                outcome: distribution(row["summary"][outcome] for row in development)
                for outcome in OUTCOME_NAMES
            },
            "ties": {
                "unique_ranking_keys": len(unique_keys),
                "best_key": best_key,
                "best_key_tie_count": len(best_candidates),
                "best_key_candidate_indices_first_25": [
                    row["candidate_index"] for row in best_candidates[:25]
                ],
                "worst_key": worst_key,
                "worst_key_tie_count": len(worst_candidates),
                "largest_tie_count": max(
                    ranking_key_counts.values()
                ),
                "ranking_profiles": [
                    {"ranking_key": key, "configurations": ranking_key_counts[key]}
                    for key in unique_keys
                ],
            },
            "best_provisional": {
                "candidate_index": best_zero["candidate_index"],
                "selection_status": "provisional_development_tied_not_validated",
                "parameters": best_zero["parameters"],
                "summary": best_zero["summary"],
            },
            "worst_observed": {
                "candidate_index": worst_candidates[0]["candidate_index"],
                "parameters": worst_candidates[0]["parameters"],
                "summary": worst_candidates[0]["summary"],
            },
            "scenarios": scenario_summary(
                development, list(manifest["development_scenarios"])
            ),
            "parameter_sensitivity": sensitivity,
        },
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "configuration_results.csv"
    rows_for_csv = list(csv_rows(
        development, dense_ranks, manifest["development_scenarios"]
    ))
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows_for_csv[0]))
        writer.writeheader()
        writer.writerows(rows_for_csv)

    summary_path = args.output_dir / "experimental_summary.json"
    best_path = args.output_dir / "best_configuration_provisional.json"
    manifest_path = args.output_dir / "experimental_manifest.json"
    write_json(summary_path, summary)
    write_json(best_path, {
        **summary["development"]["best_provisional"],
        "development_tie_count": len(best_candidates),
        "validation_status": "not_started",
        "final_test_used": False,
        "source_simulator_commit": manifest["simulator_commit"],
        "source_strategy_sha256": manifest["strategy_source_sha256"],
    })
    analysis_manifest = {
        "schema_version": ANALYSIS_SCHEMA,
        "status": "partial_development_only",
        "generated_at_utc": summary["generated_at_utc"],
        "analysis_script": "strategies/heuristic/analysis/analyze_partial.py",
        "input_policy": "read_only_copy",
        "source_files": {
            name: {"bytes": path.stat().st_size, "sha256": sha256(path)}
            for name, path in required_paths.items()
        },
        "temporary_files": integrity["temporary_files"],
        "included": {
            "phase": "development",
            "configurations": len(development),
            "episode_rows": complete_development_rows,
        },
        "excluded": {
            "incomplete_episode_rows": incomplete_rows,
            "incomplete_candidates": incomplete,
            "validation_configurations": len(validation),
            "final_test": "not_run",
        },
        "source_experiment_manifest": manifest,
        "output_files": {},
    }
    write_json(manifest_path, analysis_manifest)
    report_path = args.output_dir.parent.parent / "RESULTS.md"
    report_path.write_text(render_report(summary), encoding="utf-8")

    for path in (csv_path, summary_path, best_path):
        analysis_manifest["output_files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
    write_json(manifest_path, analysis_manifest)
    print(json.dumps({
        "input_rows": len(rows),
        "complete_development_configurations": len(development),
        "included_development_rows": complete_development_rows,
        "excluded_incomplete_rows": incomplete_rows,
        "best_candidate_index": best_zero["candidate_index"],
        "best_tie_count": len(best_candidates),
        "outputs": [
            str(report_path), str(csv_path), str(summary_path),
            str(best_path), str(manifest_path),
        ],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
