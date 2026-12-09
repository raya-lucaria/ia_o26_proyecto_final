"""Reusable evaluator for policies restricted to the portable contract.

Policies receive only the JSON-compatible observation returned by
``PortableSimulator``.  The evaluator may inspect the official simulator report
after an episode; that report is never passed to the policy.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import csv
import json
import math
from pathlib import Path
from statistics import mean, median
import time
from typing import Callable, Iterable, Mapping

from dwarf_sim import make_config
from dwarf_sim.constants import DAYS_PER_YEAR
from dwarf_sim.portable import PortableSimulator


PolicyFactory = Callable[[], object]


class EvaluationStopped(RuntimeError):
    """Raised when a cooperative time/interrupt limit stops an episode."""


@dataclass(frozen=True)
class EvaluationSpec:
    scenario: str
    horizon_days: int
    seeds: tuple[int, ...]
    decision_days: int = 1
    randomized_start: bool = False

    def __post_init__(self):
        if self.horizon_days < 1:
            raise ValueError("horizon_days must be positive")
        if not self.seeds:
            raise ValueError("at least one seed is required")
        if self.decision_days < 1:
            raise ValueError("decision_days must be positive")


def _count_actions(action) -> Counter:
    actions = action if isinstance(action, list) else [action]
    return Counter(str(item.get("type", "UNKNOWN")) for item in actions
                   if isinstance(item, dict))


def evaluate_episode(
    policy_name: str,
    policy_factory: PolicyFactory,
    spec: EvaluationSpec,
    seed: int,
    *,
    should_stop: Callable[[], bool] | None = None,
) -> dict:
    """Run one real simulator episode through the portable boundary."""
    config = make_config(
        spec.scenario,
        years=spec.horizon_days / DAYS_PER_YEAR,
        seed=int(seed),
        decision_days=spec.decision_days,
        randomized_start=spec.randomized_start,
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=True,
    )
    env = PortableSimulator(config)
    observation, _ = env.reset(seed=int(seed))
    policy = policy_factory()
    reset = getattr(policy, "reset", None)
    if callable(reset):
        reset(observation, config.as_dict())

    submitted = Counter()
    decisions = 0
    began = time.perf_counter()
    while True:
        if should_stop is not None and should_stop():
            raise EvaluationStopped("evaluation budget reached during episode")
        action = policy.act(observation)
        submitted.update(_count_actions(action))
        next_observation, reward, terminated, truncated, info = env.step(action)
        callback = getattr(policy, "observe_transition", None)
        if callable(callback):
            callback(observation, action, reward, next_observation,
                     terminated, truncated, info)
        observation = next_observation
        decisions += 1
        if terminated or truncated:
            break

    wall_seconds = time.perf_counter() - began
    report = env.sim.report()  # Evaluator-only access, never exposed to policy.
    metrics = report["metrics"]
    full_state = report["final_state"]
    queued = full_state["production"]["queued"]
    running = full_state["production"]["running"]
    completed = metrics["jobs_completed"]
    responses = [response for row in env.sim.action_log
                 for response in row["responses"]]
    blocked_end = {
        "BREW": queued.get("BREW", 0) + running.get("BREW", 0),
        "MAKE_BARREL": queued.get("MAKE_BARREL", 0) + running.get("MAKE_BARREL", 0),
    }
    return {
        "policy": policy_name,
        "scenario": spec.scenario,
        "seed": int(seed),
        "horizon_days": spec.horizon_days,
        "decision_days": spec.decision_days,
        "survival_days": metrics["survival_objective_days"],
        "censored": bool(metrics["all_original_alive_at_horizon"]),
        "outcome": report["outcome"]["reason"],
        "first_death_cause": report["outcome"]["first_death_cause"],
        "hydration_unmet_dwarf_days": metrics["hydration_unmet_dwarf_days"],
        "drinks_produced": metrics["drinks_produced"],
        "jobs_completed": {
            "BREW": completed.get("BREW", 0),
            "MAKE_BARREL": completed.get("MAKE_BARREL", 0),
        },
        "actions_submitted": dict(sorted(submitted.items())),
        "actions_accepted": sum(bool(row.get("accepted")) for row in responses),
        "actions_rejected": metrics["actions_rejected"],
        "blocked_or_running_orders_end": blocked_end,
        "decisions": decisions,
        "wall_seconds": wall_seconds,
    }


def summarize(rows: Iterable[dict]) -> dict:
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["policy"], []).append(row)
    result = {}
    for name, episodes in sorted(grouped.items()):
        result[name] = {
            "episodes": len(episodes),
            "survival_days_mean": mean(x["survival_days"] for x in episodes),
            "survival_days_median": median(x["survival_days"] for x in episodes),
            "censored_count": sum(x["censored"] for x in episodes),
            "censored_fraction": mean(x["censored"] for x in episodes),
            "hydration_unmet_mean": mean(x["hydration_unmet_dwarf_days"] for x in episodes),
            "drinks_produced_mean": mean(x["drinks_produced"] for x in episodes),
            "brew_jobs_completed_mean": mean(x["jobs_completed"]["BREW"] for x in episodes),
            "barrel_jobs_completed_mean": mean(x["jobs_completed"]["MAKE_BARREL"] for x in episodes),
            "actions_rejected_total": sum(x["actions_rejected"] for x in episodes),
            "blocked_orders_end_total": sum(
                sum(x["blocked_or_running_orders_end"].values()) for x in episodes
            ),
            "wall_seconds_total": sum(x["wall_seconds"] for x in episodes),
            "wall_seconds_per_episode_mean": mean(x["wall_seconds"] for x in episodes),
        }
    return result

def paired_comparison(rows: Iterable[dict], control: str, treatment: str) -> dict:
    index = {(row["policy"], row["scenario"], row["seed"]): row for row in rows}
    differences = []
    pairs = []
    control_keys = sorted((scenario, seed) for policy, scenario, seed in index
                          if policy == control)
    for scenario, seed in control_keys:
        left = index[(control, scenario, seed)]
        right = index.get((treatment, scenario, seed))
        if right is None:
            continue
        difference = right["survival_days"] - left["survival_days"]
        differences.append(difference)
        pairs.append({"scenario": scenario, "seed": seed,
                      "control_days": left["survival_days"],
                      "treatment_days": right["survival_days"],
                      "difference_days": difference})
    positives = sum(value > 0 for value in differences)
    negatives = sum(value < 0 for value in differences)
    non_ties = positives + negatives
    # Exact two-sided sign test. It is descriptive for this development pilot.
    tail = min(positives, negatives)
    sign_p = 1.0
    if non_ties:
        sign_p = min(1.0, 2 * sum(math.comb(non_ties, k) for k in range(tail + 1))
                     / (2 ** non_ties))
    return {
        "control": control,
        "treatment": treatment,
        "pairs": pairs,
        "paired_count": len(pairs),
        "improved_pairs": positives,
        "worse_pairs": negatives,
        "tied_pairs": len(differences) - non_ties,
        "median_difference_days": median(differences) if differences else None,
        "mean_difference_days": mean(differences) if differences else None,
        "descriptive_exact_sign_p": sign_p,
    }


def write_json_atomic(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    flat = []
    for row in rows:
        flat.append({
            **{k: v for k, v in row.items()
               if k not in {"jobs_completed", "actions_submitted",
                            "blocked_or_running_orders_end"}},
            "brew_jobs_completed": row["jobs_completed"]["BREW"],
            "barrel_jobs_completed": row["jobs_completed"]["MAKE_BARREL"],
            "brew_actions_submitted": row["actions_submitted"].get("BREW", 0),
            "barrel_actions_submitted": row["actions_submitted"].get("MAKE_BARREL", 0),
            "wait_actions_submitted": row["actions_submitted"].get("WAIT", 0),
            "brew_orders_blocked_end": row["blocked_or_running_orders_end"]["BREW"],
            "barrel_orders_blocked_end": row["blocked_or_running_orders_end"]["MAKE_BARREL"],
        })
    if not flat:
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)


def run_suite(
    policies: Mapping[str, PolicyFactory],
    specs: Iterable[EvaluationSpec],
    *,
    output: Path | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> dict:
    began = time.perf_counter()
    specs = tuple(specs)
    rows = []
    for spec in specs:
        for seed in spec.seeds:
            for name, factory in policies.items():
                rows.append(evaluate_episode(name, factory, spec, seed,
                                             should_stop=should_stop))
    result = {
        "schema_version": 1,
        "portable_observations_only": True,
        "specs": [asdict(spec) for spec in specs],
        "episodes": rows,
        "summary": summarize(rows),
        "suite_wall_seconds": time.perf_counter() - began,
    }
    if output is not None:
        write_json_atomic(output / "results.json", result)
        write_csv(output / "episodes.csv", rows)
    return result
