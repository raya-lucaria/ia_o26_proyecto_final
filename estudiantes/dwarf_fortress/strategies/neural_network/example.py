"""Ejemplo de integración de la red neuronal v3 controlada."""
from __future__ import annotations

import json

from dwarf_sim import make_config
from dwarf_sim.portable import PortableSimulator

from .policy import OrderControlledNeuralNetworkPolicy


def main() -> int:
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

    policy = OrderControlledNeuralNetworkPolicy(
        model_path="modelos/neural_network/mlp_v3_relative.pt",
        normalization_path="modelos/neural_network/normalization_v3_relative.json",
    )

    policy.reset(observation, config.as_dict())
    action = policy.act(observation)

    next_observation, reward, terminated, truncated, info = (
        environment.step(action)
    )

    policy.observe_transition(
        observation,
        action,
        reward,
        next_observation,
        terminated,
        truncated,
        info,
    )

    print(json.dumps({
        "entry_point": (
            "strategies.neural_network.policy:"
            "OrderControlledNeuralNetworkPolicy"
        ),
        "model": "v3_relative",
        "action": action,
        "predicted_values": policy.last_values,
        "action_mask": policy.last_action_mask,
    }, indent=2, ensure_ascii=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())