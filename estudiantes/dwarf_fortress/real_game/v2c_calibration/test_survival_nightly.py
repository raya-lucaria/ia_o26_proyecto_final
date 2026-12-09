from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import shutil
import unittest
import uuid

from dwarf_sim import SurvivalSimulator, make_config

from real_game.v2c_calibration.adapter import adapt_measurement
from real_game.v2c_calibration.survival_nightly import (
    DEFAULT_PROTOCOL, HybridSimulatorBridge, POLICIES, analyze, build_tasks,
    evaluate_trajectory, execute, load_protocol, simulator_measurement,
)


class SurvivalProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = load_protocol(DEFAULT_PROTOCOL)

    def test_frozen_counts_and_seed_separation(self):
        tasks = build_tasks(self.protocol, pilot=False)
        self.assertEqual(len(tasks), 810)
        self.assertEqual(len({row["trajectory_id"] for row in tasks}), 810)
        self.assertEqual(set(self.protocol["seeds"]), set(range(6101, 6111)))
        self.assertNotIn(self.protocol["pilot_seed"], self.protocol["seeds"])
        self.assertEqual(self.protocol["expected_logical_records"], 3240)

    def test_exact_simulator_projection_satisfies_strict_contract(self):
        config = make_config("combined_scarcity", years=0.1, seed=6001)
        simulator = SurvivalSimulator(config)
        observation, _ = simulator.reset(seed=6001)
        measurement = simulator_measurement(observation, config.as_dict())
        adapted = adapt_measurement(measurement)
        self.assertEqual(adapted["status"], "compatible")
        self.assertEqual(measurement["inventory"]["WOOD"]["accessible"],
                         observation["inventory"]["WOOD"]["available"])
        self.assertEqual(measurement["storage"]["empty_available"],
                         observation["storage"]["empty_available"])

    def test_hybrid_abstention_is_explicit_transport_wait(self):
        condition = next(row for row in self.protocol["conditions"]
                         if row["id"] == "reg_scarce_food")
        row = evaluate_trajectory(policy_id="v2c_hybrid_protected",
                                  condition=condition, seed=6001,
                                  difficulty="normal", horizons=(14,))[0]
        self.assertGreater(row["abstentions"], 0)
        self.assertEqual(row["abstentions"], row["transport_waits"])
        self.assertGreater(row["incompatible_proposals"], 0)
        self.assertFalse(row["real_df_survival_evidence"])

    def test_prefix_snapshot_equals_independent_short_run(self):
        condition = next(row for row in self.protocol["conditions"]
                         if row["id"] == "reg_combined_scarcity")
        prefixes = evaluate_trajectory(policy_id="v2c_final", condition=condition,
                                       seed=6001, difficulty="normal",
                                       horizons=(14, 28))
        independent = evaluate_trajectory(policy_id="v2c_final", condition=condition,
                                          seed=6001, difficulty="normal",
                                          horizons=(14,))[0]
        for key in ("survival_days", "food_unmet_dwarf_days",
                    "hydration_unmet_dwarf_days", "food_produced", "drinks_produced"):
            self.assertEqual(prefixes[0][key], independent[key])

    def test_checkpoint_resume_does_not_repeat_completed_trajectory(self):
        output = Path(__file__).resolve().parents[1] / "results" / f"_survival_unit_{uuid.uuid4().hex}"
        try:
            first = execute(output, DEFAULT_PROTOCOL, pilot=True, max_seconds=60,
                            trajectory_limit=1)
            completed = deepcopy(first["completed_trajectories"])
            self.assertEqual(len(completed), 1)
            second = execute(output, DEFAULT_PROTOCOL, resume=True, pilot=True,
                             max_seconds=60, trajectory_limit=1)
            self.assertEqual(len(second["completed_trajectories"]), 2)
            for key, value in completed.items():
                self.assertEqual(second["completed_trajectories"][key], value)
            result = analyze(output)
            self.assertEqual(result["logical_records"], 8)
        finally:
            if output.exists():
                shutil.rmtree(output)


if __name__ == "__main__":
    unittest.main()
