"""Generate counterfactual supervised labels from cloned reachable states.

Each selected portable state is evaluated under all five actions.  Branches
start from an identical simulator snapshot (including RNG) and then follow the
same stochastic continuation-policy seed.  Labels are returns conditioned on
that continuation policy, not optimal action values.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import mean, median
import time

from dwarf_sim import SurvivalSimulator, make_config
from dwarf_sim.portable import PortableSimulator

from .config import (
    ACTION_NAMES,
    ACTION_PAYLOADS,
    DEFAULT_RANDOM_SEED,
    DEVELOPMENT_SEEDS,
    HORIZON_DAYS,
    INTERNAL_VALIDATION_SEED,
    SCENARIOS,
)
from .features import action_mask, extract_features
from .generate import EXPLORATION_PROFILES, ExploratoryPolicy


DEFAULT_EPISODES = 300
DEFAULT_STATES_PER_EPISODE = 5
DEFAULT_ROLLOUTS_PER_ACTION = 3
CONTINUATION_WEIGHTS = (0.5, 3.0, 2.0, 1.5, 1.0)


def _canonical_hash(value) -> str:
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _environment_from_snapshot(snapshot: dict) -> PortableSimulator:
    environment = PortableSimulator.__new__(PortableSimulator)
    environment.sim = SurvivalSimulator.from_snapshot(deepcopy(snapshot))
    return environment


def _manifest_path(dataset_path: Path) -> Path:
    name = dataset_path.name
    for suffix in (".gz", ".jsonl"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
    return dataset_path.with_name(name + ".manifest.json")


def _quantile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _distribution(values: list[float]) -> dict:
    return {
        "count": len(values),
        "minimum": min(values),
        "q1": _quantile(values, 0.25),
        "median": median(values),
        "mean": mean(values),
        "q3": _quantile(values, 0.75),
        "maximum": max(values),
    }


def _drink_units(snapshot: dict) -> float:
    return sum(
        float(container.get("amount", 0))
        for container in snapshot.get("containers", [])
        if container.get("content_type") == "DRINK"
        and container.get("accessible", True)
        and not container.get("forbidden", False)
    )


def select_state_indices(snapshots: list[dict], requested: int) -> list[int]:
    """Select initial, critical-low-drink, late, and stratified reachable states."""
    if requested < 1:
        raise ValueError("states_per_episode must be positive")
    count = len(snapshots)
    if count == 0:
        raise ValueError("exploratory episode produced no states")
    target = min(requested, count)
    selected = {0}
    if target > 1:
        selected.add(min(range(count), key=lambda index: _drink_units(snapshots[index])))
    if target > 2:
        selected.add(count - 1)
    quantile_index = 1
    while len(selected) < target:
        denominator = max(target - 1, 1)
        candidate = round((count - 1) * quantile_index / denominator)
        selected.add(min(count - 1, candidate))
        quantile_index += 1
        if quantile_index > count * 2:
            selected.update(range(count))
    return sorted(selected)[:target]


class ContinuationPolicy:
    """Fixed stochastic rollout policy, independent of the heuristic v1."""

    def __init__(self, seed: int):
        self.rng = random.Random(seed)

    def act(self, observation):
        mask = action_mask(observation)
        allowed = [index for index, valid in enumerate(mask) if valid]
        weights = [CONTINUATION_WEIGHTS[index] for index in allowed]
        selected = self.rng.choices(allowed, weights=weights, k=1)[0]
        return dict(ACTION_PAYLOADS[selected])


def _run_branch(
    snapshot: dict,
    action_index: int,
    continuation_seed: int,
    expected_snapshot_hash: str,
    expected_observation: dict,
) -> dict:
    environment = _environment_from_snapshot(snapshot)
    if _canonical_hash(environment.sim.snapshot()) != expected_snapshot_hash:
        raise AssertionError("counterfactual clone does not match source snapshot")
    if environment.observe() != expected_observation:
        raise AssertionError("counterfactual portable observation differs at branch start")
    start_day = int(snapshot["day"])
    action = dict(ACTION_PAYLOADS[action_index])
    _, _, terminated, truncated, info = environment.step(action)
    continuation = ContinuationPolicy(continuation_seed)
    while not (terminated or truncated):
        next_action = continuation.act(environment.observe())
        _, _, terminated, truncated, _ = environment.step(next_action)
    report = environment.sim.report()
    survival_day = int(report["metrics"]["survival_objective_days"])
    return {
        "future_survival_days": max(0, survival_day - start_day),
        "censored": bool(report["metrics"]["all_original_alive_at_horizon"]),
        "first_action_accepted": all(
            bool(response.get("accepted")) for response in info["action_results"]
        ),
        "final_snapshot_sha256": _canonical_hash(environment.sim.snapshot()),
    }


def _exploratory_episode(
    episode_index: int,
    horizon_days: int,
    random_seed: int,
    global_action_counts: Counter,
):
    # Three scenarios and four seeds are coprime: advancing both indices covers
    # their full Cartesian product every 12 episodes.  It also makes the first
    # four pilot episodes cover every development seed, including the held-out
    # internal-validation seed.
    scenario = SCENARIOS[episode_index % len(SCENARIOS)]
    simulator_seed = DEVELOPMENT_SEEDS[episode_index % len(DEVELOPMENT_SEEDS)]
    profile_name, profile_weights = EXPLORATION_PROFILES[
        episode_index % len(EXPLORATION_PROFILES)
    ]
    exploration_seed = random_seed * 1_000_003 + episode_index
    policy = ExploratoryPolicy(
        random.Random(exploration_seed), profile_weights, global_action_counts
    )
    config = make_config(
        scenario,
        years=horizon_days / 336,
        seed=simulator_seed,
        decision_days=1,
        randomized_start=False,
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=False,
    )
    environment = PortableSimulator(config)
    observation, _ = environment.reset(seed=simulator_seed)
    snapshots = []
    observations = []
    while True:
        snapshots.append(environment.sim.snapshot())
        observations.append(observation)
        _, action, _ = policy.act(observation)
        observation, _, terminated, truncated, _ = environment.step(action)
        if terminated or truncated:
            break
    return {
        "environment": environment,
        "scenario": scenario,
        "simulator_seed": simulator_seed,
        "exploration_seed": exploration_seed,
        "exploration_profile": profile_name,
        "snapshots": snapshots,
        "observations": observations,
    }


def generate_counterfactual_dataset(
    output: Path,
    *,
    episodes: int = DEFAULT_EPISODES,
    states_per_episode: int = DEFAULT_STATES_PER_EPISODE,
    rollouts_per_action: int = DEFAULT_ROLLOUTS_PER_ACTION,
    horizon_days: int = HORIZON_DAYS,
    random_seed: int = DEFAULT_RANDOM_SEED,
    verify_reproducibility: bool = True,
) -> dict:
    if episodes < len(DEVELOPMENT_SEEDS):
        raise ValueError("episodes must cover every development seed")
    if states_per_episode < 1 or rollouts_per_action < 1 or horizon_days < 2:
        raise ValueError("states, rollouts, and horizon must be positive")
    output.parent.mkdir(parents=True, exist_ok=True)
    opener = gzip.open if output.suffix == ".gz" else open
    global_action_counts: Counter = Counter()
    scenario_episode_counts: Counter = Counter()
    split_episode_counts: Counter = Counter()
    action_rows: Counter = Counter()
    state_ranges: list[float] = []
    state_seconds: list[float] = []
    selected_heights: list[int] = []
    clone_equivalence_checks = 0
    original_unchanged_checks = 0
    reproducibility_checks = 0
    total_rows = 0
    total_states = 0
    began = time.perf_counter()

    with opener(output, "wt", encoding="utf-8", newline="") as handle:
        for episode_index in range(episodes):
            episode = _exploratory_episode(
                episode_index, horizon_days, random_seed, global_action_counts
            )
            environment = episode["environment"]
            original_end_before = _canonical_hash(environment.sim.snapshot())
            selected = select_state_indices(episode["snapshots"], states_per_episode)
            episode_id = (
                f"v2-episode-{episode_index:04d}-{episode['scenario']}-"
                f"{episode['simulator_seed']}"
            )
            split = (
                "internal_validation"
                if episode["simulator_seed"] == INTERNAL_VALIDATION_SEED
                else "train"
            )
            for within_episode_index, state_index in enumerate(selected):
                state_began = time.perf_counter()
                snapshot = episode["snapshots"][state_index]
                observation = episode["observations"][state_index]
                snapshot_hash = _canonical_hash(snapshot)
                state_id = f"{episode_id}-state-{state_index:03d}"
                mask = action_mask(observation)
                if not mask.all():
                    raise AssertionError("simulator state does not support all five actions")
                labels_for_state = []
                buffered_rows = []
                for action_index in range(len(ACTION_NAMES)):
                    outcomes = []
                    for rollout_index in range(rollouts_per_action):
                        continuation_seed = (
                            random_seed * 1_000_003
                            + episode_index * 100_003
                            + within_episode_index * 1_009
                            + rollout_index
                        )
                        outcome = _run_branch(
                            snapshot,
                            action_index,
                            continuation_seed,
                            snapshot_hash,
                            observation,
                        )
                        outcomes.append(outcome)
                        clone_equivalence_checks += 1
                        if (
                            verify_reproducibility
                            and reproducibility_checks == 0
                            and action_index == 0
                            and rollout_index == 0
                        ):
                            repeated = _run_branch(
                                snapshot,
                                action_index,
                                continuation_seed,
                                snapshot_hash,
                                observation,
                            )
                            if repeated != outcome:
                                raise AssertionError("counterfactual rollout is not reproducible")
                            reproducibility_checks += 1
                    future_days = [item["future_survival_days"] for item in outcomes]
                    label = mean(future_days) / horizon_days
                    labels_for_state.append(label)
                    buffered_rows.append({
                        "schema_version": 2,
                        "episode_id": episode_id,
                        "state_id": state_id,
                        "episode_index": episode_index,
                        "split": split,
                        "scenario": episode["scenario"],
                        "simulator_seed": episode["simulator_seed"],
                        "exploration_seed": episode["exploration_seed"],
                        "exploration_profile": episode["exploration_profile"],
                        "decision_day": int(snapshot["day"]),
                        "state_snapshot_sha256": snapshot_hash,
                        "observation": observation,
                        "features": extract_features(observation, snapshot["day"]).tolist(),
                        "action_index": action_index,
                        "action_name": ACTION_NAMES[action_index],
                        "action": dict(ACTION_PAYLOADS[action_index]),
                        "action_mask": mask.astype(int).tolist(),
                        "rollouts": rollouts_per_action,
                        "future_survival_days_by_rollout": future_days,
                        "target_normalized": label,
                        "censored": all(item["censored"] for item in outcomes),
                        "censored_fraction": mean(
                            int(item["censored"]) for item in outcomes
                        ),
                        "first_action_accepted_fraction": mean(
                            int(item["first_action_accepted"]) for item in outcomes
                        ),
                        "label_semantics": (
                            "observed future survival under a shared stochastic "
                            "continuation policy; not an optimal action value"
                        ),
                    })
                    action_rows[ACTION_NAMES[action_index]] += 1
                for row in buffered_rows:
                    handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
                    handle.write("\n")
                    total_rows += 1
                state_ranges.append(max(labels_for_state) - min(labels_for_state))
                selected_heights.append(int(snapshot["day"]))
                state_seconds.append(time.perf_counter() - state_began)
                total_states += 1
            original_end_after = _canonical_hash(environment.sim.snapshot())
            if original_end_after != original_end_before:
                raise AssertionError("counterfactual evaluation altered exploratory episode")
            original_unchanged_checks += 1
            scenario_episode_counts[episode["scenario"]] += 1
            split_episode_counts[split] += 1

    elapsed = time.perf_counter() - began
    ties = sum(value <= 1e-12 for value in state_ranges)
    manifest = {
        "schema_version": 2,
        "dataset": str(output),
        "episodes": episodes,
        "sampled_states": total_states,
        "rows": total_rows,
        "rows_per_state": len(ACTION_NAMES),
        "states_per_episode_requested": states_per_episode,
        "rollouts_per_action": rollouts_per_action,
        "horizon_days": horizon_days,
        "development_seeds_only": list(DEVELOPMENT_SEEDS),
        "internal_validation_seed": INTERNAL_VALIDATION_SEED,
        "split_policy": "episode and simulator-seed disjoint",
        "scenario_episode_counts": dict(sorted(scenario_episode_counts.items())),
        "split_episode_counts": dict(sorted(split_episode_counts.items())),
        "action_row_counts": dict(action_rows),
        "selected_state_day_distribution": _distribution(
            [float(value) for value in selected_heights]
        ),
        "label_range_within_state": _distribution(state_ranges),
        "all_actions_tied_states": ties,
        "all_actions_tied_fraction": ties / total_states,
        "states_with_action_differences": total_states - ties,
        "runtime": {
            "total_seconds": elapsed,
            "seconds_per_state": _distribution(state_seconds),
        },
        "verification": {
            "clone_equivalence_checks": clone_equivalence_checks,
            "original_episode_unchanged_checks": original_unchanged_checks,
            "reproducibility_checks": reproducibility_checks,
            "snapshot_includes_rng": True,
            "common_continuation_seed_across_actions": True,
        },
        "continuation_policy": {
            "type": "fixed stochastic weighted portable policy",
            "action_weights": {
                ACTION_NAMES[index]: CONTINUATION_WEIGHTS[index]
                for index in range(len(ACTION_NAMES))
            },
            "can_produce_drinks": True,
            "heuristic_teacher_used": False,
            "label_limitation": (
                "returns are conditioned on subsequent continuation-policy actions "
                "and are not optimal action values"
            ),
        },
        "portable_observations_only_for_network_inputs": True,
        "final_test_used": False,
        "random_seed": random_seed,
    }
    manifest_path = _manifest_path(output)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("datos/neural_network/dataset_v2.jsonl.gz"),
    )
    parser.add_argument("--episodes", type=int, default=DEFAULT_EPISODES)
    parser.add_argument(
        "--states-per-episode", type=int, default=DEFAULT_STATES_PER_EPISODE
    )
    parser.add_argument(
        "--rollouts-per-action", type=int, default=DEFAULT_ROLLOUTS_PER_ACTION
    )
    parser.add_argument("--horizon-days", type=int, default=HORIZON_DAYS)
    parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
    parser.add_argument(
        "--skip-reproducibility-check", action="store_true",
        help="Skip the duplicate first-branch check (not recommended).",
    )
    args = parser.parse_args(argv)
    manifest = generate_counterfactual_dataset(
        args.output,
        episodes=args.episodes,
        states_per_episode=args.states_per_episode,
        rollouts_per_action=args.rollouts_per_action,
        horizon_days=args.horizon_days,
        random_seed=args.seed,
        verify_reproducibility=not args.skip_reproducibility_check,
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
