"""Minimal simulator example for the selected portable heuristic v1."""
from __future__ import annotations

import json
from pathlib import Path

from dwarf_sim import make_config
from dwarf_sim.policies import load_policy
from dwarf_sim.portable import PortableSimulator


ENTRY_POINT = "strategies.heuristic.policy:AdaptiveScorePolicy"
PARAMETERS_PATH = Path(__file__).resolve().parents[1] / "selected_parameters_v1.json"


def main() -> int:
    parameters = json.loads(PARAMETERS_PATH.read_text(encoding="utf-8"))
    policy = load_policy(ENTRY_POINT, {"parameters": parameters})
    config = make_config(
        "scarce_drinks",
        years=0.5,
        seed=1009,
        decision_days=1,
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=False,
    )
    environment = PortableSimulator(config)
    observation, _ = environment.reset(seed=1009)
    policy.reset(observation, config.as_dict())

    action = policy.act(observation)
    next_observation, reward, terminated, truncated, info = environment.step(action)
    policy.observe_transition(
        observation, action, reward, next_observation,
        terminated, truncated, info,
    )
    print(json.dumps({
        "entry_point": ENTRY_POINT,
        "action": action,
        "reward": reward,
        "terminated": terminated,
        "truncated": truncated,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
