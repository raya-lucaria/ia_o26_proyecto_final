from __future__ import annotations

from copy import deepcopy
import unittest

from dwarf_sim import SurvivalSimulator, make_config

from real_game.v2c_calibration.capability_variant import (
    CapabilityAwareHybrid, SimulatorCapabilityV2C,
)
from real_game.v2c_calibration.cases import load_cases
from real_game.v2c_calibration.survival_nightly import (
    DEFAULT_PROTOCOL, evaluate_trajectory, load_protocol,
)
from strategies.heuristic.final_v2c import FinalHeuristicV2C


def _case(case_id):
    return next(row for row in load_cases() if row["case_id"] == case_id)


class CapabilityVariantTests(unittest.TestCase):
    def test_complete_simulator_preserves_final_v2c_action(self):
        config = make_config("scarce_food", years=0.5, seed=6002)
        simulator = SurvivalSimulator(config)
        observation, _ = simulator.reset(seed=6002)
        final = FinalHeuristicV2C(); final.reset(observation, config.as_dict())
        variant = SimulatorCapabilityV2C(); variant.reset(observation, config.as_dict())
        self.assertEqual(variant.act(observation), final.act(observation))

    def test_bootstrap_is_a_four_component_scored_investment(self):
        config = make_config("combined_scarcity", years=0.5, seed=6002,
                             start_stills=0, start_carpenters=0, start_farm_tiles=0)
        simulator = SurvivalSimulator(config)
        observation, _ = simulator.reset(seed=6002)
        policy = SimulatorCapabilityV2C(); policy.reset(observation, config.as_dict())
        scores = policy.score_actions(observation)
        row = scores["BUILD_STILL_1"]
        self.assertEqual(policy.act(observation), {"type": "BUILD_STILL", "quantity": 1})
        for key in ("urgency", "future_benefit", "resource_cost", "overproduction", "score"):
            self.assertIn(key, row)

    def test_dfhack_mode_does_not_enable_simulator_only_actions(self):
        result = CapabilityAwareHybrid("dfhack_protected").decide_measurement(
            _case("synthetic_scarce_food")["measurement"])
        self.assertNotEqual((result.get("action") or {}).get("type"), "GATHER_FOOD")
        self.assertEqual(result["decision_source"], "v1_verified_alternative")
        self.assertEqual(result["primary_rejection"]["status"], "action_incompatible")

    def test_incomplete_real_record_remains_fail_closed(self):
        result = CapabilityAwareHybrid("dfhack_protected").decide_measurement(
            _case("real_alondra_region3_readonly")["measurement"])
        self.assertIsNone(result.get("action"))
        self.assertEqual(result["decision_status"], "insufficient_information")

    def test_bootstrap_improves_no_infrastructure_smoke(self):
        protocol = load_protocol(DEFAULT_PROTOCOL)
        condition = next(row for row in protocol["conditions"]
                         if row["id"] == "no_workshops_no_farm")
        final = evaluate_trajectory(policy_id="v2c_final", condition=condition,
                                    seed=6002, difficulty="normal", horizons=(56,))[0]
        variant = evaluate_trajectory(policy_id="v2c_capability_aware", condition=condition,
                                      seed=6002, difficulty="normal", horizons=(56,))[0]
        self.assertLess(final["survival_days"], 56)
        self.assertEqual(variant["survival_days"], 56)
        self.assertGreater(variant["investments_completed"].get("BUILD_STILL", 0), 0)
        self.assertEqual(variant["actions_rejected"], 0)


if __name__ == "__main__":
    unittest.main()
