"""Consolida corridas terminadas sin ejecutar el simulador.

El programa valida los episodios, manifiestos, CSV y agregados originales antes
de crear evidencia derivada. Nunca importa ni invoca políticas o simuladores.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile
from typing import Any, Iterable, Sequence


SCHEMA_VERSION = 1
GROUP_ORDER = ("portable", "oracle", "extended")
BASE_STRATEGY_ORDER = (
    "wait",
    "portable_threshold",
    "adaptive_score_v1",
    "neural_v3_controlled",
    "policy_value",
    "pure_mcts",
    "neural_guided_mcts",
    "agente_c",
)
STRATEGY_ORDER = BASE_STRATEGY_ORDER + ("agente_ga",)
BASELINES = ("wait", "portable_threshold")
SCIENTIFIC_EXPERIMENT_FIELDS = (
    "comparison_mode",
    "decision_days_override",
    "difficulty",
    "enemies",
    "environment_seeds",
    "horizon_days",
    "new_final_seed_set_selected",
    "policy_seeds",
    "randomized_start",
    "reserved_final_seeds_used",
    "scenarios",
    "search_depth",
    "search_simulations",
)
EPISODE_NUMERIC_FIELDS = (
    "restricted_survival_days",
    "food_unmet_dwarf_days",
    "hydration_unmet_dwarf_days",
    "drinks_produced",
    "actions_rejected",
    "pending_orders_total",
    "dwarf_days_alive",
    "wall_seconds",
    "cpu_seconds",
    "search_seconds",
    "search_transitions",
    "peak_rss_bytes",
    "decisions",
)
SUMMARY_FIELDS = (
    "episodes",
    "restricted_survival_mean",
    "restricted_survival_median",
    "restricted_survival_sample_sd",
    "censored_count",
    "censored_fraction",
    "food_unmet_dwarf_days_mean",
    "food_unmet_dwarf_days_total",
    "food_unmet_per_alive_dwarf_day",
    "hydration_unmet_dwarf_days_mean",
    "hydration_unmet_dwarf_days_total",
    "hydration_unmet_per_alive_dwarf_day",
    "drinks_produced_mean",
    "drinks_produced_total",
    "actions_rejected_mean",
    "actions_rejected_total",
    "pending_orders_mean",
    "pending_orders_total",
    "decisions_mean",
    "wall_seconds_mean",
    "wall_seconds_total",
    "cpu_seconds_mean",
    "cpu_seconds_total",
    "search_seconds_mean",
    "search_seconds_total",
    "search_transitions_mean",
    "search_transitions_total",
    "peak_rss_mib_mean",
    "peak_rss_mib_max",
)
PLOT_COLORS = {
    "portable": "#336B87",
    "oracle": "#A05C43",
    "extended": "#768966",
}
TRAINING_SEED_PROVENANCE = {
    "wait": {
        "scope": "sin entrenamiento", "seeds": (),
        "source_commit": "d0894fcf415e8f6d37a0ede0edf63e8afe88b64c",
        "source_path": "estudiantes/dwarf_fortress/simulator/dwarf_sim/policies.py",
        "note": "baseline determinista",
    },
    "portable_threshold": {
        "scope": "sin entrenamiento", "seeds": (),
        "source_commit": "a4aa7f5e821ea51bb59ce3757c8fa5faac2bef0a",
        "source_path": "estudiantes/dwarf_fortress/simulator/dwarf_sim/portable.py",
        "note": "baseline por umbral",
    },
    "adaptive_score_v1": {
        "scope": "selección en desarrollo; validación oficial consultada",
        "seeds": (1009, 1013, 1019, 1021, 2003, 2011, 2017, 2027),
        "source_commit": "ae235379f39138b18daec125176b26974f6e3e14",
        "source_path": "estudiantes/dwarf_fortress/strategies/heuristic/evidence/controlled_v1_2026-12-05/development_manifest.json | validation_manifest.json",
        "note": "parámetros v1 seleccionados en desarrollo",
    },
    "neural_v3_controlled": {
        "scope": "desarrollo/entrenamiento y validación oficial",
        "seeds": (1009, 1013, 1019, 1021, 2003, 2011, 2017, 2027),
        "source_commit": "82ad66dea7da1375ea5efb98cb23f3ff24bd7a31",
        "source_path": "estudiantes/dwarf_fortress/strategies/neural_network/config.py",
        "note": "las semillas oficiales fueron consultadas durante el desarrollo",
    },
    "policy_value": {
        "scope": "demostraciones de entrenamiento/validación en el rango 1000–1099",
        "seeds": tuple(range(1000, 1100)),
        "source_commit": "3b03b1104d5a8cdc5053d0406d940f65875c4ee2",
        "source_path": "estudiantes/dwarf_fortress/strategies/policy_value/cli.py",
        "note": "el cargador rechaza demostraciones fuera de este rango",
    },
    "pure_mcts": {
        "scope": "sin entrenamiento; búsqueda en línea por episodio", "seeds": (),
        "source_commit": "c9435230e868b2aced012edc3af7b518266c7a52",
        "source_path": "estudiantes/dwarf_fortress/strategies/mcts/policy.py",
        "note": "oráculo de búsqueda",
    },
    "neural_guided_mcts": {
        "scope": "checkpoint PolicyValue seleccionado, entrenado con demostraciones 1000–1099",
        "seeds": tuple(range(1000, 1100)),
        "source_commit": "5297e4042ebac71d4c3d5268894ddc967ae146d5",
        "source_path": "estudiantes/dwarf_fortress/strategies/neural_mcts/RESULTS.md | ../policy_value/cli.py",
        "note": "el checkpoint v2 de semillas 1300–1399 no fue el seleccionado",
    },
    "agente_c": {
        "scope": "entrenamiento con semillas de entorno 0–899",
        "seeds": tuple(range(0, 900)),
        "source_commit": "4f3a7e6caaf040ea50a18f45a99f80c8868dce29",
        "source_path": "estudiantes/dwarf_fortress/rl/agente_c.py",
        "note": "solapamiento confirmado con las 20 semillas exploratorias",
    },
    "agente_ga": {
        "scope": "entrenamiento evolutivo con semillas de entorno 0–899",
        "seeds": tuple(range(0, 900)),
        "source_commit": "39322ceef9bc108a66dd5417ef47a1b78a831298",
        "source_path": "estudiantes/dwarf_fortress/ga/agente_ga.py",
        "note": "genoma congelado; solapamiento confirmado con las 20 semillas exploratorias",
    },
}


class ValidationError(RuntimeError):
    """Un resultado original no cumple el contrato del evaluador."""


@dataclass(frozen=True)
class RunAudit:
    path: Path
    manifest: dict[str, Any]
    episodes: tuple[dict[str, Any], ...]
    input_hashes: dict[str, str]


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: Sequence[dict[str, Any]], fieldnames: Sequence[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(fieldnames), extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def run_git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=repo, check=True, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    return completed.stdout.strip()


def logical_key(row: dict[str, Any]) -> tuple[str, str, int, int]:
    return (
        str(row["strategy"]), str(row["scenario"]),
        int(row["environment_seed"]), int(row["policy_seed"]),
    )


def block_key(row: dict[str, Any]) -> tuple[str, int, int]:
    return str(row["scenario"]), int(row["environment_seed"]), int(row["policy_seed"])


def scalar_csv_value(value: Any) -> str:
    return "" if value is None else str(value)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def _validate_episode(row: dict[str, Any], path: Path, manifest: dict[str, Any]) -> None:
    experiment = manifest["experiment"]
    strategy = str(row.get("strategy"))
    preflight = manifest["strategy_preflight"].get(strategy)
    require(row.get("schema_version") == SCHEMA_VERSION, f"schema incompatible: {path}")
    require(row.get("status") == "complete", f"episodio no completo: {path}")
    require(row.get("run_id") == manifest["run_id"], f"run_id incompatible: {path}")
    require(row.get("manifest_id") == manifest["manifest_id"], f"manifest_id incompatible: {path}")
    require(row.get("job_id") == path.stem, f"job_id no coincide con archivo: {path}")
    require(strategy in experiment["strategies"], f"estrategia no declarada: {path}")
    require(preflight is not None, f"preflight ausente para {strategy}")
    require(row.get("scenario") in experiment["scenarios"], f"escenario no declarado: {path}")
    require(row.get("environment_seed") in experiment["environment_seeds"], f"semilla no declarada: {path}")
    require(row.get("policy_seed") in experiment["policy_seeds"], f"policy_seed no declarada: {path}")
    require(row.get("horizon_days") == experiment["horizon_days"], f"horizonte incompatible: {path}")
    require(row.get("difficulty") == experiment["difficulty"], f"dificultad incompatible: {path}")
    require(row.get("enemies") == experiment["enemies"], f"enemigos incompatibles: {path}")
    require(row.get("randomized_start") == experiment["randomized_start"], f"inicio incompatible: {path}")
    require(row.get("group") == preflight["group"], f"grupo incompatible: {path}")
    require(bool(row.get("oracle")) == bool(preflight["oracle"]), f"indicador oráculo incompatible: {path}")
    require(row.get("native_decision_days") == preflight["native_decision_days"], f"cadencia nativa incompatible: {path}")
    expected_decision_days = experiment["decision_days_override"] or preflight["native_decision_days"]
    require(row.get("decision_days") == expected_decision_days, f"cadencia aplicada incompatible: {path}")
    require(bool(row.get("frequency_override")) == (experiment["decision_days_override"] is not None), f"override incompatible: {path}")
    require(row.get("parameters_unchanged") is True, f"parámetros cambiaron: {path}")
    require(row.get("parameter_fingerprint_before") == row.get("parameter_fingerprint_after"), f"huella de parámetros cambió: {path}")
    for field in EPISODE_NUMERIC_FIELDS:
        value = row.get(field)
        require(isinstance(value, (int, float)) and not isinstance(value, bool), f"métrica {field} inválida: {path}")
        require(math.isfinite(float(value)) and float(value) >= 0, f"métrica {field} fuera de rango: {path}")
    survival = float(row["restricted_survival_days"])
    horizon = float(row["horizon_days"])
    require(survival <= horizon, f"supervivencia supera el horizonte: {path}")
    require(bool(row.get("censored")) == (survival == horizon), f"censura incompatible con supervivencia: {path}")


def _validate_jobs(run_dir: Path, episodes: Sequence[dict[str, Any]]) -> None:
    job_paths = sorted((run_dir / "jobs").glob("*.json"))
    require(len(job_paths) == len(episodes), f"número de jobs incompatible en {run_dir}")
    expected = {str(row["job_id"]): row for row in episodes}
    seen: set[str] = set()
    for path in job_paths:
        job = read_json(path)
        job_id = str(job.get("job_id"))
        require(job_id == path.stem, f"job_id no coincide con nombre: {path}")
        require(job_id in expected, f"job sin episodio: {path}")
        require(job_id not in seen, f"job duplicado: {job_id}")
        seen.add(job_id)
        episode = expected[job_id]
        for field in ("run_id", "manifest_id", "strategy", "scenario", "environment_seed", "policy_seed", "horizon_days", "decision_days"):
            require(job.get(field) == episode.get(field), f"job/episodio difieren en {field}: {path}")


def _validate_csv(run_dir: Path, episodes: Sequence[dict[str, Any]]) -> None:
    csv_path = run_dir / "episodes_valid.csv"
    with csv_path.open("r", encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    require(len(rows) == len(episodes), f"CSV no contiene todos los episodios: {csv_path}")
    episode_by_job = {str(row["job_id"]): row for row in episodes}
    require(len(episode_by_job) == len(episodes), f"job_id duplicado en episodios: {run_dir}")
    require(len({row.get("job_id") for row in rows}) == len(rows), f"job_id duplicado en CSV: {csv_path}")
    for csv_row in rows:
        job_id = csv_row.get("job_id", "")
        require(job_id in episode_by_job, f"fila CSV sin episodio: {job_id}")
        episode = episode_by_job[job_id]
        scalar_episode = {
            key: scalar_csv_value(value)
            for key, value in episode.items()
            if isinstance(value, (str, int, float, bool)) or value is None
        }
        require(set(csv_row) == set(scalar_episode), f"columnas CSV incompatibles para {job_id}")
        for field, expected in scalar_episode.items():
            require(csv_row[field] == expected, f"CSV difiere del JSON en {field} para {job_id}")


def evaluator_style_summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    survival = [float(row["restricted_survival_days"]) for row in rows]
    return {
        "episodes": len(rows),
        "restricted_survival_mean": statistics.mean(survival),
        "restricted_survival_median": statistics.median(survival),
        "restricted_survival_sample_sd": statistics.stdev(survival) if len(survival) > 1 else 0.0,
        "censored_fraction": statistics.mean(bool(row["censored"]) for row in rows),
        "food_unmet_dwarf_days_mean": statistics.mean(row["food_unmet_dwarf_days"] for row in rows),
        "hydration_unmet_dwarf_days_mean": statistics.mean(row["hydration_unmet_dwarf_days"] for row in rows),
        "drinks_produced_mean": statistics.mean(row["drinks_produced"] for row in rows),
        "actions_rejected_total": sum(row["actions_rejected"] for row in rows),
        "pending_orders_total": sum(row["pending_orders_total"] for row in rows),
        "wall_seconds_total": sum(row["wall_seconds"] for row in rows),
        "cpu_seconds_total": sum(row["cpu_seconds"] for row in rows),
        "search_transitions_total": sum(row["search_transitions"] for row in rows),
        "all_parameters_unchanged": all(row.get("parameters_unchanged") for row in rows),
        "decision_days": sorted({row["decision_days"] for row in rows}),
    }


def _same_number(left: Any, right: Any) -> bool:
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isclose(float(left), float(right), rel_tol=1e-12, abs_tol=1e-12)
    return left == right


def _validate_aggregate(run_dir: Path, manifest: dict[str, Any], episodes: Sequence[dict[str, Any]]) -> None:
    aggregate = read_json(run_dir / "aggregate.json")
    require(aggregate.get("valid_episode_count") == len(episodes), f"conteo agregado incompatible: {run_dir}")
    require(aggregate.get("invalid_episode_count") == 0, f"agregado reporta episodios inválidos: {run_dir}")
    require(aggregate.get("invalid_episodes") == [], f"lista de inválidos no vacía: {run_dir}")
    require(aggregate.get("paired_comparison_complete") is True, f"pares incompletos en agregado: {run_dir}")
    require(aggregate.get("incomplete_pairs") == [], f"pares faltantes en agregado: {run_dir}")
    require(read_json(run_dir / "incomplete_pairs.json") == [], f"incomplete_pairs no está vacío: {run_dir}")
    require(aggregate.get("run_id") == manifest["run_id"], f"run_id agregado incompatible: {run_dir}")
    require(aggregate.get("manifest_id") == manifest["manifest_id"], f"manifest_id agregado incompatible: {run_dir}")
    by_strategy: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in episodes:
        by_strategy[str(row["strategy"])].append(row)
    for strategy, rows in by_strategy.items():
        group = str(rows[0]["group"])
        recorded = aggregate["groups"][group][strategy]
        expected = evaluator_style_summary(rows)
        require(set(recorded) == set(expected), f"campos agregados incompatibles para {strategy}")
        for field, value in expected.items():
            require(_same_number(recorded[field], value), f"agregado difiere en {strategy}.{field}")


def validate_run(run_dir: Path) -> RunAudit:
    run_dir = run_dir.resolve()
    required_files = ("manifest.json", "aggregate.json", "episodes_valid.csv", "incomplete_pairs.json")
    for name in required_files:
        require((run_dir / name).is_file(), f"falta {name} en {run_dir}")
    manifest = read_json(run_dir / "manifest.json")
    require(manifest.get("schema_version") == SCHEMA_VERSION, f"schema de manifiesto incompatible: {run_dir}")
    require(manifest.get("run_id") == run_dir.name, f"run_id no coincide con directorio: {run_dir}")
    episode_paths = sorted((run_dir / "episodes").glob("*.json"))
    require(episode_paths, f"no hay episodios en {run_dir}")
    episodes: list[dict[str, Any]] = []
    seen_jobs: set[str] = set()
    seen_logical: set[tuple[str, str, int, int]] = set()
    input_hashes = {name: sha256_file(run_dir / name) for name in required_files}
    for path in episode_paths:
        row = read_json(path)
        _validate_episode(row, path, manifest)
        job_id = str(row["job_id"])
        key = logical_key(row)
        require(job_id not in seen_jobs, f"job_id duplicado: {job_id}")
        require(key not in seen_logical, f"episodio lógico duplicado: {key}")
        seen_jobs.add(job_id)
        seen_logical.add(key)
        episodes.append(row)
        input_hashes[f"episodes/{path.name}"] = sha256_file(path)
    experiment = manifest["experiment"]
    expected = {
        (strategy, scenario, int(env_seed), int(policy_seed))
        for strategy in experiment["strategies"]
        for scenario in experiment["scenarios"]
        for env_seed in experiment["environment_seeds"]
        for policy_seed in experiment["policy_seeds"]
    }
    require(seen_logical == expected, f"episodios faltantes o extra en {run_dir}: faltan={sorted(expected-seen_logical)}, extra={sorted(seen_logical-expected)}")
    _validate_jobs(run_dir, episodes)
    _validate_csv(run_dir, episodes)
    _validate_aggregate(run_dir, manifest, episodes)
    return RunAudit(run_dir, manifest, tuple(episodes), input_hashes)


def validate_combined(audits: Sequence[RunAudit]) -> dict[str, Any]:
    require(len(audits) >= 2, "se requieren al menos dos corridas extensas")
    manifests = [audit.manifest for audit in audits]
    reference = manifests[0]
    config_rows: list[dict[str, Any]] = []
    discrepancies: list[str] = []
    for field in SCIENTIFIC_EXPERIMENT_FIELDS:
        values = [manifest["experiment"].get(field) for manifest in manifests]
        same = all(value == values[0] for value in values[1:])
        config_rows.append({
            "section": "experiment", "field": field, "equivalent": same,
            **{f"run_{index+1}": canonical_json(value) for index, value in enumerate(values)},
        })
        if not same:
            discrepancies.append(f"experiment.{field}")
    top_checks = {
        "schema_version": [manifest.get("schema_version") for manifest in manifests],
        "evaluator_source_sha256": [manifest.get("evaluator_source_sha256") for manifest in manifests],
        "simulator": [manifest.get("simulator") for manifest in manifests],
        "repository.branch": [manifest.get("repository", {}).get("branch") for manifest in manifests],
        "repository.head": [manifest.get("repository", {}).get("head") for manifest in manifests],
        "host.python": [manifest.get("host", {}).get("python") for manifest in manifests],
        "host.platform": [manifest.get("host", {}).get("platform") for manifest in manifests],
        "host.psutil": [manifest.get("host", {}).get("psutil") for manifest in manifests],
        "artifact_root": [manifest.get("experiment", {}).get("artifact_root") for manifest in manifests],
    }
    for field, values in top_checks.items():
        same = all(value == values[0] for value in values[1:])
        config_rows.append({
            "section": "runtime", "field": field, "equivalent": same,
            **{f"run_{index+1}": canonical_json(value) for index, value in enumerate(values)},
        })
        if not same:
            discrepancies.append(field)
    provenance_fields = {
        "evaluator_source_sha256", "repository.branch", "repository.head",
        "host.python", "host.platform", "host.psutil", "artifact_root",
    }
    provenance_discrepancies = [
        field for field in discrepancies if field in provenance_fields
    ]
    discrepancies = [
        field for field in discrepancies if field not in provenance_fields
    ]
    all_episodes = [row for audit in audits for row in audit.episodes]
    all_jobs = [str(row["job_id"]) for row in all_episodes]
    all_keys = [logical_key(row) for row in all_episodes]
    require(len(all_jobs) == len(set(all_jobs)), "job_id duplicado entre corridas")
    require(len(all_keys) == len(set(all_keys)), "episodio lógico duplicado entre corridas")
    strategies = tuple(strategy for strategy in STRATEGY_ORDER if any(row["strategy"] == strategy for row in all_episodes))
    observed_strategies = {str(row["strategy"]) for row in all_episodes}
    require(
        observed_strategies <= set(STRATEGY_ORDER),
        f"políticas desconocidas: {sorted(observed_strategies-set(STRATEGY_ORDER))}",
    )
    require(
        set(BASE_STRATEGY_ORDER) <= observed_strategies,
        "faltan políticas de la evidencia histórica: "
        f"{sorted(set(BASE_STRATEGY_ORDER)-observed_strategies)}",
    )
    expected_blocks = {
        (scenario, int(env_seed), int(policy_seed))
        for scenario in reference["experiment"]["scenarios"]
        for env_seed in reference["experiment"]["environment_seeds"]
        for policy_seed in reference["experiment"]["policy_seeds"]
    }
    observed_by_block: dict[tuple[str, int, int], set[str]] = defaultdict(set)
    for row in all_episodes:
        observed_by_block[block_key(row)].add(str(row["strategy"]))
    require(set(observed_by_block) == expected_blocks, "bloques experimentales faltantes o extra")
    for key, present in observed_by_block.items():
        require(present == observed_strategies, f"políticas incompletas en bloque {key}: {sorted(observed_strategies-present)}")
    require(len(all_episodes) == len(expected_blocks) * len(strategies), "conteo combinado incompatible")
    return {
        "episodes": all_episodes,
        "strategies": strategies,
        "blocks": len(expected_blocks),
        "config_rows": config_rows,
        "configuration_equivalent": not discrepancies,
        "configuration_discrepancies": discrepancies,
        "provenance_equivalent": not provenance_discrepancies,
        "provenance_discrepancies": provenance_discrepancies,
    }


def summarize(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    require(bool(rows), "no se puede resumir un grupo vacío")
    survival = [float(row["restricted_survival_days"]) for row in rows]
    food_total = sum(float(row["food_unmet_dwarf_days"]) for row in rows)
    hydration_total = sum(float(row["hydration_unmet_dwarf_days"]) for row in rows)
    alive_total = sum(float(row["dwarf_days_alive"]) for row in rows)
    rss_mib = [float(row["peak_rss_bytes"]) / (1024 * 1024) for row in rows]
    return {
        "episodes": len(rows),
        "restricted_survival_mean": statistics.mean(survival),
        "restricted_survival_median": statistics.median(survival),
        "restricted_survival_sample_sd": statistics.stdev(survival) if len(survival) > 1 else 0.0,
        "censored_count": sum(bool(row["censored"]) for row in rows),
        "censored_fraction": statistics.mean(bool(row["censored"]) for row in rows),
        "food_unmet_dwarf_days_mean": statistics.mean(float(row["food_unmet_dwarf_days"]) for row in rows),
        "food_unmet_dwarf_days_total": food_total,
        "food_unmet_per_alive_dwarf_day": food_total / alive_total if alive_total else "",
        "hydration_unmet_dwarf_days_mean": statistics.mean(float(row["hydration_unmet_dwarf_days"]) for row in rows),
        "hydration_unmet_dwarf_days_total": hydration_total,
        "hydration_unmet_per_alive_dwarf_day": hydration_total / alive_total if alive_total else "",
        "drinks_produced_mean": statistics.mean(float(row["drinks_produced"]) for row in rows),
        "drinks_produced_total": sum(float(row["drinks_produced"]) for row in rows),
        "actions_rejected_mean": statistics.mean(float(row["actions_rejected"]) for row in rows),
        "actions_rejected_total": sum(float(row["actions_rejected"]) for row in rows),
        "pending_orders_mean": statistics.mean(float(row["pending_orders_total"]) for row in rows),
        "pending_orders_total": sum(float(row["pending_orders_total"]) for row in rows),
        "decisions_mean": statistics.mean(float(row["decisions"]) for row in rows),
        "wall_seconds_mean": statistics.mean(float(row["wall_seconds"]) for row in rows),
        "wall_seconds_total": sum(float(row["wall_seconds"]) for row in rows),
        "cpu_seconds_mean": statistics.mean(float(row["cpu_seconds"]) for row in rows),
        "cpu_seconds_total": sum(float(row["cpu_seconds"]) for row in rows),
        "search_seconds_mean": statistics.mean(float(row["search_seconds"]) for row in rows),
        "search_seconds_total": sum(float(row["search_seconds"]) for row in rows),
        "search_transitions_mean": statistics.mean(float(row["search_transitions"]) for row in rows),
        "search_transitions_total": sum(float(row["search_transitions"]) for row in rows),
        "peak_rss_mib_mean": statistics.mean(rss_mib),
        "peak_rss_mib_max": max(rss_mib),
    }


def grouped_summaries(episodes: Sequence[dict[str, Any]], keys: Sequence[str]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in episodes:
        grouped[tuple(row[key] for key in keys)].append(row)
    results = []
    for key_values, rows in grouped.items():
        result = {key: value for key, value in zip(keys, key_values)}
        result.update(summarize(rows))
        results.append(result)
    order = {name: index for index, name in enumerate(STRATEGY_ORDER)}
    results.sort(key=lambda row: tuple(order.get(row.get(key), row.get(key)) if key == "strategy" else row.get(key) for key in keys))
    return results


def episode_public_row(row: dict[str, Any]) -> dict[str, Any]:
    fields = (
        "run_id", "manifest_id", "job_id", "strategy", "group", "oracle",
        "scenario", "environment_seed", "policy_seed", "horizon_days",
        "decision_days", "native_decision_days", "frequency_override",
        "restricted_survival_days", "censored", "dwarf_days_alive",
        "alive_at_end", "food_unmet_dwarf_days", "hydration_unmet_dwarf_days",
        "drinks_produced", "actions_rejected", "pending_orders_total",
        "decisions", "wall_seconds", "cpu_seconds", "search_seconds",
        "search_transitions", "peak_rss_bytes", "parameters_unchanged",
        "parameter_fingerprint_before", "parameter_fingerprint_after",
    )
    return {field: row.get(field) for field in fields}


def paired_tables(
    episodes: Sequence[dict[str, Any]],
    strategies: Sequence[str] | None = None,
    baselines: Sequence[str] = BASELINES,
    targets: Sequence[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    strategies = tuple(strategies or (
        name for name in STRATEGY_ORDER
        if any(row["strategy"] == name for row in episodes)
    ))
    baselines = tuple(baselines)
    targets = tuple(targets or strategies)
    require(set(baselines) <= set(strategies), "baseline pareado ausente")
    require(set(targets) <= set(strategies), "política pareada ausente")
    index = {(str(row["strategy"]),) + block_key(row): row for row in episodes}
    blocks = sorted({block_key(row) for row in episodes})
    block_rows: list[dict[str, Any]] = []
    for baseline in baselines:
        for target in targets:
            if target == baseline:
                continue
            for scenario, env_seed, policy_seed in blocks:
                target_row = index[(target, scenario, env_seed, policy_seed)]
                baseline_row = index[(baseline, scenario, env_seed, policy_seed)]
                difference = float(target_row["restricted_survival_days"]) - float(baseline_row["restricted_survival_days"])
                outcome = "win" if difference > 0 else "loss" if difference < 0 else "tie"
                block_rows.append({
                    "baseline": baseline, "strategy": target, "scenario": scenario,
                    "environment_seed": env_seed, "policy_seed": policy_seed,
                    "strategy_survival_days": target_row["restricted_survival_days"],
                    "baseline_survival_days": baseline_row["restricted_survival_days"],
                    "difference_days": difference, "outcome": outcome,
                })
    aggregate_rows: list[dict[str, Any]] = []
    scopes: list[tuple[str, str | int, Any]] = [("global", "all", lambda row: True)]
    scenarios = sorted({str(row["scenario"]) for row in block_rows})
    seeds = sorted({int(row["environment_seed"]) for row in block_rows})
    scopes.extend(("scenario", scenario, lambda row, scenario=scenario: row["scenario"] == scenario) for scenario in scenarios)
    scopes.extend(("seed", seed, lambda row, seed=seed: row["environment_seed"] == seed) for seed in seeds)
    for baseline in baselines:
        for target in targets:
            if target == baseline:
                continue
            candidates = [row for row in block_rows if row["baseline"] == baseline and row["strategy"] == target]
            for scope, scope_value, predicate in scopes:
                rows = [row for row in candidates if predicate(row)]
                differences = [float(row["difference_days"]) for row in rows]
                outcomes = Counter(str(row["outcome"]) for row in rows)
                aggregate_rows.append({
                    "baseline": baseline, "strategy": target,
                    "scope": scope, "scope_value": scope_value,
                    "pairs": len(rows), "wins": outcomes["win"],
                    "ties": outcomes["tie"], "losses": outcomes["loss"],
                    "mean_difference_days": statistics.mean(differences),
                    "median_difference_days": statistics.median(differences),
                    "sample_sd_difference_days": statistics.stdev(differences) if len(differences) > 1 else 0.0,
                })
    return block_rows, aggregate_rows


def policy_contract_rows(
    manifests: Sequence[dict[str, Any]], strategies: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    preflight: dict[str, dict[str, Any]] = {}
    for manifest in manifests:
        for name, details in manifest["strategy_preflight"].items():
            require(name not in preflight, f"política repetida entre manifiestos: {name}")
            preflight[name] = details
    rows = []
    strategies = tuple(strategies or (name for name in STRATEGY_ORDER if name in preflight))
    for strategy in strategies:
        details = preflight[strategy]
        artifacts = [
            f"{item['key']}:{item['required_sha256']}"
            for item in details.get("artifacts", [])
        ]
        dependencies = [
            f"{item['module']} actual={item.get('actual_version')} esperado={item.get('expected_version_prefix')} coincide={item.get('matches')}"
            for item in details.get("dependencies", [])
        ]
        rows.append({
            "strategy": strategy, "group": details["group"], "oracle": details["oracle"],
            "native_decision_days": details["native_decision_days"],
            "observation_contract": details["observation_contract"],
            "action_contract": details["action_contract"],
            "implementation": details["implementation"], "source_ref": details["source_ref"],
            "source_commit": details["source_commit"],
            "original_conditions": details["original_conditions"],
            "artifacts": " | ".join(artifacts), "dependencies": " | ".join(dependencies),
            "warnings": " | ".join(details.get("warnings", [])),
        })
    return rows


def seed_overlap_rows(
    evaluation_seeds: Sequence[int], strategies: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    evaluated = tuple(sorted({int(seed) for seed in evaluation_seeds}))
    rows = []
    for strategy in tuple(strategies or STRATEGY_ORDER):
        evidence = TRAINING_SEED_PROVENANCE[strategy]
        documented = set(int(seed) for seed in evidence["seeds"])
        overlap = tuple(seed for seed in evaluated if seed in documented)
        rows.append({
            "strategy": strategy,
            "evaluation_seeds": " ".join(str(seed) for seed in evaluated),
            "training_or_selection_seed_scope": evidence["scope"],
            "documented_overlap_count": len(overlap),
            "documented_overlap_seeds": " ".join(str(seed) for seed in overlap),
            "assessment": "confirmed_overlap" if overlap else "no_documented_overlap",
            "source_commit": evidence["source_commit"],
            "source_path": evidence["source_path"],
            "note": evidence["note"],
        })
    return rows


def source_provenance_rows(manifests: Sequence[dict[str, Any]], repo_root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for manifest in manifests:
        for strategy, details in manifest["strategy_preflight"].items():
            for source in details.get("sources", []):
                key = (str(source["path"]), str(source["source_commit"]))
                if key in seen:
                    continue
                seen.add(key)
                local_path = repo_root / source["path"]
                local_blob = run_git(repo_root, "hash-object", str(local_path)) if local_path.is_file() else ""
                commit_blob = run_git(repo_root, "rev-parse", f"{source['source_commit']}:{source['path']}")
                rows.append({
                    "strategy": strategy, "path": source["path"],
                    "source_commit": source["source_commit"],
                    "manifest_expected_git_blob": source["expected_git_blob"],
                    "manifest_actual_git_blob": source["actual_git_blob"],
                    "current_local_git_blob": local_blob, "commit_git_blob": commit_blob,
                    "all_match": bool(source.get("matches")) and len({source["expected_git_blob"], source["actual_git_blob"], local_blob, commit_blob}) == 1,
                })
    require(all(row["all_match"] for row in rows), "algún archivo fuente ya no coincide con su commit")
    return rows


def model_rows(manifests: Sequence[dict[str, Any]], model_root: Path, backup_root: Path | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    backup_models = backup_root / "dwarf_fortress_evaluacion_modelos" if backup_root else None
    for manifest in manifests:
        artifact_root = Path(manifest["experiment"]["artifact_root"])
        for strategy, details in manifest["strategy_preflight"].items():
            for artifact in details.get("artifacts", []):
                manifest_path = Path(artifact["path"])
                try:
                    relative = manifest_path.relative_to(artifact_root)
                except ValueError as exc:
                    raise ValidationError(f"artefacto fuera de artifact_root: {manifest_path}") from exc
                key = (artifact["key"], str(relative))
                if key in seen:
                    continue
                seen.add(key)
                current = model_root / relative
                require(current.is_file(), f"modelo ausente: {current}")
                current_hash = sha256_file(current)
                backup_path = backup_models / relative if backup_models else None
                backup_hash = sha256_file(backup_path) if backup_path and backup_path.is_file() else ""
                required_hash = str(artifact["required_sha256"])
                require(current_hash == required_hash, f"hash de modelo incompatible: {current}")
                rows.append({
                    "artifact_key": artifact["key"], "relative_path": str(relative).replace("\\", "/"),
                    "strategies": strategy, "bytes": current.stat().st_size,
                    "required_sha256": required_hash, "manifest_actual_sha256": artifact.get("actual_sha256"),
                    "current_sha256": current_hash, "backup_sha256": backup_hash,
                    "all_match": current_hash == required_hash and (not backup_models or backup_hash == required_hash),
                })
    for row in rows:
        strategies = []
        for manifest in manifests:
            for strategy, details in manifest["strategy_preflight"].items():
                if any(item["key"] == row["artifact_key"] for item in details.get("artifacts", [])):
                    strategies.append(strategy)
        row["strategies"] = " | ".join(sorted(set(strategies)))
    return rows


def compare_tree(original: Path, backup: Path) -> dict[str, Any]:
    original_files = {str(path.relative_to(original)).replace("\\", "/"): path for path in original.rglob("*") if path.is_file()}
    backup_files = {str(path.relative_to(backup)).replace("\\", "/"): path for path in backup.rglob("*") if path.is_file()}
    missing = sorted(set(original_files) - set(backup_files))
    extra = sorted(set(backup_files) - set(original_files))
    mismatched = sorted(
        relative for relative in set(original_files) & set(backup_files)
        if sha256_file(original_files[relative]) != sha256_file(backup_files[relative])
    )
    timestamp_only: list[str] = []
    semantic_mismatches: list[str] = []
    for relative in mismatched:
        if relative == "aggregate.json":
            original_json = read_json(original_files[relative])
            backup_json = read_json(backup_files[relative])
            original_json.pop("generated_utc", None)
            backup_json.pop("generated_utc", None)
            if original_json == backup_json:
                timestamp_only.append(relative)
                continue
        semantic_mismatches.append(relative)
    return {
        "tree": original.name, "original_files": len(original_files),
        "backup_files": len(backup_files), "missing_count": len(missing),
        "extra_count": len(extra), "hash_mismatch_count": len(mismatched),
        "exact_match": not missing and not extra and not mismatched,
        "content_match_ignoring_aggregate_timestamp": not missing and not extra and not semantic_mismatches,
        "missing": " | ".join(missing), "extra": " | ".join(extra),
        "hash_mismatches": " | ".join(mismatched),
        "timestamp_only_mismatches": " | ".join(timestamp_only),
        "semantic_mismatches": " | ".join(semantic_mismatches),
    }


def copy_evidence_inputs(output: Path, audits: Sequence[RunAudit], pilot_run: Path | None) -> None:
    for audit in audits:
        target = output / "manifests" / f"{audit.path.name}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(audit.path / "manifest.json", target)
    if pilot_run:
        pilot_target = output / "pilot"
        pilot_target.mkdir(parents=True, exist_ok=True)
        for name in ("manifest.json", "aggregate.json", "episodes_valid.csv", "incomplete_pairs.json"):
            source = pilot_run / name
            require(source.is_file(), f"falta archivo de piloto: {source}")
            shutil.copy2(source, pilot_target / name)


def _load_matplotlib():
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "dwarf_eval_matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def create_plots(
    output: Path, episodes: Sequence[dict[str, Any]],
    global_rows: Sequence[dict[str, Any]], scenario_rows: Sequence[dict[str, Any]],
    scenario_order: Sequence[str], strategies: Sequence[str],
) -> None:
    strategies = tuple(strategies)
    plt = _load_matplotlib()
    plot_dir = output / "figures"
    plot_dir.mkdir(parents=True, exist_ok=True)
    by_strategy = {strategy: [row for row in episodes if row["strategy"] == strategy] for strategy in strategies}
    colors = [PLOT_COLORS[rows[0]["group"]] for rows in by_strategy.values()]
    labels = [name.replace("_", "\n") for name in strategies]

    fig, ax = plt.subplots(figsize=(12, 6.5))
    box = ax.boxplot(
        [[row["restricted_survival_days"] for row in by_strategy[name]] for name in strategies],
        labels=labels, patch_artist=True, showmeans=True,
        meanprops={"marker": "o", "markerfacecolor": "white", "markeredgecolor": "black", "markersize": 4},
    )
    for patch, color in zip(box["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
    ax.axhline(168, color="#666666", linestyle="--", linewidth=1, label="Horizonte (168 días)")
    ax.set_ylabel("Supervivencia restringida (días)")
    ax.set_title("Distribución de supervivencia por sistema congelado")
    ax.legend(loc="lower right")
    ax.grid(axis="y", color="#DDDDDD", linewidth=0.6)
    fig.tight_layout()
    fig.savefig(plot_dir / "survival_by_strategy.png", dpi=160)
    plt.close(fig)

    scenarios = list(scenario_order)
    matrix = []
    lookup = {(row["strategy"], row["scenario"]): row for row in scenario_rows}
    for strategy in strategies:
        matrix.append([lookup[(strategy, scenario)]["restricted_survival_mean"] for scenario in scenarios])
    fig, ax = plt.subplots(figsize=(10, 7))
    image = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=168, aspect="auto")
    ax.set_xticks(range(len(scenarios)), [name.replace("_", "\n") for name in scenarios])
    ax.set_yticks(range(len(strategies)), [name.replace("_", " ") for name in strategies])
    for y, row in enumerate(matrix):
        for x, value in enumerate(row):
            ax.text(x, y, f"{value:.1f}", ha="center", va="center", color="white" if value > 100 else "black", fontsize=8)
    ax.set_title("Supervivencia media por escenario (días)")
    fig.colorbar(image, ax=ax, label="Días")
    fig.tight_layout()
    fig.savefig(plot_dir / "survival_by_scenario.png", dpi=160)
    plt.close(fig)

    global_lookup = {row["strategy"]: row for row in global_rows}
    def bar_plot(filename: str, values: Sequence[float], title: str, ylabel: str, log: bool = False) -> None:
        fig, ax = plt.subplots(figsize=(14, 6.5))
        positions = list(range(len(strategies)))
        ax.bar(positions, values, color=colors)
        ax.set_xticks(positions, labels)
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        if log:
            ax.set_yscale("log")
        ax.grid(axis="y", color="#DDDDDD", linewidth=0.6)
        fig.tight_layout()
        fig.savefig(plot_dir / filename, dpi=160)
        plt.close(fig)

    bar_plot(
        "censored_fraction.png",
        [global_lookup[name]["censored_fraction"] for name in strategies],
        "Episodios que alcanzaron el horizonte", "Proporción censurada",
    )
    bar_plot(
        "computational_cost.png",
        [global_lookup[name]["wall_seconds_mean"] for name in strategies],
        "Costo computacional observado", "Segundos de pared por episodio (escala logarítmica)", True,
    )
    bar_plot(
        "pending_orders.png",
        [global_lookup[name]["pending_orders_mean"] for name in strategies],
        "Órdenes pendientes al terminar", "Órdenes pendientes medias por episodio",
    )


def _fmt(value: Any, digits: int = 2) -> str:
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def report_markdown(
    combined: dict[str, Any], global_rows: Sequence[dict[str, Any]],
    scenario_rows: Sequence[dict[str, Any]], paired_rows: Sequence[dict[str, Any]],
    ga_paired_rows: Sequence[dict[str, Any]],
    policy_rows: Sequence[dict[str, Any]], model_verification: Sequence[dict[str, Any]],
    backup_rows: Sequence[dict[str, Any]], seed_audit: Sequence[dict[str, Any]],
    audits: Sequence[RunAudit], pilot_run: Path | None,
) -> str:
    global_lookup = {row["strategy"]: row for row in global_rows}
    strategies = tuple(combined["strategies"])
    overlap_names = [row["strategy"] for row in seed_audit if row["assessment"] == "confirmed_overlap"]
    evidence_version = "v2" if "agente_ga" in strategies else "v1"
    lines = [
        "# Evidencia de evaluación exploratoria a 168 días",
        "",
        f"Esta carpeta consolida {len(audits)} corridas terminadas del simulador. No contiene nuevas simulaciones, entrenamiento ni modificaciones de políticas. La evaluación es exploratoria en simulación; no es una prueba final independiente ni una evaluación en Dwarf Fortress real.",
        "",
        "## Integridad",
        "",
        f"- Episodios válidos: **{len(combined['episodes'])} de {len(combined['episodes'])}**.",
        f"- Bloques completos: **{combined['blocks']}**; cada bloque contiene {len(strategies)} políticas.",
        "- Duplicados por `job_id` o por política, escenario, semilla de entorno y semilla de política: **0**.",
        "- Todos los episodios tienen `status=complete`, parámetros sin cambios, manifiesto correcto y CSV/agregado coherente.",
        f"- Configuración científica equivalente entre corridas: **{'sí' if combined['configuration_equivalent'] else 'no'}**.",
        f"- Versiones de evaluador, commit y entorno idénticas entre corridas: **{'sí' if combined['provenance_equivalent'] else 'no'}**; diferencias: {', '.join(combined['provenance_discrepancies']) or 'ninguna'}.",
        "",
        "Las diferencias intencionales entre manifiestos incluyen `run_id`, `manifest_id`, hora de creación, conjunto de estrategias, grupos y preflight específico. Los campos científicos y el simulador coinciden; diferencias de evaluador, commit o host se registran por separado como procedencia.",
        "",
        "Discrepancia de dependencia: `policy_value` y `neural_guided_mcts` declaraban PyTorch 2.6.0, pero la corrida registró PyTorch 2.15.0+cpu. Sus episodios terminaron y sus parámetros permanecieron sin cambios, pero esta diferencia limita la reproducibilidad exacta respecto de la rama original. No se oculta ni se corrige en esta consolidación.",
        "",
        "## Resultados globales",
        "",
        "| Política | Grupo | Cadencia (días) | n | Media | Mediana | DE | Censura | Alimento no cubierto | Hidratación no cubierta | Bebidas | Pared (s/episodio) | Pendientes |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    contract_lookup = {row["strategy"]: row for row in policy_rows}
    for strategy in strategies:
        row = global_lookup[strategy]
        contract = contract_lookup[strategy]
        lines.append(
            f"| `{strategy}` | {contract['group']} | {contract['native_decision_days']} | {row['episodes']} | "
            f"{_fmt(row['restricted_survival_mean'])} | {_fmt(row['restricted_survival_median'])} | {_fmt(row['restricted_survival_sample_sd'])} | "
            f"{_fmt(row['censored_fraction'], 3)} | {_fmt(row['food_unmet_dwarf_days_mean'])} | {_fmt(row['hydration_unmet_dwarf_days_mean'])} | "
            f"{_fmt(row['drinks_produced_mean'])} | {_fmt(row['wall_seconds_mean'], 4)} | {_fmt(row['pending_orders_mean'])} |"
        )
    lines.extend([
        "",
        "El orden de la tabla es por familia y nombre de política, no por desempeño. La media está restringida al horizonte de 168 días. Las métricas de alimentación e hidratación son días-enano no cubiertos por episodio; su tasa normalizada por días-enano vivos está en los CSV porque los conteos brutos dependen del tiempo sobrevivido.",
        "",
        "## Resultados por escenario",
        "",
        "| Escenario | Política | Media | Mediana | DE | Censura |",
        "|---|---|---:|---:|---:|---:|",
    ])
    scenario_order = list(audits[0].manifest["experiment"]["scenarios"])
    scenario_lookup = {(row["scenario"], row["strategy"]): row for row in scenario_rows}
    for scenario in scenario_order:
        for strategy in strategies:
            row = scenario_lookup[(scenario, strategy)]
            lines.append(
                f"| `{scenario}` | `{strategy}` | {_fmt(row['restricted_survival_mean'])} | "
                f"{_fmt(row['restricted_survival_median'])} | {_fmt(row['restricted_survival_sample_sd'])} | {_fmt(row['censored_fraction'], 3)} |"
            )
    lines.extend([
        "",
        "## Comparaciones pareadas",
        "",
        "Cada par comparte escenario, semilla de entorno y semilla de política. Una victoria significa más días de supervivencia restringida que el baseline; un empate significa igualdad exacta. No se calcularon intervalos de confianza: los 20 valores de semilla pueden solaparse con datos de entrenamiento anteriores y no constituyen una muestra final independiente.",
        "",
        "| Baseline | Política | Pares | Victorias | Empates | Derrotas | Diferencia media (días) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for baseline in BASELINES:
        for strategy in strategies:
            if strategy == baseline:
                continue
            row = next(item for item in paired_rows if item["baseline"] == baseline and item["strategy"] == strategy and item["scope"] == "global")
            lines.append(
                f"| `{baseline}` | `{strategy}` | {row['pairs']} | {row['wins']} | {row['ties']} | {row['losses']} | {_fmt(row['mean_difference_days'])} |"
            )
    if ga_paired_rows:
        lines.extend([
            "",
            "### AgenteGA frente a cada estrategia",
            "",
            "La diferencia es `AgenteGA − comparador`; victoria y derrota se interpretan desde AgenteGA.",
            "",
            "| Comparador | Pares | Victorias GA | Empates | Derrotas GA | Diferencia media (días) |",
            "|---|---:|---:|---:|---:|---:|",
        ])
        for comparator in strategies:
            if comparator == "agente_ga":
                continue
            row = next(
                item for item in ga_paired_rows
                if item["baseline"] == comparator
                and item["strategy"] == "agente_ga"
                and item["scope"] == "global"
            )
            lines.append(
                f"| `{comparator}` | {row['pairs']} | {row['wins']} | {row['ties']} | "
                f"{row['losses']} | {_fmt(row['mean_difference_days'])} |"
            )
    lines.extend([
        "",
        "## Capacidades y alcance",
        "",
        "- **Portables:** WAIT, portable threshold, AdaptiveScore v1, red neuronal v3 controlada y PolicyValue. Consumen contratos portables, pero PolicyValue decide cada 7 días mientras las demás lo hacen cada día.",
        "- **Oráculos:** PureMCTS y NeuralGuidedMCTS clonan el estado interno y el RNG durante la búsqueda. No son transferibles como políticas observacionales al juego real.",
        "- **Capacidades extendidas:** AgenteC observa estado interno más rico, dispone de 13 macroacciones y decide cada 2 días. AgenteGA usa la observación completa, nueve tipos de orden, ráfagas de hasta seis acciones y cadencia de 1 día.",
        "",
        "Por estas diferencias, los resultados describen sistemas congelados completos. No aíslan el algoritmo ni justifican una clasificación definitiva. Comparar algoritmos bajo capacidades idénticas exigiría armonizar observaciones, acciones y cadencia y, probablemente, reentrenar; eso está fuera de esta evaluación.",
        "",
        "## Procedencia",
        "",
        f"- Mecánicas del simulador: `{audits[0].manifest['simulator']['mechanics_commit']}`.",
        f"- Interfaz portable: `{audits[0].manifest['simulator']['portable_interface_commit']}`.",
        f"- Evaluador: `{audits[0].manifest['evaluator_source_sha256']}`.",
        f"- HEAD del repositorio durante las corridas: `{audits[0].manifest['repository']['head']}`.",
    ])
    for row in model_verification:
        lines.append(f"- `{row['relative_path']}`: SHA-256 `{row['required_sha256']}`; usado por {row['strategies']}.")
    lines.extend([
        "",
        "Los manifiestos exactos, commits y blobs fuente están en `manifests/`, `tables/policy_contracts.csv` y `tables/source_provenance.csv`. Los modelos no se incluyen.",
        "",
        "## Solapamiento con semillas anteriores",
        "",
    ])
    for row in seed_audit:
        if row["assessment"] == "confirmed_overlap":
            lines.append(
                f"- **`{row['strategy']}`:** solapamiento confirmado de {row['documented_overlap_count']} semillas: "
                f"{row['documented_overlap_seeds']}. Fuente `{row['source_commit']}`, `{row['source_path']}`."
            )
    lines.extend([
        "- Heurística v1 y red neuronal v3 documentan semillas 1009, 1013, 1019, 1021, 2003, 2011, 2017 y 2027; no se solapan con las 20 semillas exploratorias.",
        "- PolicyValue y el checkpoint seleccionado de NeuralGuidedMCTS documentan demostraciones en 1000–1099; no se solapan con estas semillas. WAIT, threshold y PureMCTS no tienen entrenamiento.",
        "- Esta comprobación sólo cubre semillas documentadas en los commits de procedencia. No demuestra independencia frente a decisiones manuales, pilotos no registrados u otras exposiciones del equipo.",
        "",
        "## Piloto",
        "",
        f"El piloto de 84 días se conserva separado en `pilot/` y no entra en ninguna tabla ni gráfica de 168 días. Fuente: `{pilot_run.name if pilot_run else 'no incluida'}`.",
        "",
        "## Reproducción",
        "",
        "Desde la raíz del repositorio, en PowerShell:",
        "",
        "```powershell",
        "$results = Join-Path $HOME 'ProyectosIA/dwarf_fortress_evaluacion_resultados'",
        "$models = Join-Path $HOME 'ProyectosIA/dwarf_fortress_evaluacion_modelos'",
        *(["$backup = Join-Path $HOME 'ProyectosIA/respaldo_evaluacion_2026-12-06'"] if backup_rows else []),
        f"$output = Join-Path $PWD 'estudiantes/dwarf_fortress/evaluacion_comparativa/evidence/exploratory_168_{evidence_version}_reproduced'",
        "$env:PYTHONDONTWRITEBYTECODE = '1'",
        "python -B estudiantes/dwarf_fortress/evaluacion_comparativa/consolidate_results.py `",
        *[f"  --run (Join-Path $results '{audit.path.name}') `" for audit in audits],
        "  --pilot-run (Join-Path $results 'piloto_84_disponibles_v1') `",
        "  --model-root $models `",
        *(["  --backup-root $backup `"] if backup_rows else []),
        "  --repo-root $PWD `",
        "  --output $output",
        "```",
        "",
        "El comando sólo lee resultados/modelos/respaldo y crea una carpeta derivada nueva. No ejecuta simulaciones.",
        "",
        "## Limitaciones",
        "",
        "- Evaluación exploratoria con 20 semillas y cuatro escenarios del simulador; no benchmark final ni réplica independiente.",
        f"- Las 20 semillas se solapan con rangos de entrenamiento documentados de {', '.join(overlap_names)}. Sus resultados no son evaluaciones independientes fuera de muestra.",
        "- Para las demás políticas no se encontró solapamiento con las semillas documentadas, pero no puede descartarse exposición manual o en pilotos no registrados.",
        "- La censura al día 168 limita la interpretación del orden por supervivencia; las diferencias pareadas usan el valor restringido, no tiempos de muerte posteriores al horizonte.",
        "- La misma semilla alinea el bloque, pero políticas distintas pueden consumir el RNG en órdenes diferentes. Las comparaciones pareadas no garantizan trayectorias exógenas idénticas.",
        "- Las métricas nutricionales acumuladas dependen de la exposición. Se reportan conteos y tasas por día-enano vivo.",
        "- Los costos de pared dependen del hardware, del sistema operativo y de la carga del host. Sirven para caracterizar estas corridas, no como benchmark universal.",
        "- PyTorch 2.15.0+cpu no coincide con la versión 2.6.0 declarada por PolicyValue y PUCT.",
    ])
    if backup_rows:
        exact = all(bool(row["exact_match"]) for row in backup_rows)
        content_match = all(bool(row["content_match_ignoring_aggregate_timestamp"]) for row in backup_rows)
        lines.append(f"- Coincidencia byte a byte de las corridas con el respaldo externo: {'sí' if exact else 'no'}.")
        if not exact and content_match:
            lines.append("- La única diferencia con el respaldo está en `generated_utc` de `aggregate.json` para las dos corridas extensas. Episodios, jobs, manifiestos, CSV y el resto del contenido agregado coinciden.")
        elif not content_match:
            lines.append("- El respaldo contiene diferencias de contenido adicionales; consultar `tables/backup_verification.csv`.")
    lines.append("")
    return "\n".join(lines)


def checksums_for_tree(root: Path, exclude: Iterable[str] = ()) -> dict[str, str]:
    excluded = set(exclude)
    return {
        str(path.relative_to(root)).replace("\\", "/"): sha256_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file() and str(path.relative_to(root)).replace("\\", "/") not in excluded
    }


def prepare_evidence(
    run_dirs: Sequence[Path], output: Path, repo_root: Path,
    model_root: Path, pilot_run: Path | None = None,
    backup_root: Path | None = None,
) -> dict[str, Any]:
    output = output.resolve()
    require(not output.exists(), f"la carpeta de salida ya existe: {output}")
    audits = [validate_run(path) for path in run_dirs]
    combined = validate_combined(audits)
    require(
        combined["configuration_equivalent"],
        "las corridas extensas tienen configuraciones científicas incompatibles: "
        + ", ".join(combined["configuration_discrepancies"]),
    )
    if pilot_run:
        pilot_audit = validate_run(pilot_run)
        require(pilot_audit.manifest["experiment"]["horizon_days"] != audits[0].manifest["experiment"]["horizon_days"], "el piloto no está separado por horizonte")
    else:
        pilot_audit = None

    staging = output.with_name(f".{output.name}.tmp")
    require(not staging.exists(), f"la carpeta temporal ya existe: {staging}")
    staging.mkdir(parents=True)
    try:
        copy_evidence_inputs(staging, audits, pilot_run.resolve() if pilot_run else None)
        episodes = combined["episodes"]
        strategies = tuple(combined["strategies"])
        strategy_index = {name: index for index, name in enumerate(strategies)}
        public_rows = [episode_public_row(row) for row in episodes]
        public_rows.sort(key=lambda row: (strategy_index[row["strategy"]], row["scenario"], row["environment_seed"], row["policy_seed"]))
        global_rows = grouped_summaries(episodes, ("strategy", "group", "oracle", "decision_days"))
        scenario_rows = grouped_summaries(episodes, ("scenario", "strategy", "group", "oracle", "decision_days"))
        seed_rows = grouped_summaries(episodes, ("environment_seed", "strategy", "group", "oracle", "decision_days"))
        paired_blocks, paired_summary = paired_tables(episodes, strategies)
        ga_paired_blocks: list[dict[str, Any]] = []
        ga_paired_summary: list[dict[str, Any]] = []
        if "agente_ga" in strategies:
            comparators = tuple(name for name in strategies if name != "agente_ga")
            ga_paired_blocks, ga_paired_summary = paired_tables(
                episodes, strategies, baselines=comparators, targets=("agente_ga",),
            )
        policy_rows = policy_contract_rows([audit.manifest for audit in audits], strategies)
        source_rows = source_provenance_rows([audit.manifest for audit in audits], repo_root.resolve())
        models = model_rows([audit.manifest for audit in audits], model_root.resolve(), backup_root.resolve() if backup_root else None)
        seed_audit = seed_overlap_rows(
            audits[0].manifest["experiment"]["environment_seeds"], strategies,
        )
        backup_rows = []
        if backup_root:
            backup_results = backup_root.resolve() / "dwarf_fortress_evaluacion_resultados"
            for audit in audits:
                backup_rows.append(compare_tree(audit.path, backup_results / audit.path.name))
            if pilot_run:
                backup_rows.append(compare_tree(pilot_run.resolve(), backup_results / pilot_run.name))

        write_csv(staging / "data" / f"episodes_{len(episodes)}.csv", public_rows)
        write_csv(staging / "tables" / "global_results.csv", global_rows, ("strategy", "group", "oracle", "decision_days", *SUMMARY_FIELDS))
        write_csv(staging / "tables" / "results_by_scenario.csv", scenario_rows, ("scenario", "strategy", "group", "oracle", "decision_days", *SUMMARY_FIELDS))
        write_csv(staging / "tables" / "results_by_seed.csv", seed_rows, ("environment_seed", "strategy", "group", "oracle", "decision_days", *SUMMARY_FIELDS))
        write_csv(staging / "tables" / "paired_blocks.csv", paired_blocks)
        write_csv(staging / "tables" / "paired_comparisons.csv", paired_summary)
        if ga_paired_summary:
            write_csv(staging / "tables" / "agente_ga_paired_blocks.csv", ga_paired_blocks)
            write_csv(staging / "tables" / "agente_ga_paired_comparisons.csv", ga_paired_summary)
        write_csv(staging / "tables" / "configuration_equivalence.csv", combined["config_rows"])
        write_csv(staging / "tables" / "policy_contracts.csv", policy_rows)
        write_csv(staging / "tables" / "source_provenance.csv", source_rows)
        write_csv(staging / "tables" / "model_verification.csv", models)
        write_csv(staging / "tables" / "seed_overlap_audit.csv", seed_audit)
        write_csv(staging / "tables" / "backup_verification.csv", backup_rows)
        create_plots(
            staging, episodes, global_rows, scenario_rows,
            audits[0].manifest["experiment"]["scenarios"], strategies,
        )

        report = report_markdown(
            combined, global_rows, scenario_rows, paired_summary, ga_paired_summary, policy_rows,
            models, backup_rows, seed_audit, audits, pilot_run,
        )
        (staging / "REPORT.md").write_text(report, encoding="utf-8")
        provenance = {
            "schema_version": 1,
            "source_runs": [
                {
                    "run_id": audit.manifest["run_id"],
                    "manifest_id": audit.manifest["manifest_id"],
                    "input_file_sha256": audit.input_hashes,
                }
                for audit in audits
            ],
            "pilot": {
                "run_id": pilot_audit.manifest["run_id"],
                "manifest_id": pilot_audit.manifest["manifest_id"],
            } if pilot_audit else None,
            "combined_valid_episodes": len(episodes),
            "complete_blocks": combined["blocks"],
            "strategies": list(combined["strategies"]),
            "configuration_equivalent": combined["configuration_equivalent"],
            "configuration_discrepancies": combined["configuration_discrepancies"],
            "provenance_equivalent": combined["provenance_equivalent"],
            "provenance_discrepancies": combined["provenance_discrepancies"],
            "uncertainty_intervals": "not_calculated",
            "paired_unit": ["scenario", "environment_seed", "policy_seed"],
        }
        write_json(staging / "PROVENANCE.json", provenance)
        checksums = checksums_for_tree(staging, exclude=("SHA256SUMS.json",))
        write_json(staging / "SHA256SUMS.json", checksums)
        os.replace(staging, output)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return {
        "output": str(output), "valid_episodes": len(combined["episodes"]),
        "blocks": combined["blocks"], "strategies": list(combined["strategies"]),
        "configuration_equivalent": combined["configuration_equivalent"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", type=Path, required=True, help="corrida extensa; repetir para cada manifiesto")
    parser.add_argument("--pilot-run", type=Path, help="piloto que se copia y mantiene separado")
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument("--backup-root", type=Path)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="carpeta nueva para evidencia derivada")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = prepare_evidence(
        args.run, args.output, args.repo_root, args.model_root,
        args.pilot_run, args.backup_root,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
