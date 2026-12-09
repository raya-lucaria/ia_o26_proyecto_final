"""Evaluation support for explicitly different heuristic action spaces.

Portable baselines are evaluated through ``PortableSimulator``.  V2A/V2B are
evaluated through the unchanged full ``SurvivalSimulator`` because their added
actions and observations are outside portable schema v1.  Official reports are
read only after each episode and are never passed back to a policy.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import csv
import json
from pathlib import Path
from statistics import mean, median
import time
from typing import Callable, Iterable, Mapping

from dwarf_sim import SurvivalSimulator, make_config
from dwarf_sim.constants import DAYS_PER_YEAR
from dwarf_sim.portable import PortableSimulator

from strategies.heuristic.evaluation import paired_comparison, write_json_atomic


PolicyFactory = Callable[[], object]


@dataclass(frozen=True)
class PolicyCase:
    name: str
    factory: PolicyFactory
    observation_mode: str
    action_space: tuple[str, ...]

    def __post_init__(self):
        if self.observation_mode not in {"portable_v1", "simulator_full_v0.2"}:
            raise ValueError("unknown observation mode")
        if not self.action_space:
            raise ValueError("action space cannot be empty")


@dataclass(frozen=True)
class PilotSpec:
    scenario: str
    horizon_days: int
    seeds: tuple[int, ...]
    decision_days: int = 1
    difficulty: str = "normal"
    enemies: str = "off"
    randomized_start: bool = False


def _count_actions(action) -> Counter:
    actions = action if isinstance(action, list) else [action]
    return Counter(str(row.get("type", "UNKNOWN")) for row in actions
                   if isinstance(row, dict))


def evaluate_case(case: PolicyCase, spec: PilotSpec, seed: int) -> dict:
    config = make_config(
        spec.scenario,
        years=spec.horizon_days / DAYS_PER_YEAR,
        seed=int(seed),
        decision_days=spec.decision_days,
        difficulty=spec.difficulty,
        enemies=spec.enemies,
        randomized_start=spec.randomized_start,
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=True,
    )
    if case.observation_mode == "portable_v1":
        environment = PortableSimulator(config)
        simulator = environment.sim
    else:
        environment = SurvivalSimulator(config)
        simulator = environment
    observation, _ = environment.reset(seed=int(seed))
    policy = case.factory()
    reset = getattr(policy, "reset", None)
    if callable(reset):
        reset(observation, config.as_dict())

    submitted = Counter()
    decisions = 0
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    while True:
        action = policy.act(observation)
        submitted.update(_count_actions(action))
        next_observation, reward, terminated, truncated, info = environment.step(action)
        callback = getattr(policy, "observe_transition", None)
        if callable(callback):
            callback(observation, action, reward, next_observation,
                     terminated, truncated, info)
        observation = next_observation
        decisions += 1
        if terminated or truncated:
            break
    cpu_seconds = time.process_time() - cpu_start
    wall_seconds = time.perf_counter() - wall_start

    report = simulator.report()
    metrics = report["metrics"]
    final = report["final_state"]
    queued = final["production"]["queued"]
    running = final["production"]["running"]
    pending_kinds = sorted(set(queued) | set(running))
    pending = {kind: queued.get(kind, 0) + running.get(kind, 0)
               for kind in pending_kinds}
    responses = [response for row in simulator.action_log
                 for response in row["responses"]]
    return {
        "policy": case.name,
        "scenario": spec.scenario,
        "seed": int(seed),
        "horizon_days": spec.horizon_days,
        "decision_days": spec.decision_days,
        "difficulty": spec.difficulty,
        "enemies": spec.enemies,
        "randomized_start": spec.randomized_start,
        "observation_mode": case.observation_mode,
        "action_space": list(case.action_space),
        "survival_days": metrics["survival_objective_days"],
        "censored": bool(metrics["all_original_alive_at_horizon"]),
        "outcome": report["outcome"]["reason"],
        "first_death_cause": report["outcome"]["first_death_cause"],
        "food_unmet_dwarf_days": metrics["food_unmet_dwarf_days"],
        "hydration_unmet_dwarf_days": metrics["hydration_unmet_dwarf_days"],
        "food_produced": metrics["food_produced"],
        "drinks_produced": metrics["drinks_produced"],
        "plants_harvested": metrics["plants_harvested"],
        "wood_gathered": metrics["wood_gathered"],
        "stone_mined": metrics["stone_mined"],
        "barrels_made": metrics["barrels_made"],
        "investments_completed": dict(metrics["investments_completed"]),
        "jobs_completed": dict(metrics["jobs_completed"]),
        "material_spent": dict(metrics["material_spent"]),
        "actions_submitted": dict(sorted(submitted.items())),
        "actions_accepted": sum(bool(row.get("accepted")) for row in responses),
        "actions_rejected": metrics["actions_rejected"],
        "pending_or_running_orders_end": pending,
        "decisions": decisions,
        "wall_seconds": wall_seconds,
        "cpu_seconds": cpu_seconds,
    }


def _mean(episodes: list[dict], key: str) -> float:
    return mean(row[key] for row in episodes)


def summarize(rows: Iterable[dict], group_keys: tuple[str, ...]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        key = tuple(row[name] for name in group_keys)
        groups.setdefault(key, []).append(row)
    result = []
    for key, episodes in sorted(groups.items()):
        result.append({
            **dict(zip(group_keys, key)),
            "episodes": len(episodes),
            "survival_days_mean": _mean(episodes, "survival_days"),
            "survival_days_median": median(row["survival_days"] for row in episodes),
            "censored_count": sum(row["censored"] for row in episodes),
            "food_unmet_mean": _mean(episodes, "food_unmet_dwarf_days"),
            "hydration_unmet_mean": _mean(episodes, "hydration_unmet_dwarf_days"),
            "food_produced_mean": _mean(episodes, "food_produced"),
            "drinks_produced_mean": _mean(episodes, "drinks_produced"),
            "plants_harvested_mean": _mean(episodes, "plants_harvested"),
            "wood_gathered_mean": _mean(episodes, "wood_gathered"),
            "barrels_made_mean": _mean(episodes, "barrels_made"),
            "investments_completed_mean": mean(
                sum(row["investments_completed"].values()) for row in episodes
            ),
            "pending_orders_end_total": sum(
                sum(row["pending_or_running_orders_end"].values())
                for row in episodes
            ),
            "actions_rejected_total": sum(row["actions_rejected"] for row in episodes),
            "wall_seconds_total": sum(row["wall_seconds"] for row in episodes),
            "cpu_seconds_total": sum(row["cpu_seconds"] for row in episodes),
        })
    return result


def _flatten(row: dict) -> dict:
    excluded = {
        "action_space", "investments_completed", "jobs_completed",
        "material_spent", "actions_submitted", "pending_or_running_orders_end",
    }
    flat = {key: value for key, value in row.items() if key not in excluded}
    flat["action_space"] = "|".join(row["action_space"])
    for group in excluded - {"action_space"}:
        flat[group] = json.dumps(row[group], sort_keys=True, separators=(",", ":"))
    return flat


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    flat = [_flatten(row) for row in rows]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)


def run_pilot(
    cases: Mapping[str, PolicyCase],
    specs: Iterable[PilotSpec],
    *,
    metadata: dict,
    output: Path,
) -> dict:
    began_wall = time.perf_counter()
    began_cpu = time.process_time()
    specs = tuple(specs)
    rows = []
    for spec in specs:
        for seed in spec.seeds:
            for name, case in cases.items():
                if name != case.name:
                    raise ValueError("case mapping key must match PolicyCase.name")
                rows.append(evaluate_case(case, spec, seed))
    result = {
        "schema_version": 1,
        "experiment": "heuristic_v2_initial_development_pilot",
        "metadata": metadata,
        "specs": [asdict(spec) for spec in specs],
        "episodes": rows,
        "global_summary": summarize(rows, ("policy",)),
        "scenario_summary": summarize(rows, ("policy", "scenario")),
        "suite_wall_seconds": time.perf_counter() - began_wall,
        "suite_cpu_seconds": time.process_time() - began_cpu,
    }
    result["paired_comparisons"] = {
        "v2a_vs_v1": paired_comparison(rows, "v1", "v2a"),
        "v2b_vs_v1": paired_comparison(rows, "v1", "v2b"),
        "v2b_vs_v2a": paired_comparison(rows, "v2a", "v2b"),
        "v1_vs_wait": paired_comparison(rows, "wait", "v1"),
        "v1_vs_portable_threshold": paired_comparison(
            rows, "portable_threshold", "v1"
        ),
    }
    output.mkdir(parents=True, exist_ok=True)
    write_json_atomic(output / "results.json", result)
    write_csv(output / "episodes.csv", rows)
    return result
