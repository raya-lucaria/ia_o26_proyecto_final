from copy import deepcopy
import json
from pathlib import Path
import unittest

from dwarf_sim import SurvivalSimulator, make_config

from strategies.heuristic.extended_policy import HeuristicV2B
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.v2c_policy import (
    HeuristicV2C,
    V2CHydrationParameters,
)


HERE = Path(__file__).resolve().parent
SELECTED = HeuristicParameters.from_dict(json.loads(
    (HERE / "selected_parameters_v1.json").read_text(encoding="utf-8")
))


def full_state(scenario="combined_scarcity", seed=1009, **overrides):
    config = make_config(scenario, years=0.2, seed=seed, **overrides)
    simulator = SurvivalSimulator(config)
    observation, _ = simulator.reset(seed=seed)
    return simulator, config, observation


def isolated_brew_simulator(*, plants, barrels=1, stills=1):
    config = make_config(
        "convenient", years=0.1, seed=73, start_farm_tiles=0,
        start_stills=stills, water="abundant",
        initial={
            "FOOD": 20, "PLANT": plants, "SEEDS": 0,
            "WOOD": 0, "STONE": 0, "drinks": 0, "barrels": barrels,
        },
    )
    simulator = SurvivalSimulator(config)
    simulator.reset(seed=73)
    return simulator


def finish_brew(simulator, limit=8):
    for _ in range(limit):
        if simulator.metrics["jobs_completed"].get("BREW", 0):
            return
        simulator.step({"type": "WAIT"})
    raise AssertionError("BREW did not finish within the unit-test limit")


class ExactSimulatorBrewMechanicsTests(unittest.TestCase):
    def test_one_plant_partial_brew_produces_five_drinks(self):
        simulator = isolated_brew_simulator(plants=1)
        _, _, _, _, info = simulator.step({"type": "BREW", "quantity": 1})
        self.assertTrue(info["action_results"][0]["accepted"])
        finish_brew(simulator)
        self.assertEqual(simulator.metrics["plants_brewed"], 1)
        self.assertEqual(simulator.metrics["drinks_produced"], 5)

    def test_four_plant_partial_brew_produces_twenty_drinks(self):
        simulator = isolated_brew_simulator(plants=4)
        simulator.step({"type": "BREW", "quantity": 1})
        finish_brew(simulator)
        self.assertEqual(simulator.metrics["plants_brewed"], 4)
        self.assertEqual(simulator.metrics["drinks_produced"], 20)
        self.assertEqual(simulator.metrics["seeds_recovered"], 4)

    def test_brew_can_be_prequeued_before_plants_exist(self):
        simulator = isolated_brew_simulator(plants=0)
        response = simulator.apply_action({"type": "BREW", "quantity": 1})
        self.assertTrue(response["accepted"])
        self.assertEqual(simulator.observe()["production"]["queued"]["BREW"], 1)
        simulator.add_item("PLANT", "MUSHROOM_HELMET_PLUMP", 2)
        finish_brew(simulator)
        self.assertEqual(simulator.metrics["drinks_produced"], 10)

    def test_missing_barrel_blocks_start_but_not_queue_acceptance(self):
        simulator = isolated_brew_simulator(plants=4, barrels=0)
        _, _, _, _, info = simulator.step({"type": "BREW", "quantity": 1})
        self.assertTrue(info["action_results"][0]["accepted"])
        observation = simulator.observe()
        self.assertEqual(observation["production"]["queued"]["BREW"], 1)
        self.assertEqual(simulator.metrics["jobs_started"].get("BREW", 0), 0)

    def test_missing_still_blocks_start_but_not_queue_acceptance(self):
        simulator = isolated_brew_simulator(plants=4, stills=0)
        _, _, _, _, info = simulator.step({"type": "BREW", "quantity": 1})
        self.assertTrue(info["action_results"][0]["accepted"])
        self.assertEqual(simulator.observe()["production"]["queued"]["BREW"], 1)
        self.assertEqual(simulator.metrics["jobs_started"].get("BREW", 0), 0)


class V2CScoreAndRestrictionTests(unittest.TestCase):
    def test_parameter_validation(self):
        with self.assertRaises(ValueError):
            V2CHydrationParameters(drinks_per_plant=0)
        with self.assertRaises(ValueError):
            V2CHydrationParameters(
                urgency_shortage_share=0.7, urgency_critical_share=0.4
            )
        with self.assertRaises(ValueError):
            V2CHydrationParameters.from_dict({"invented": 1})

    def test_combined_scarcity_exposes_partial_brew_v2b_rejects(self):
        _, config, observation = full_state()
        v2b, v2c = HeuristicV2B(SELECTED), HeuristicV2C(SELECTED)
        v2b.reset(observation, config.as_dict())
        v2c.reset(observation, config.as_dict())
        self.assertNotIn("BREW_1", v2b.score_actions(observation))
        row = v2c.score_actions(observation)["BREW_1"]
        self.assertEqual(row["expected_input_plants"], 4)
        self.assertEqual(row["expected_drinks"], 20)
        self.assertEqual(v2c.act(observation), {"type": "BREW", "quantity": 1})

    def test_partial_brew_score_uses_original_weighted_formula(self):
        _, config, observation = full_state()
        policy = HeuristicV2C(SELECTED)
        policy.reset(observation, config.as_dict())
        row = policy.score_actions(observation)["BREW_1"]
        expected = (SELECTED.urgency_weight * row["urgency"]
                    + SELECTED.future_benefit_weight * row["future_benefit"]
                    - SELECTED.resource_cost_weight * row["resource_cost"]
                    - SELECTED.overproduction_weight * row["overproduction"])
        self.assertAlmostEqual(row["score"], expected)

    def test_score_accounts_for_two_day_brew_time(self):
        _, config, observation = full_state()
        policy = HeuristicV2C(SELECTED)
        policy.reset(observation, config.as_dict())
        row = policy.score_actions(observation)["BREW_1"]
        self.assertEqual(row["estimated_wait_days"], config.brew_days)
        immediate_reserve = observation["storage"]["drink_units_accessible"] / (
            observation["population"]["alive"] * SELECTED.drink_units_per_person_day
        )
        self.assertLess(row["projected_reserve_days"], immediate_reserve)

    def test_lower_drinks_increase_hydration_urgency(self):
        _, config, observation = full_state()
        high = deepcopy(observation)
        low = deepcopy(observation)
        high["storage"]["drink_units_accessible"] = 20
        high["storage"]["drink_units_total"] = 20
        low["storage"]["drink_units_accessible"] = 2
        low["storage"]["drink_units_total"] = 2
        policy = HeuristicV2C(SELECTED)
        policy.reset(high, config.as_dict())
        high_urgency = policy.score_actions(high)["BREW_1"]["urgency"]
        policy.reset(low, config.as_dict())
        low_urgency = policy.score_actions(low)["BREW_1"]["urgency"]
        self.assertGreater(low_urgency, high_urgency)

    def test_food_scarcity_increases_resource_cost(self):
        _, config, observation = full_state()
        abundant = deepcopy(observation)
        scarce = deepcopy(observation)
        abundant["inventory"]["FOOD"]["available"] = 30
        scarce["inventory"]["FOOD"]["available"] = 0
        policy = HeuristicV2C(SELECTED)
        policy.reset(abundant, config.as_dict())
        abundant_cost = policy.score_actions(abundant)["BREW_1"]["resource_cost"]
        policy.reset(scarce, config.as_dict())
        scarce_cost = policy.score_actions(scarce)["BREW_1"]["resource_cost"]
        self.assertGreater(scarce_cost, abundant_cost)

    def test_one_observed_pending_brew_blocks_another(self):
        _, config, observation = full_state()
        observation["production"]["queued"]["BREW"] = 1
        policy = HeuristicV2C(SELECTED)
        policy.reset(observation, config.as_dict())
        self.assertNotIn("BREW_1", policy.score_actions(observation))

    def test_missing_still_is_not_prequeued_by_policy(self):
        _, config, observation = full_state()
        observation["infrastructure"]["completed"]["STILL"] = 0
        policy = HeuristicV2C(SELECTED)
        policy.reset(observation, config.as_dict())
        self.assertNotIn("BREW_1", policy.score_actions(observation))

    def test_ready_crop_allows_bounded_prequeue_without_plants(self):
        _, config, observation = full_state()
        observation["inventory"]["PLANT"]["available"] = 0
        observation["agriculture"]["tiles_by_stage"].update({
            "empty": 0, "growing": 0, "ready": 1, "harvesting": 0,
        })
        policy = HeuristicV2C(SELECTED)
        policy.reset(observation, config.as_dict())
        row = policy.score_actions(observation)["BREW_1"]
        self.assertTrue(row["prequeued"])
        self.assertLessEqual(
            row["estimated_wait_days"],
            policy.hydration_parameters.prequeue_max_resource_wait_days
            + config.brew_days,
        )

    def test_growing_crop_without_plants_is_not_prequeued(self):
        _, config, observation = full_state()
        observation["inventory"]["PLANT"]["available"] = 0
        observation["agriculture"]["tiles_by_stage"].update({
            "empty": 0, "growing": 1, "ready": 0, "harvesting": 0,
        })
        policy = HeuristicV2C(SELECTED)
        policy.reset(observation, config.as_dict())
        self.assertNotIn("BREW_1", policy.score_actions(observation))

    def test_v2b_food_and_farm_scores_are_preserved(self):
        _, config, observation = full_state("scarce_food")
        left, right = HeuristicV2B(SELECTED), HeuristicV2C(SELECTED)
        left.reset(observation, config.as_dict())
        right.reset(observation, config.as_dict())
        v2b_scores = left.score_actions(observation)
        v2c_scores = right.score_actions(observation)
        for action in ("GATHER_FOOD_1", "GATHER_FOOD_2",
                       "EXPAND_FARM_1", "EXPAND_FARM_2", "GATHER_WOOD_1"):
            if action in v2b_scores:
                self.assertEqual(v2c_scores[action], v2b_scores[action])


class V2CIntegrationTests(unittest.TestCase):
    def test_running_brew_prevents_immediate_duplicate(self):
        simulator, config, observation = full_state()
        policy = HeuristicV2C(SELECTED)
        policy.reset(observation, config.as_dict())
        action = policy.act(observation)
        self.assertEqual(action["type"], "BREW")
        next_observation, _, _, _, info = simulator.step(action)
        self.assertTrue(info["action_results"][0]["accepted"])
        self.assertNotIn("BREW_1", policy.score_actions(next_observation))

    def test_deterministic_for_same_history(self):
        _, config, observation = full_state()
        left, right = HeuristicV2C(SELECTED), HeuristicV2C(SELECTED)
        left.reset(observation, config.as_dict())
        right.reset(observation, config.as_dict())
        history = [observation, deepcopy(observation), deepcopy(observation)]
        self.assertEqual([left.act(row) for row in history],
                         [right.act(row) for row in history])


if __name__ == "__main__":
    unittest.main()
