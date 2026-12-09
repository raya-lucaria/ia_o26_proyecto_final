from copy import deepcopy
import json
from pathlib import Path
import unittest

from dwarf_sim import SurvivalSimulator, make_config

from strategies.heuristic.extended_evaluation import PilotSpec, PolicyCase, evaluate_case
from strategies.heuristic.extended_policy import (
    ExtendedHeuristicParameters,
    HeuristicV2A,
    HeuristicV2B,
    project_full_to_portable,
)
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters


HERE = Path(__file__).resolve().parent
SELECTED = HeuristicParameters.from_dict(json.loads(
    (HERE / "selected_parameters_v1.json").read_text(encoding="utf-8")
))


def state(scenario="scarce_food", **config_overrides):
    config = make_config(scenario, years=0.2, seed=41, **config_overrides)
    simulator = SurvivalSimulator(config)
    observation, _ = simulator.reset(seed=41)
    return simulator, config, observation


class ProjectionAndParameterTests(unittest.TestCase):
    def test_extended_parameter_validation(self):
        with self.assertRaises(ValueError):
            ExtendedHeuristicParameters(food_target_reserve_days=0)
        with self.assertRaises(ValueError):
            ExtendedHeuristicParameters.from_dict({"invented": 1})

    def test_projection_uses_only_real_full_observation_fields(self):
        _, _, observation = state("combined_scarcity")
        projected = project_full_to_portable(observation)
        self.assertEqual(projected["inventory"]["by_type"]["PLANT"]["unflagged_units"], 4)
        self.assertEqual(projected["storage"]["drink_units_total"], 9)
        self.assertEqual(set(projected["supported_actions"]),
                         {"WAIT", "BREW", "MAKE_BARREL"})

    def test_v1_drink_and_barrel_scores_are_unchanged(self):
        _, config, observation = state("scarce_drinks")
        v1 = AdaptiveScorePolicy(SELECTED)
        v2 = HeuristicV2A(SELECTED)
        projected = project_full_to_portable(observation)
        v1.reset(projected, config.as_dict())
        v2.reset(observation, config.as_dict())
        original = v1.score_actions(projected)
        extended = v2.score_actions(observation)
        for action in ("WAIT", "BREW_1", "BREW_2",
                       "MAKE_BARREL_1", "MAKE_BARREL_2"):
            if action in original:
                self.assertEqual(extended[action], original[action])


class V2ADecisionTests(unittest.TestCase):
    def test_scarce_food_selects_gather_food(self):
        _, config, observation = state("scarce_food")
        policy = HeuristicV2A(SELECTED)
        policy.reset(observation, config.as_dict())
        action = policy.act(observation)
        self.assertEqual(action["type"], "GATHER_FOOD")
        self.assertIn(action["quantity"], (1, 2))

    def test_gather_score_uses_weighted_formula(self):
        _, config, observation = state("scarce_food")
        policy = HeuristicV2A(SELECTED)
        policy.reset(observation, config.as_dict())
        row = policy.score_actions(observation)["GATHER_FOOD_1"]
        expected = (SELECTED.urgency_weight * row["urgency"]
                    + SELECTED.future_benefit_weight * row["future_benefit"]
                    - SELECTED.resource_cost_weight * row["resource_cost"]
                    - SELECTED.overproduction_weight * row["overproduction"])
        self.assertAlmostEqual(row["score"], expected)

    def test_observed_pending_orders_prevent_redundant_gather(self):
        simulator, config, observation = state("scarce_food")
        policy = HeuristicV2A(SELECTED)
        policy.reset(observation, config.as_dict())
        action = policy.act(observation)
        next_observation, *_ = simulator.step(action)
        scores = policy.score_actions(next_observation)
        self.assertNotIn("GATHER_FOOD_1", scores)
        self.assertNotIn("GATHER_FOOD_2", scores)

    def test_exhausted_natural_reserve_disables_gather(self):
        _, config, observation = state("scarce_food")
        observation["environment"]["natural_reserves"]["wild_food"] = 0
        policy = HeuristicV2A(SELECTED)
        policy.reset(observation, config.as_dict())
        scores = policy.score_actions(observation)
        self.assertNotIn("GATHER_FOOD_1", scores)

    def test_food_surplus_does_not_gather(self):
        _, config, observation = state("convenient")
        observation["inventory"]["FOOD"]["available"] = 100
        observation["inventory"]["PLANT"]["available"] = 100
        policy = HeuristicV2A(SELECTED)
        policy.reset(observation, config.as_dict())
        scores = policy.score_actions(observation)
        self.assertNotIn("GATHER_FOOD_1", scores)


class V2BDecisionTests(unittest.TestCase):
    def test_farm_expansion_is_scored_when_capacity_is_insufficient(self):
        _, config, observation = state("scarce_food")
        observation["environment"]["natural_reserves"]["wild_food"] = 0
        policy = HeuristicV2B(SELECTED)
        policy.reset(observation, config.as_dict())
        scores = policy.score_actions(observation)
        self.assertIn("EXPAND_FARM_1", scores)

    def test_seed_capacity_prevents_useless_farm_expansion(self):
        _, config, observation = state("scarce_food")
        observation["agriculture"]["seeds_available"] = 0
        observation["agriculture"]["tiles_by_stage"] = {
            "empty": 2, "planting": 0, "growing": 0,
            "ready": 0, "harvesting": 0,
        }
        policy = HeuristicV2B(SELECTED)
        policy.reset(observation, config.as_dict())
        self.assertNotIn("EXPAND_FARM_1", policy.score_actions(observation))

    def test_pending_farm_cap_prevents_accumulation(self):
        _, config, observation = state("scarce_food")
        observation["production"]["queued"]["EXPAND_FARM"] = 2
        policy = HeuristicV2B(SELECTED)
        policy.reset(observation, config.as_dict())
        self.assertNotIn("EXPAND_FARM_1", policy.score_actions(observation))

    def test_wood_gather_is_justified_by_barrel_input_gap(self):
        _, config, observation = state("scarce_drinks")
        observation["inventory"]["WOOD"]["available"] = 0
        observation["storage"]["empty_available"] = 0
        observation["storage"]["drink_units_total"] = 0
        observation["inventory"]["PLANT"]["available"] = 20
        policy = HeuristicV2B(SELECTED)
        policy.reset(observation, config.as_dict())
        self.assertIn("GATHER_WOOD_1", policy.score_actions(observation))

    def test_unjustified_actions_are_absent(self):
        _, config, observation = state("scarce_food")
        policy = HeuristicV2B(SELECTED)
        policy.reset(observation, config.as_dict())
        actions = {name.rsplit("_", 1)[0]
                   for name in policy.score_actions(observation) if name != "WAIT"}
        self.assertTrue(actions.isdisjoint(
            {"MINE_STONE", "BUILD_STILL", "BUILD_CARPENTER", "BUILD_STORAGE"}
        ))

    def test_busy_workers_increase_resource_cost(self):
        _, config, observation = state("scarce_food")
        idle = deepcopy(observation)
        busy = deepcopy(observation)
        idle["labor"].update({"available_workers": 7, "working": 0})
        busy["labor"].update({"available_workers": 0, "working": 7})
        policy = HeuristicV2B(SELECTED)
        policy.reset(idle, config.as_dict())
        idle_cost = policy.score_actions(idle)["GATHER_FOOD_1"]["resource_cost"]
        busy_cost = policy.score_actions(busy)["GATHER_FOOD_1"]["resource_cost"]
        self.assertGreater(busy_cost, idle_cost)


class DeterminismAndIntegrationTests(unittest.TestCase):
    def test_variants_are_deterministic_for_same_observation_history(self):
        simulator, config, observation = state("scarce_food")
        history = [observation]
        for _ in range(2):
            next_observation, *_ = simulator.step({"type": "WAIT"})
            history.append(next_observation)
        for policy_class in (HeuristicV2A, HeuristicV2B):
            left, right = policy_class(SELECTED), policy_class(SELECTED)
            left.reset(history[0], config.as_dict())
            right.reset(history[0], config.as_dict())
            self.assertEqual([left.act(row) for row in history],
                             [right.act(row) for row in history])

    def test_v2b_runs_through_unchanged_full_simulator(self):
        simulator, config, observation = state("combined_scarcity")
        policy = HeuristicV2B(SELECTED)
        policy.reset(observation, config.as_dict())
        action = policy.act(observation)
        next_observation, reward, terminated, truncated, info = simulator.step(action)
        self.assertIn(action["type"], {
            "WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD",
            "EXPAND_FARM", "GATHER_WOOD",
        })
        self.assertGreaterEqual(reward, 0)
        self.assertFalse(terminated)
        self.assertFalse(truncated)
        self.assertTrue(info["action_results"][0]["accepted"])
        self.assertEqual(next_observation["time"]["day"], 1)

    def test_extended_evaluator_records_required_metrics(self):
        case = PolicyCase(
            "v2a", lambda: HeuristicV2A(SELECTED), "simulator_full_v0.2",
            ("WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD"),
        )
        row = evaluate_case(case, PilotSpec("scarce_food", 12, (41,)), 41)
        for key in ("food_unmet_dwarf_days", "hydration_unmet_dwarf_days",
                    "food_produced", "investments_completed",
                    "pending_or_running_orders_end", "actions_rejected",
                    "wall_seconds", "cpu_seconds"):
            self.assertIn(key, row)


if __name__ == "__main__":
    unittest.main()
