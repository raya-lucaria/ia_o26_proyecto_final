"""Trace and compare frozen neural policies on development seeds only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from dwarf_sim import make_config
from dwarf_sim.portable import PortableSimulator

from .config import ACTION_NAMES, ACTION_PAYLOADS, DEVELOPMENT_SEEDS, HORIZON_DAYS, SCENARIOS
from .policy import NeuralNetworkPolicy, OrderControlledNeuralNetworkPolicy


def _action_name(action):
    for name, payload in zip(ACTION_NAMES, ACTION_PAYLOADS):
        if action == payload:
            return name
    return str(action.get("type", "UNKNOWN"))


def _actual_pending(simulator):
    # Diagnostic-only simulator access.  These counts are never passed to a policy.
    return {
        kind: sum(
            job.kind == kind and job.status in ("queued", "running")
            for job in simulator.jobs
        )
        for kind in ("BREW", "MAKE_BARREL")
    }


def _portable_state(observation):
    inventory = observation.get("inventory", {}).get("by_type")
    units = lambda kind: None if inventory is None else inventory.get(kind, {}).get(
        "unflagged_units", 0
    )
    storage = observation.get("storage", {})
    return {
        "drinks": storage.get("drink_units_total"),
        "plants": units("PLANT"),
        "wood": units("WOOD"),
        "barrels": storage.get("barrels_total"),
        "empty_barrels": storage.get("empty_unflagged_barrels"),
    }


def trace_episode(name, factory, scenario, seed, horizon_days):
    config = make_config(
        scenario,
        years=horizon_days / 336,
        seed=seed,
        decision_days=1,
        randomized_start=False,
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=False,
    )
    environment = PortableSimulator(config)
    observation, _ = environment.reset(seed=seed)
    policy = factory()
    policy.reset(observation, config.as_dict())
    trace = []
    submitted = Counter()
    rejected = Counter()
    maximum_pending = {"BREW": 0, "MAKE_BARREL": 0}

    while True:
        day = environment.sim.day
        actual_before = _actual_pending(environment.sim)
        action = policy.act(observation)
        action_name = _action_name(action)
        submitted[action_name] += 1
        predicted_values = dict(policy.last_values)
        predicted_best = max(predicted_values, key=predicted_values.get)
        next_observation, reward, terminated, truncated, info = environment.step(action)
        responses = info.get("action_results", [])
        reasons = [
            response.get("reason", "unknown")
            for response in responses
            if not response.get("accepted")
        ]
        rejected.update(reasons)
        actual_after = _actual_pending(environment.sim)
        for kind, count in actual_after.items():
            maximum_pending[kind] = max(maximum_pending[kind], count)
        trace.append({
            "day": day,
            "portable_state": _portable_state(observation),
            "predicted_values": predicted_values,
            "network_argmax": predicted_best,
            "selected_action": action_name,
            "accepted": all(response.get("accepted") for response in responses),
            "rejection_reasons": reasons,
            "policy_pending_source": getattr(policy, "last_pending_source", None),
            "policy_pending_estimate": getattr(policy, "last_pending_orders", None),
            "operational_mask": getattr(policy, "last_operational_mask", None),
            "actual_pending_before_evaluator_only": actual_before,
            "actual_pending_after_evaluator_only": actual_after,
        })
        callback = getattr(policy, "observe_transition", None)
        if callable(callback):
            callback(
                observation, action, reward, next_observation,
                terminated, truncated, info,
            )
        observation = next_observation
        if terminated or truncated:
            break

    report = environment.sim.report()
    metrics = report["metrics"]
    ending_pending = _actual_pending(environment.sim)
    return {
        "policy": name,
        "scenario": scenario,
        "seed": seed,
        "survival_days": metrics["survival_objective_days"],
        "censored": bool(metrics["all_original_alive_at_horizon"]),
        "first_death_cause": report["outcome"]["first_death_cause"],
        "hydration_unmet_dwarf_days": metrics["hydration_unmet_dwarf_days"],
        "drinks_produced": metrics["drinks_produced"],
        "actions_submitted": dict(submitted),
        "rejection_reasons": dict(rejected),
        "ending_pending": ending_pending,
        "maximum_pending": maximum_pending,
        "trace": trace,
    }


def _summary(episodes):
    result = {}
    for policy in sorted({episode["policy"] for episode in episodes}):
        rows = [episode for episode in episodes if episode["policy"] == policy]
        result[policy] = {
            "episodes": len(rows),
            "survival_days_mean": mean(row["survival_days"] for row in rows),
            "censored_count": sum(row["censored"] for row in rows),
            "actions_rejected_total": sum(
                sum(row["rejection_reasons"].values()) for row in rows
            ),
            "ending_pending_total": sum(
                sum(row["ending_pending"].values()) for row in rows
            ),
            "drinks_produced_total": sum(row["drinks_produced"] for row in rows),
        }
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path("modelos/neural_network/mlp_v2_60.pt"))
    parser.add_argument(
        "--normalization", type=Path,
        default=Path("modelos/neural_network/normalization_v2_60.json"),
    )
    parser.add_argument(
        "--policies", nargs="+", choices=("original", "controlled"),
        default=("original", "controlled"),
    )
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=SCENARIOS)
    parser.add_argument("--horizon-days", type=int, default=HORIZON_DAYS)
    parser.add_argument(
        "--output", type=Path,
        default=Path("datos/neural_network/order_control_development.json"),
    )
    parser.add_argument("--max-pending-per-kind", type=int, default=2)
    parser.add_argument("--max-pending-total", type=int, default=4)
    parser.add_argument("--estimate-ttl-decisions", type=int, default=14)
    args = parser.parse_args(argv)

    factories = {
        "original": lambda: NeuralNetworkPolicy(args.model, args.normalization),
        "controlled": lambda: OrderControlledNeuralNetworkPolicy(
            args.model,
            args.normalization,
            max_pending_per_kind=args.max_pending_per_kind,
            max_pending_total=args.max_pending_total,
            estimate_ttl_decisions=args.estimate_ttl_decisions,
        ),
    }
    episodes = [
        trace_episode(policy, factories[policy], scenario, seed, args.horizon_days)
        for policy in args.policies
        for scenario in args.scenarios
        for seed in DEVELOPMENT_SEEDS
    ]
    payload = {
        "split": "development_only",
        "development_seeds": list(DEVELOPMENT_SEEDS),
        "official_or_final_seeds_used": False,
        "diagnostic_note": (
            "actual_pending_* fields are evaluator-only traces and are never "
            "available to either policy"
        ),
        "model": str(args.model),
        "normalization": str(args.normalization),
        "order_control": {
            "max_pending_per_kind": args.max_pending_per_kind,
            "max_pending_total": args.max_pending_total,
            "estimate_ttl_decisions": args.estimate_ttl_decisions,
        },
        "summary": _summary(episodes),
        "episodes": episodes,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({"output": str(args.output), "summary": payload["summary"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
