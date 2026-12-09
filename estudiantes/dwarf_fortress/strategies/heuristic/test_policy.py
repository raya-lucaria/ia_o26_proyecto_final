import tempfile
from pathlib import Path
import unittest

from dwarf_sim import make_config
from dwarf_sim.portable import PortableSimulator, validate_action

from strategies.heuristic.evaluation import EvaluationSpec, evaluate_episode
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters


def observation(*, drinks=5, plants=6, wood=8, empty=4, barrels=5,
                population=7, supported=None, inventory_unknown=False):
    inventory = None if inventory_unknown else {
        "PLANT": {"total_units": plants, "unflagged_units": plants},
        "WOOD": {"total_units": wood, "unflagged_units": wood},
    }
    return {
        "schema_version": 1,
        "population": {"current_citizen_ids": list(range(population))},
        "inventory": {"by_type": inventory, "accessible_units": None},
        "storage": {
            "drink_units_total": drinks,
            "barrels_total": barrels,
            "empty_unflagged_barrels": empty,
            "drink_units_accessible": None,
        },
        "supported_actions": supported or {
            "WAIT": True, "BREW": True, "MAKE_BARREL": True,
        },
        "production": {"queued_orders": None},
    }


class ParameterAndScoreTests(unittest.TestCase):
    def test_parameter_validation_and_unknown_keys(self):
        with self.assertRaises(ValueError):
            HeuristicParameters(target_reserve_days=0)
        with self.assertRaises(ValueError):
            HeuristicParameters(critical_reserve_days=80, target_reserve_days=40)
        with self.assertRaises(ValueError):
            HeuristicParameters.from_dict({"invented": 1})

    def test_score_is_weighted_formula(self):
        policy = AdaptiveScorePolicy()
        scores = policy.score_actions(observation(plants=20, empty=4))
        row = scores["BREW_1"]
        p = policy.parameters
        expected = (p.urgency_weight * row["urgency"]
                    + p.future_benefit_weight * row["future_benefit"]
                    - p.resource_cost_weight * row["resource_cost"]
                    - p.overproduction_weight * row["overproduction"])
        self.assertAlmostEqual(row["score"], expected)

    def test_more_resources_allow_two_brew_orders(self):
        action = AdaptiveScorePolicy().act(
            observation(drinks=0, plants=20, empty=4)
        )
        self.assertEqual(action, {"type": "BREW", "quantity": 2})

    def test_low_drinks_with_one_batch_selects_brew_one(self):
        action = AdaptiveScorePolicy().act(
            observation(drinks=5, plants=6, empty=4)
        )
        self.assertEqual(action, {"type": "BREW", "quantity": 1})

    def test_missing_barrels_selects_make_barrel(self):
        action = AdaptiveScorePolicy().act(
            observation(drinks=0, plants=10, wood=5, empty=0, barrels=0)
        )
        self.assertEqual(action, {"type": "MAKE_BARREL", "quantity": 1})

    def test_overproduction_selects_wait(self):
        action = AdaptiveScorePolicy().act(
            observation(drinks=100, plants=30, wood=10, empty=3)
        )
        self.assertEqual(action, {"type": "WAIT"})

    def test_unknown_inventory_is_not_zero(self):
        policy = AdaptiveScorePolicy()
        scores = policy.score_actions(observation(inventory_unknown=True))
        self.assertEqual(set(scores), {"WAIT"})
        self.assertEqual(policy.act(observation(inventory_unknown=True)), {"type": "WAIT"})

    def test_unknown_drinks_is_not_zero(self):
        self.assertEqual(AdaptiveScorePolicy().act(observation(drinks=None)),
                         {"type": "WAIT"})

    def test_unsupported_actions_are_not_selected(self):
        supported = {"WAIT": True, "BREW": False, "MAKE_BARREL": False}
        self.assertEqual(AdaptiveScorePolicy().act(observation(supported=supported)),
                         {"type": "WAIT"})

    def test_selected_actions_satisfy_portable_validator(self):
        policy = AdaptiveScorePolicy()
        obs = observation(drinks=0, plants=20, empty=4)
        action = policy.act(obs)
        self.assertEqual(validate_action(action, obs["supported_actions"]), action)


class MemoryAndIntegrationTests(unittest.TestCase):
    def test_memory_prevents_immediate_order_accumulation(self):
        policy = AdaptiveScorePolicy()
        obs = observation(drinks=0, plants=20, empty=4)
        self.assertEqual(policy.act(obs), {"type": "BREW", "quantity": 2})
        self.assertEqual(policy.act(obs), {"type": "WAIT"})

    def test_reset_clears_episode_memory(self):
        policy = AdaptiveScorePolicy()
        obs = observation(drinks=0, plants=20, empty=4)
        first = policy.act(obs)
        policy.reset(obs, {})
        self.assertEqual(policy.act(obs), first)

    def test_deterministic_for_same_history(self):
        left, right = AdaptiveScorePolicy(), AdaptiveScorePolicy()
        sequence = [observation(drinks=0, plants=20, empty=4),
                    observation(drinks=0, plants=10, empty=2),
                    observation(drinks=25, plants=10, empty=3)]
        self.assertEqual([left.act(obs) for obs in sequence],
                         [right.act(obs) for obs in sequence])

    def test_runs_through_portable_simulator(self):
        env = PortableSimulator(make_config("scarce_drinks", years=0.1, seed=42))
        obs, _ = env.reset(seed=42)
        policy = AdaptiveScorePolicy()
        policy.reset(obs, {})
        action = policy.act(obs)
        next_obs, reward, terminated, truncated, info = env.step(action)
        self.assertEqual(next_obs["schema_version"], 1)
        self.assertGreaterEqual(reward, 0)
        self.assertFalse(terminated)
        self.assertTrue(info["action_results"][0]["accepted"])

    def test_evaluator_records_official_metrics(self):
        spec = EvaluationSpec("scarce_drinks", 30, (41,))
        row = evaluate_episode("adaptive", AdaptiveScorePolicy, spec, 41)
        self.assertEqual(row["policy"], "adaptive")
        self.assertGreater(row["survival_days"], 0)
        self.assertIn("BREW", row["jobs_completed"])
        self.assertGreater(row["wall_seconds"], 0)


if __name__ == "__main__":
    unittest.main()
