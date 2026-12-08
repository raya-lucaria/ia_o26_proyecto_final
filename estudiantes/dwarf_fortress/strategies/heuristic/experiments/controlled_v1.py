"""Run the controlled v1 heuristic experiments on development or validation.

This module never imports or evaluates the final-test split.  Component
ablations are experiment-only subclasses; the production policy is unchanged.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

from dwarf_sim.policies import WaitPolicy
from dwarf_sim.portable import PortableThresholdPolicy

from strategies.heuristic.evaluation import EvaluationSpec, run_suite
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters
from strategies.heuristic.splits import (
    DEVELOPMENT_SCENARIOS,
    DEVELOPMENT_SEEDS,
    VALIDATION_SCENARIOS,
    VALIDATION_SEEDS,
)


SCHEMA_VERSION = 1
HORIZON_DAYS = 168
COMPONENTS = (
    "urgency",
    "future_benefit",
    "resource_cost",
    "overproduction",
)
METRICS = (
    "survival_days",
    "censored",
    "hydration_unmet_dwarf_days",
    "actions_rejected",
    "drinks_produced",
    "blocked_orders_end",
    "wall_seconds",
)


class ComponentAblationPolicy(AdaptiveScorePolicy):
    """Remove one score term while preserving all feasibility and memory logic."""

    def __init__(self, parameters, omitted_component: str):
        if omitted_component not in COMPONENTS:
            raise ValueError(f"unknown score component: {omitted_component}")
        self.omitted_component = omitted_component
        super().__init__(parameters)

    def score_actions(self, observation) -> dict[str, dict]:
        scores = super().score_actions(observation)
        p = self.parameters
        for name, components in scores.items():
            if name == "WAIT":
                continue
            terms = {
                "urgency": p.urgency_weight * components["urgency"],
                "future_benefit": (
                    p.future_benefit_weight * components["future_benefit"]
                ),
                "resource_cost": -p.resource_cost_weight * components["resource_cost"],
                "overproduction": (
                    -p.overproduction_weight * components["overproduction"]
                ),
            }
            components["score"] = sum(
                value for component, value in terms.items()
                if component != self.omitted_component
            )
        return scores


class NoOrderMemoryPolicy(AdaptiveScorePolicy):
    """Use current observations only; never retain believed pending orders."""

    def act(self, observation):
        action = super().act(observation)
        self._pending_brew.clear()
        self._pending_barrel.clear()
        self._last_registered = None
        return action


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_commit() -> str:
    root = Path(__file__).resolve().parents[4]
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root,
        check=True, capture_output=True, text=True,
    )
    return result.stdout.strip()


def load_parameters(path: Path) -> HeuristicParameters:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return HeuristicParameters.from_dict(payload.get("parameters", payload))


def development_factories(base: HeuristicParameters):
    factories = {
        "wait": WaitPolicy,
        "portable_threshold": PortableThresholdPolicy,
        "full_reserve_1": lambda: AdaptiveScorePolicy(base),
    }
    for reserve in (0, 2, 3):
        parameters = HeuristicParameters.from_dict({
            **base.as_dict(), "plant_safety_reserve": reserve,
        })
        factories[f"reserve_{reserve}"] = (
            lambda parameters=parameters: AdaptiveScorePolicy(parameters)
        )
    for component in COMPONENTS:
        factories[f"ablate_{component}"] = (
            lambda component=component: ComponentAblationPolicy(base, component)
        )
    factories["no_order_memory"] = lambda: NoOrderMemoryPolicy(base)
    return factories


def factory_from_candidate(candidate: dict):
    parameters = HeuristicParameters.from_dict(candidate["parameters"])
    variant = candidate["variant"]
    if variant == "standard":
        return lambda: AdaptiveScorePolicy(parameters)
    if variant == "no_order_memory":
        return lambda: NoOrderMemoryPolicy(parameters)
    if variant.startswith("ablate_"):
        component = variant.removeprefix("ablate_")
        return lambda: ComponentAblationPolicy(parameters, component)
    raise ValueError(f"unknown candidate variant: {variant}")


def validation_factories(path: Path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("selection_split") != "development":
        raise ValueError("validation candidates must be selected on development")
    factories = {
        "wait": WaitPolicy,
        "portable_threshold": PortableThresholdPolicy,
    }
    for candidate in payload["candidates"]:
        name = candidate["name"]
        if name in factories:
            raise ValueError(f"duplicate candidate name: {name}")
        factories[name] = factory_from_candidate(candidate)
    return factories, payload


def metric_value(row: dict, metric: str):
    if metric == "blocked_orders_end":
        return sum(row["blocked_or_running_orders_end"].values())
    if metric == "censored":
        return int(row[metric])
    return row[metric]


def aggregate_rows(rows: list[dict]) -> dict:
    if not rows:
        raise ValueError("cannot aggregate an empty row list")
    values = {
        metric: [float(metric_value(row, metric)) for row in rows]
        for metric in METRICS
    }
    result = {
        "episodes": len(rows),
        **{
            f"{metric}_mean": sum(metric_values) / len(metric_values)
            for metric, metric_values in values.items()
        },
    }
    result["censored_count"] = sum(row["censored"] for row in rows)
    result["actions_rejected_total"] = sum(row["actions_rejected"] for row in rows)
    result["blocked_orders_end_total"] = sum(values["blocked_orders_end"])
    result["wall_seconds_total"] = sum(values["wall_seconds"])
    result["ranking_key"] = [
        result["survival_days_mean"],
        result["censored_mean"],
        -result["hydration_unmet_dwarf_days_mean"],
        -result["actions_rejected_mean"],
        -result["blocked_orders_end_mean"],
    ]
    return result


def aggregate_all(rows: list[dict], policy_names) -> dict:
    result = {}
    for policy in policy_names:
        policy_rows = [row for row in rows if row["policy"] == policy]
        scenarios = sorted({row["scenario"] for row in policy_rows})
        result[policy] = {
            "overall": aggregate_rows(policy_rows),
            "by_scenario": {
                scenario: aggregate_rows([
                    row for row in policy_rows if row["scenario"] == scenario
                ])
                for scenario in scenarios
            },
        }
    return result


def paired_comparison(rows: list[dict], control: str, treatment: str) -> dict:
    index = {
        (row["policy"], row["scenario"], int(row["seed"])): row
        for row in rows
    }
    keys = sorted(
        (scenario, seed)
        for policy, scenario, seed in index
        if policy == control
        and (treatment, scenario, seed) in index
    )
    differences = defaultdict(list)
    survival_wins = survival_losses = survival_ties = 0
    for scenario, seed in keys:
        left = index[(control, scenario, seed)]
        right = index[(treatment, scenario, seed)]
        for metric in METRICS:
            differences[metric].append(
                float(metric_value(right, metric)) - float(metric_value(left, metric))
            )
        survival_delta = differences["survival_days"][-1]
        survival_wins += survival_delta > 0
        survival_losses += survival_delta < 0
        survival_ties += survival_delta == 0
    return {
        "control": control,
        "treatment": treatment,
        "paired_episodes": len(keys),
        "survival_wins": survival_wins,
        "survival_losses": survival_losses,
        "survival_ties": survival_ties,
        "mean_treatment_minus_control": {
            metric: sum(values) / len(values)
            for metric, values in differences.items()
        },
    }


def comparisons(rows: list[dict], policy_names: list[str]) -> dict:
    variants = [
        name for name in policy_names
        if name not in {"wait", "portable_threshold"}
    ]
    controls = ["wait", "portable_threshold"]
    if "full_reserve_1" in policy_names:
        controls.append("full_reserve_1")
    result = {}
    for variant in variants:
        result[variant] = {
            control: paired_comparison(rows, control, variant)
            for control in controls if control != variant
        }
    return result


def write_episode_csv(path: Path, rows: list[dict]) -> None:
    flattened = []
    for row in rows:
        flattened.append({
            "phase": row["phase"],
            "policy": row["policy"],
            "scenario": row["scenario"],
            "seed": row["seed"],
            "survival_days": row["survival_days"],
            "censored": row["censored"],
            "hydration_unmet_dwarf_days": row["hydration_unmet_dwarf_days"],
            "actions_rejected": row["actions_rejected"],
            "drinks_produced": row["drinks_produced"],
            "blocked_orders_end": metric_value(row, "blocked_orders_end"),
            "brew_jobs_completed": row["jobs_completed"]["BREW"],
            "barrel_jobs_completed": row["jobs_completed"]["MAKE_BARREL"],
            "wall_seconds": row["wall_seconds"],
        })
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flattened[0]))
        writer.writeheader()
        writer.writerows(flattened)


def write_aggregate_csv(path: Path, aggregate: dict) -> None:
    rows = []
    for policy, detail in aggregate.items():
        for scenario, summary in [("ALL", detail["overall"]), *detail["by_scenario"].items()]:
            rows.append({"policy": policy, "scenario": scenario, **{
                key: value for key, value in summary.items()
                if key != "ranking_key"
            }})
    fieldnames = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("development", "validation"), required=True)
    parser.add_argument("--parameters", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--candidates", type=Path)
    args = parser.parse_args(argv)

    if args.phase == "development":
        scenarios, seeds = DEVELOPMENT_SCENARIOS, DEVELOPMENT_SEEDS
        base = load_parameters(args.parameters)
        factories = development_factories(base)
        selection = None
    else:
        if args.candidates is None:
            parser.error("--candidates is required for validation")
        scenarios, seeds = VALIDATION_SCENARIOS, VALIDATION_SEEDS
        factories, selection = validation_factories(args.candidates)

    specs = [
        EvaluationSpec(scenario, HORIZON_DAYS, tuple(seeds))
        for scenario in scenarios
    ]
    began = time.perf_counter()
    result = run_suite(factories, specs)
    elapsed = time.perf_counter() - began
    rows = result["episodes"]
    for row in rows:
        row["phase"] = args.phase
    policy_names = list(factories)
    aggregate = aggregate_all(rows, policy_names)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "status": f"controlled_{args.phase}_complete",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": args.phase,
        "portable_observations_only": True,
        "final_test_used": False,
        "horizon_days": HORIZON_DAYS,
        "scenarios": list(scenarios),
        "seeds": list(seeds),
        "policy_entry_point": "strategies.heuristic.policy:AdaptiveScorePolicy",
        "policies": policy_names,
        "selection_manifest": selection,
        "aggregate": aggregate,
        "comparisons": comparisons(rows, policy_names),
        "episodes": rows,
        "suite_wall_seconds": elapsed,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    result_path = args.output_dir / f"{args.phase}_results.json"
    result_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    episode_path = args.output_dir / f"{args.phase}_episodes.csv"
    aggregate_path = args.output_dir / f"{args.phase}_aggregates.csv"
    write_episode_csv(episode_path, rows)
    write_aggregate_csv(aggregate_path, aggregate)

    policy_path = Path(__file__).resolve().parents[1] / "policy.py"
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "phase": args.phase,
        "generated_at_utc": payload["generated_at_utc"],
        "git_commit": git_commit(),
        "policy_sha256": file_sha256(policy_path),
        "parameters_file": str(args.parameters),
        "parameters_sha256": file_sha256(args.parameters),
        "candidate_file": str(args.candidates) if args.candidates else None,
        "candidate_sha256": file_sha256(args.candidates) if args.candidates else None,
        "scenarios": list(scenarios),
        "seeds": list(seeds),
        "horizon_days": HORIZON_DAYS,
        "episode_count": len(rows),
        "policies": policy_names,
        "final_test_used": False,
        "outputs": {
            path.name: {"bytes": path.stat().st_size, "sha256": file_sha256(path)}
            for path in (result_path, episode_path, aggregate_path)
        },
    }
    manifest_path = args.output_dir / f"{args.phase}_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "phase": args.phase,
        "episodes": len(rows),
        "wall_seconds": elapsed,
        "aggregate": {
            policy: detail["overall"] for policy, detail in aggregate.items()
        },
        "outputs": [str(result_path), str(episode_path), str(aggregate_path), str(manifest_path)],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
