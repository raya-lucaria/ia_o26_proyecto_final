"""Bounded, resumable CPU random search for the portable heuristic."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import random
from statistics import mean, median
import subprocess
import time

from strategies.heuristic.evaluation import (
    EvaluationSpec, EvaluationStopped, evaluate_episode, write_json_atomic,
)
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters
from strategies.heuristic.splits import (
    DEVELOPMENT_SCENARIOS, DEVELOPMENT_SEEDS,
    VALIDATION_SCENARIOS, VALIDATION_SEEDS,
)


SCHEMA_VERSION = 1
DEFAULT_HORIZON_DAYS = 168
SEARCH_SPACE = {
    "urgency_weight": [1.5, 7.0],
    "future_benefit_weight": [0.5, 4.0],
    "resource_cost_weight": [0.1, 2.0],
    "overproduction_weight": [1.0, 6.0],
    "wait_bias": [0.0, 0.5],
    "target_reserve_days": [28.0, 112.0],
    "critical_reserve_days": [5.0, 28.0],
    "overproduction_factor": [1.05, 1.8],
    "plant_safety_reserve": [0, 3],
    "target_empty_barrels": [0, 3],
    "max_pending_brew": [1, 2],
    "max_pending_barrel": [1, 2],
    "order_memory_days": [2, 7],
}


@dataclass(frozen=True)
class OptimizationSettings:
    output: Path
    max_configurations: int
    max_hours: float
    search_seed: int = 20261205
    horizon_days: int = DEFAULT_HORIZON_DAYS
    validation_top_k: int = 5
    validation_reserve_minutes: float = 15.0
    development_scenarios: tuple[str, ...] = DEVELOPMENT_SCENARIOS
    development_seeds: tuple[int, ...] = DEVELOPMENT_SEEDS
    validation_scenarios: tuple[str, ...] = VALIDATION_SCENARIOS
    validation_seeds: tuple[int, ...] = VALIDATION_SEEDS
    resume: bool = False

    def __post_init__(self):
        if self.max_configurations < 1:
            raise ValueError("max_configurations must be positive")
        if self.max_hours <= 0:
            raise ValueError("max_hours must be positive")
        if self.horizon_days < 1:
            raise ValueError("horizon_days must be positive")
        if self.validation_top_k < 1:
            raise ValueError("validation_top_k must be positive")
        if self.validation_reserve_minutes < 0:
            raise ValueError("validation_reserve_minutes must be nonnegative")
        if not all((self.development_scenarios, self.development_seeds,
                    self.validation_scenarios, self.validation_seeds)):
            raise ValueError("development and validation splits cannot be empty")


def sample_parameters(index: int, search_seed: int) -> HeuristicParameters:
    """Generate candidate ``index`` independently and reproducibly."""
    if index == 0:
        return HeuristicParameters()
    rng = random.Random(search_seed * 1_000_003 + index)
    target = rng.uniform(*SEARCH_SPACE["target_reserve_days"])
    critical = rng.uniform(SEARCH_SPACE["critical_reserve_days"][0],
                           min(SEARCH_SPACE["critical_reserve_days"][1], target))
    values = {
        "urgency_weight": rng.uniform(*SEARCH_SPACE["urgency_weight"]),
        "future_benefit_weight": rng.uniform(*SEARCH_SPACE["future_benefit_weight"]),
        "resource_cost_weight": rng.uniform(*SEARCH_SPACE["resource_cost_weight"]),
        "overproduction_weight": rng.uniform(*SEARCH_SPACE["overproduction_weight"]),
        "wait_bias": rng.uniform(*SEARCH_SPACE["wait_bias"]),
        "target_reserve_days": target,
        "critical_reserve_days": critical,
        "overproduction_factor": rng.uniform(*SEARCH_SPACE["overproduction_factor"]),
        "plant_safety_reserve": rng.randint(*SEARCH_SPACE["plant_safety_reserve"]),
        "target_empty_barrels": rng.randint(*SEARCH_SPACE["target_empty_barrels"]),
        "max_pending_brew": rng.randint(*SEARCH_SPACE["max_pending_brew"]),
        "max_pending_barrel": rng.randint(*SEARCH_SPACE["max_pending_barrel"]),
        "order_memory_days": rng.randint(*SEARCH_SPACE["order_memory_days"]),
    }
    return HeuristicParameters.from_dict(values)


def _git_commit() -> str:
    project = Path(__file__).resolve().parents[2]
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=project,
                            capture_output=True, text=True, check=True)
    return result.stdout.strip()


def _strategy_source_sha256() -> str:
    directory = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    paths = sorted(directory.glob("*.py")) + [directory / "initial_parameters.json"]
    for path in paths:
        if path.is_file():
            digest.update(path.name.encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


class ResultStore:
    def __init__(self, output: Path):
        self.output = output
        self.output.mkdir(parents=True, exist_ok=True)
        self.results_path = output / "episodes.jsonl"
        self.rows = self._load_rows()
        self.by_candidate: dict[tuple[str, int], list[dict]] = {}
        for row in self.rows:
            self.by_candidate.setdefault((row["phase"], row["candidate_index"]), []).append(row)
        self.completed = {
            (row["phase"], row["candidate_index"], row["scenario"], row["seed"])
            for row in self.rows
        }

    def _load_rows(self):
        if not self.results_path.exists():
            return []
        lines = self.results_path.read_text(encoding="utf-8").splitlines()
        rows = []
        discarded_incomplete_tail = False
        for index, line in enumerate(lines):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                if index != len(lines) - 1:
                    raise
                # A power loss can leave only the final append incomplete.
                discarded_incomplete_tail = True
        if discarded_incomplete_tail:
            temporary = self.results_path.with_name(self.results_path.name + ".tmp")
            text = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                           for row in rows)
            temporary.write_text(text, encoding="utf-8")
            temporary.replace(self.results_path)
        return rows

    def append(self, row: dict):
        key = (row["phase"], row["candidate_index"], row["scenario"], row["seed"])
        if key in self.completed:
            return
        with self.results_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self.rows.append(row)
        self.by_candidate.setdefault((row["phase"], row["candidate_index"]), []).append(row)
        self.completed.add(key)

    def candidate_rows(self, phase: str, index: int):
        return self.by_candidate.get((phase, index), [])


def aggregate(rows: list[dict]) -> dict:
    if not rows:
        raise ValueError("cannot aggregate no episodes")
    summary = {
        "episodes": len(rows),
        "survival_days_mean": mean(row["survival_days"] for row in rows),
        "survival_days_median": median(row["survival_days"] for row in rows),
        "censored_fraction": mean(row["censored"] for row in rows),
        "hydration_unmet_mean": mean(row["hydration_unmet_dwarf_days"] for row in rows),
        "actions_rejected_mean": mean(row["actions_rejected"] for row in rows),
        "blocked_orders_end_mean": mean(
            sum(row["blocked_or_running_orders_end"].values()) for row in rows
        ),
        "drinks_produced_mean": mean(row["drinks_produced"] for row in rows),
        "episode_wall_seconds_mean": mean(row["wall_seconds"] for row in rows),
        "episode_wall_seconds_total": sum(row["wall_seconds"] for row in rows),
    }
    # Lexicographic: official survival first, then censoring and operational costs.
    summary["ranking_key"] = [
        summary["survival_days_mean"],
        summary["censored_fraction"],
        -summary["hydration_unmet_mean"],
        -summary["actions_rejected_mean"],
        -summary["blocked_orders_end_mean"],
    ]
    return summary


def _manifest(settings: OptimizationSettings) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "algorithm": "reproducible_random_search",
        "simulator_commit": _git_commit(),
        "strategy_source_sha256": _strategy_source_sha256(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "search_seed": settings.search_seed,
        "horizon_days": settings.horizon_days,
        "development_scenarios": list(settings.development_scenarios),
        "development_seeds": list(settings.development_seeds),
        "validation_scenarios": list(settings.validation_scenarios),
        "validation_seeds": list(settings.validation_seeds),
        "initial_limits": {
            "max_configurations": settings.max_configurations,
            "max_hours": settings.max_hours,
            "validation_top_k": settings.validation_top_k,
            "validation_reserve_minutes": settings.validation_reserve_minutes,
        },
        "final_test_used": False,
        "search_space": SEARCH_SPACE,
        "ranking_rule": [
            "maximize mean official survival days",
            "maximize capped fraction",
            "minimize hydration deficit",
            "minimize rejected actions",
            "minimize unfinished portable orders",
        ],
    }


def _validate_resume(existing: dict, expected: dict):
    immutable = (
        "schema_version", "algorithm", "simulator_commit", "strategy_source_sha256",
        "search_seed",
        "horizon_days", "development_scenarios", "development_seeds",
        "validation_scenarios", "validation_seeds", "search_space",
    )
    mismatches = [name for name in immutable if existing.get(name) != expected.get(name)]
    if mismatches:
        raise ValueError(f"resume manifest mismatch: {mismatches}")


def _expected_count(scenarios, seeds):
    return len(scenarios) * len(seeds)


def _evaluate_missing(store: ResultStore, phase: str, index: int,
                      parameters: HeuristicParameters, scenarios, seeds,
                      horizon_days: int, deadline: float):
    for scenario in scenarios:
        spec = EvaluationSpec(scenario, horizon_days, tuple(seeds))
        for seed in seeds:
            key = (phase, index, scenario, seed)
            if key in store.completed:
                continue
            if time.monotonic() >= deadline:
                raise EvaluationStopped("wall-time budget reached")
            row = evaluate_episode(
                "adaptive_score",
                lambda: AdaptiveScorePolicy(parameters),
                spec,
                seed,
                should_stop=lambda: time.monotonic() >= deadline,
            )
            row.update({"phase": phase, "candidate_index": index})
            store.append(row)


def _insert_ranked(ranking: list[dict], entry: dict, limit: int):
    ranking[:] = [row for row in ranking
                  if row["candidate_index"] != entry["candidate_index"]]
    ranking.append(entry)
    ranking.sort(key=lambda item: item["summary"]["ranking_key"], reverse=True)
    del ranking[limit:]


def _reconstruct_rankings(store: ResultStore, settings: OptimizationSettings):
    ranking_limit = max(50, settings.validation_top_k)
    development: list[dict] = []
    validation: list[dict] = []
    complete_development: set[int] = set()
    complete_validation: set[int] = set()
    expected_dev = _expected_count(settings.development_scenarios,
                                   settings.development_seeds)
    for index in range(settings.max_configurations):
        rows = store.candidate_rows("development", index)
        if len(rows) == expected_dev:
            complete_development.add(index)
            _insert_ranked(development, {
                "candidate_index": index,
                "parameters": sample_parameters(index, settings.search_seed).as_dict(),
                "summary": aggregate(rows),
            }, ranking_limit)
    expected_validation = _expected_count(settings.validation_scenarios,
                                          settings.validation_seeds)
    for index in range(settings.max_configurations):
        rows = store.candidate_rows("validation", index)
        if len(rows) == expected_validation:
            complete_validation.add(index)
            _insert_ranked(validation, {
                "candidate_index": index,
                "parameters": sample_parameters(index, settings.search_seed).as_dict(),
                "summary": aggregate(rows),
            }, ranking_limit)
    return development, validation, complete_development, complete_validation


def _write_state(store: ResultStore, settings: OptimizationSettings,
                 manifest: dict, status: str, began: float,
                 development: list[dict], validation: list[dict],
                 complete_development: set[int], complete_validation: set[int]):
    state = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "invocation_elapsed_seconds": time.monotonic() - began,
        "episode_rows": len(store.rows),
        "completed_development_configurations": len(complete_development),
        "completed_validation_configurations": len(complete_validation),
        "requested_max_configurations": settings.max_configurations,
        "invocation_max_hours": settings.max_hours,
        "invocation_validation_reserve_minutes": settings.validation_reserve_minutes,
        "best_development": development[0] if development else None,
        "best_validated": validation[0] if validation else None,
        "development_top": development,
        "validation_top": validation,
    }
    write_json_atomic(store.output / "checkpoint.json", state)
    if state["best_development"]:
        write_json_atomic(store.output / "best_development.json", {
            **state["best_development"], "provenance": manifest,
        })
    if state["best_validated"]:
        write_json_atomic(store.output / "best_validated.json", {
            **state["best_validated"], "provenance": manifest,
        })
    return state


def run_optimization(settings: OptimizationSettings) -> dict:
    began = time.monotonic()
    total_budget_seconds = settings.max_hours * 3600
    deadline = began + total_budget_seconds
    reserve_seconds = min(settings.validation_reserve_minutes * 60,
                          total_budget_seconds * 0.25)
    development_deadline = deadline - reserve_seconds
    settings.output.mkdir(parents=True, exist_ok=True)
    manifest_path = settings.output / "manifest.json"
    expected_manifest = _manifest(settings)
    if manifest_path.exists():
        if not settings.resume:
            raise FileExistsError("output already contains a run; pass --resume")
        existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        _validate_resume(existing_manifest, expected_manifest)
        manifest = existing_manifest
    else:
        if settings.resume:
            raise FileNotFoundError("cannot resume: manifest.json does not exist")
        manifest = expected_manifest
        write_json_atomic(manifest_path, manifest)

    store = ResultStore(settings.output)
    (development, validation,
     complete_development, complete_validation) = _reconstruct_rankings(store, settings)
    ranking_limit = max(50, settings.validation_top_k)
    status = "running"
    try:
        development_limited = False
        try:
            for index in range(settings.max_configurations):
                parameters = sample_parameters(index, settings.search_seed)
                _evaluate_missing(store, "development", index, parameters,
                                  settings.development_scenarios,
                                  settings.development_seeds,
                                  settings.horizon_days, development_deadline)
                if index not in complete_development:
                    complete_development.add(index)
                    _insert_ranked(development, {
                        "candidate_index": index,
                        "parameters": parameters.as_dict(),
                        "summary": aggregate(store.candidate_rows("development", index)),
                    }, ranking_limit)
                _write_state(store, settings, manifest, status, began,
                             development, validation,
                             complete_development, complete_validation)
        except EvaluationStopped:
            development_limited = True

        validation_targets = development[:min(settings.validation_top_k, len(development))]
        try:
            for candidate in validation_targets:
                index = candidate["candidate_index"]
                parameters = HeuristicParameters.from_dict(candidate["parameters"])
                _evaluate_missing(store, "validation", index, parameters,
                                  settings.validation_scenarios,
                                  settings.validation_seeds,
                                  settings.horizon_days, deadline)
                if index not in complete_validation:
                    complete_validation.add(index)
                    _insert_ranked(validation, {
                        "candidate_index": index,
                        "parameters": parameters.as_dict(),
                        "summary": aggregate(store.candidate_rows("validation", index)),
                    }, ranking_limit)
                _write_state(store, settings, manifest, status, began,
                             development, validation,
                             complete_development, complete_validation)
        except EvaluationStopped:
            status = "time_limit"
        else:
            targets_complete = all(row["candidate_index"] in complete_validation
                                   for row in validation_targets)
            if len(complete_development) >= settings.max_configurations and targets_complete:
                status = "complete"
            elif not development:
                status = "time_limit"
            elif development_limited and targets_complete:
                status = "development_limit_validation_complete"
            else:
                status = "time_limit"
    except KeyboardInterrupt:
        status = "interrupted"
    return _write_state(store, settings, manifest, status, began,
                        development, validation,
                        complete_development, complete_validation)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("strategies/heuristic/results/nightly"))
    parser.add_argument("--max-configurations", type=int, default=1000)
    parser.add_argument("--max-hours", type=float, default=5.0)
    parser.add_argument("--search-seed", type=int, default=20261205)
    parser.add_argument("--horizon-days", type=int, default=DEFAULT_HORIZON_DAYS)
    parser.add_argument("--validation-top-k", type=int, default=10)
    parser.add_argument("--validation-reserve-minutes", type=float, default=15.0)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    settings = OptimizationSettings(
        output=args.output,
        max_configurations=args.max_configurations,
        max_hours=args.max_hours,
        search_seed=args.search_seed,
        horizon_days=args.horizon_days,
        validation_top_k=args.validation_top_k,
        validation_reserve_minutes=args.validation_reserve_minutes,
        resume=args.resume,
    )
    state = run_optimization(settings)
    print(json.dumps({"output": str(args.output), **{
        key: state[key] for key in (
            "status", "episode_rows", "completed_development_configurations",
            "completed_validation_configurations", "invocation_elapsed_seconds",
        )
    }}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
