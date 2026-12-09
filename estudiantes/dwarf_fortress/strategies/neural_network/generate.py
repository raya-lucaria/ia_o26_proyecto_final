"""Generate a fixed supervised dataset from reproducible exploratory episodes."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import random
from statistics import mean

from dwarf_sim import make_config
from dwarf_sim.portable import PortableSimulator

from .config import (
    ACTION_NAMES,
    ACTION_PAYLOADS,
    DEFAULT_EPISODES,
    DEFAULT_RANDOM_SEED,
    DEVELOPMENT_SEEDS,
    HORIZON_DAYS,
    INTERNAL_VALIDATION_SEED,
    SCENARIOS,
)
from .features import action_mask, extract_features


EXPLORATION_PROFILES = (
    ("uniform", (1.0, 1.0, 1.0, 1.0, 1.0)),
    ("prefer_brew", (0.5, 3.0, 2.0, 0.6, 0.4)),
    ("prefer_barrel", (0.5, 0.6, 0.4, 3.0, 2.0)),
    ("prefer_wait", (3.0, 1.0, 0.7, 1.0, 0.7)),
    ("small_orders", (0.7, 2.0, 0.5, 2.0, 0.5)),
)


class ExploratoryPolicy:
    """Weighted stochastic policy with global inverse-frequency balancing."""

    def __init__(self, rng: random.Random, profile_weights, global_counts: Counter):
        self.rng = rng
        self.profile_weights = tuple(float(value) for value in profile_weights)
        self.global_counts = global_counts

    def act(self, observation):
        mask = action_mask(observation)
        allowed = [index for index, valid in enumerate(mask) if valid]
        weights = [
            self.profile_weights[index] / (1.0 + self.global_counts[index]) ** 0.5
            for index in allowed
        ]
        selected = self.rng.choices(allowed, weights=weights, k=1)[0]
        self.global_counts[selected] += 1
        return selected, dict(ACTION_PAYLOADS[selected]), mask


def _manifest_path(dataset_path: Path) -> Path:
    name = dataset_path.name
    for suffix in (".gz", ".jsonl"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
    return dataset_path.with_name(name + ".manifest.json")


def generate_dataset(
    output: Path,
    episodes: int = DEFAULT_EPISODES,
    horizon_days: int = HORIZON_DAYS,
    random_seed: int = DEFAULT_RANDOM_SEED,
) -> dict:
    if episodes < len(DEVELOPMENT_SEEDS):
        raise ValueError("episodes must cover every development seed")
    if horizon_days < 2:
        raise ValueError("horizon_days must be at least two")
    output.parent.mkdir(parents=True, exist_ok=True)
    global_counts: Counter = Counter()
    scenario_counts: Counter = Counter()
    split_episode_counts: Counter = Counter()
    transition_counts: Counter = Counter()
    labels: list[float] = []
    censored_episodes = 0

    opener = gzip.open if output.suffix == ".gz" else open
    with opener(output, "wt", encoding="utf-8", newline="") as handle:
        for episode_index in range(episodes):
            scenario = SCENARIOS[episode_index % len(SCENARIOS)]
            seed_index = (episode_index // len(SCENARIOS)) % len(DEVELOPMENT_SEEDS)
            simulator_seed = DEVELOPMENT_SEEDS[seed_index]
            split = (
                "internal_validation"
                if simulator_seed == INTERNAL_VALIDATION_SEED
                else "train"
            )
            profile_name, profile_weights = EXPLORATION_PROFILES[
                episode_index % len(EXPLORATION_PROFILES)
            ]
            episode_id = f"episode-{episode_index:04d}-{scenario}-{simulator_seed}"
            policy = ExploratoryPolicy(
                random.Random(random_seed * 1_000_003 + episode_index),
                profile_weights,
                global_counts,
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
            pending_rows = []
            decision_day = 0
            while True:
                action_index, action, mask = policy.act(observation)
                pending_rows.append({
                    "schema_version": 1,
                    "episode_id": episode_id,
                    "episode_index": episode_index,
                    "split": split,
                    "scenario": scenario,
                    "simulator_seed": simulator_seed,
                    "exploration_seed": random_seed * 1_000_003 + episode_index,
                    "exploration_profile": profile_name,
                    "decision_day": decision_day,
                    "observation": observation,
                    "features": extract_features(observation, decision_day).tolist(),
                    "action_index": action_index,
                    "action_name": ACTION_NAMES[action_index],
                    "action": action,
                    "action_mask": mask.astype(int).tolist(),
                })
                next_observation, _, terminated, truncated, _ = environment.step(action)
                observation = next_observation
                decision_day += 1
                if terminated or truncated:
                    break

            report = environment.sim.report()  # Label generation only, never a feature.
            metrics = report["metrics"]
            survival_days = int(metrics["survival_objective_days"])
            censored = bool(metrics["all_original_alive_at_horizon"])
            censored_episodes += censored
            for row in pending_rows:
                future_days = max(0, survival_days - int(row["decision_day"]))
                label = min(1.0, future_days / horizon_days)
                row.update({
                    "episode_survival_days": survival_days,
                    "future_survival_days": future_days,
                    "target_normalized": label,
                    "censored": censored,
                })
                labels.append(label)
                transition_counts[split] += 1
                handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
                handle.write("\n")
            scenario_counts[scenario] += 1
            split_episode_counts[split] += 1

    manifest = {
        "schema_version": 1,
        "dataset": str(output),
        "episodes": episodes,
        "transitions": sum(transition_counts.values()),
        "horizon_days": horizon_days,
        "development_seeds_only": list(DEVELOPMENT_SEEDS),
        "internal_validation_seed": INTERNAL_VALIDATION_SEED,
        "split_policy": "disjoint simulator seed groups; never random transitions",
        "scenario_episode_counts": dict(sorted(scenario_counts.items())),
        "split_episode_counts": dict(sorted(split_episode_counts.items())),
        "split_transition_counts": dict(sorted(transition_counts.items())),
        "action_counts": {
            ACTION_NAMES[index]: global_counts[index] for index in range(len(ACTION_NAMES))
        },
        "label": {
            "definition": "complete observed future survival days divided by experimental horizon",
            "minimum": min(labels),
            "mean": mean(labels),
            "maximum": max(labels),
            "censored_interpretation": "observed survival to horizon, not latent time to death",
            "policy_dependence": "return depends on subsequent exploratory actions; it is not an optimal action value",
        },
        "censored_episodes": censored_episodes,
        "exploration_profiles": [name for name, _ in EXPLORATION_PROFILES],
        "random_seed": random_seed,
        "portable_observations_only": True,
        "final_test_used": False,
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
        default=Path("datos/neural_network/dataset_v1.jsonl.gz"),
    )
    parser.add_argument("--episodes", type=int, default=DEFAULT_EPISODES)
    parser.add_argument("--horizon-days", type=int, default=HORIZON_DAYS)
    parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
    args = parser.parse_args(argv)
    manifest = generate_dataset(args.output, args.episodes, args.horizon_days, args.seed)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
