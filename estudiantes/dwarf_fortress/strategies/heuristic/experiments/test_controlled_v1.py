import unittest

from strategies.heuristic.experiments.controlled_v1 import (
    COMPONENTS,
    ComponentAblationPolicy,
    NoOrderMemoryPolicy,
)
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters


def observation():
    return {
        "schema_version": 1,
        "population": {"current_citizen_ids": list(range(7))},
        "inventory": {"by_type": {
            "PLANT": {"total_units": 20, "unflagged_units": 20},
            "WOOD": {"total_units": 8, "unflagged_units": 8},
        }},
        "storage": {
            "drink_units_total": 0,
            "barrels_total": 5,
            "empty_unflagged_barrels": 4,
        },
        "supported_actions": {
            "WAIT": True, "BREW": True, "MAKE_BARREL": True,
        },
    }


class ControlledVariantTests(unittest.TestCase):
    def test_each_ablation_removes_exactly_one_weighted_term(self):
        parameters = HeuristicParameters()
        full = AdaptiveScorePolicy(parameters).score_actions(observation())["BREW_1"]
        signed_terms = {
            "urgency": parameters.urgency_weight * full["urgency"],
            "future_benefit": (
                parameters.future_benefit_weight * full["future_benefit"]
            ),
            "resource_cost": -parameters.resource_cost_weight * full["resource_cost"],
            "overproduction": (
                -parameters.overproduction_weight * full["overproduction"]
            ),
        }
        for component in COMPONENTS:
            with self.subTest(component=component):
                ablated = ComponentAblationPolicy(
                    parameters, component
                ).score_actions(observation())["BREW_1"]
                self.assertAlmostEqual(
                    ablated["score"], full["score"] - signed_terms[component]
                )

    def test_no_memory_repeats_action_that_full_policy_suppresses(self):
        obs = observation()
        full = AdaptiveScorePolicy()
        memoryless = NoOrderMemoryPolicy()
        first = full.act(obs)
        self.assertEqual(memoryless.act(obs), first)
        self.assertEqual(full.act(obs), {"type": "WAIT"})
        self.assertEqual(memoryless.act(obs), first)
        self.assertEqual(memoryless._pending_brew, [])
        self.assertEqual(memoryless._pending_barrel, [])

    def test_unknown_component_is_rejected(self):
        with self.assertRaises(ValueError):
            ComponentAblationPolicy(HeuristicParameters(), "invented")


if __name__ == "__main__":
    unittest.main()
