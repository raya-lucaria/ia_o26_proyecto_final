"""Offline tests for the strict V2C real-observation calibration interface."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from real_game.v2c_calibration.adapter import (
    adapt_measurement,
    evaluate_adapted,
    measurement_from_portable,
)
from real_game.v2c_calibration.analyze_offline import analyze
from real_game.v2c_calibration.cases import RECORDED_FIXTURE, load_cases
from real_game.v2c_calibration.offline_evaluation import (
    DEFAULT_PROTOCOL,
    evaluate_task,
    execute,
)
from strategies.heuristic.final_v2c import (
    FINAL_PARAMETER_SHA256,
    load_final_parameters,
)


class RecordedEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.cases = {case["case_id"]: case for case in load_cases()}

    def test_recorded_alondra_state_preserves_real_categories_and_unknown_access(self):
        trial = json.loads(RECORDED_FIXTURE.read_text(encoding="utf-8"))
        entry = trial["results"][0]
        stock = entry["observation"]["inventory"]["by_type"]
        self.assertEqual(stock["MEAT"]["unflagged_units"], 15)
        self.assertEqual(stock["FISH"]["unflagged_units"], 15)
        self.assertEqual(stock["PLANT"]["unflagged_units"], 30)
        self.assertEqual(stock["DRINK"]["unflagged_units"], 60)
        measurement = measurement_from_portable(
            entry["observation"], entry["before_facilities"]
        )
        self.assertIsNone(measurement["inventory"]["PLANT"]["accessible"])
        self.assertIsNone(measurement["storage"]["empty_available"])

    def test_recorded_state_fails_closed_without_silent_wait(self):
        case = self.cases["real_alondra_region3_readonly"]
        result = evaluate_task(case, "v2c_adapted")
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["action"])
        reasons = {row["reason"] for row in result["issues"]}
        self.assertIn("path_accessibility_not_measured", reasons)
        self.assertIn("real_production_times_not_calibrated", reasons)

    def test_v1_can_replay_recorded_state_but_direct_v2c_cannot(self):
        case = self.cases["real_alondra_region3_readonly"]
        self.assertEqual(evaluate_task(case, "v1_portable")["action"], {"type": "WAIT"})
        direct = evaluate_task(case, "v2c_direct")
        self.assertEqual(direct["status"], "unavailable")
        self.assertIsNone(direct["action"])


class ControlledCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.cases = {case["case_id"]: case for case in load_cases()}

    def test_direct_and_adapted_v2c_are_equivalent_when_contract_is_complete(self):
        for case_id, case in self.cases.items():
            if case["classification"] != "synthetic_control":
                continue
            with self.subTest(case=case_id):
                direct = evaluate_task(case, "v2c_direct")
                adapted = evaluate_task(case, "v2c_adapted")
                self.assertEqual(direct["action"], adapted["action"])
                self.assertTrue(direct["consistent"])
                self.assertTrue(adapted["consistent"])

    def test_incompatible_gather_action_is_reported_not_replaced(self):
        result = evaluate_adapted(self.cases["synthetic_scarce_food"]["measurement"])
        self.assertEqual(result["action"], {"type": "GATHER_FOOD", "quantity": 2})
        self.assertEqual(result["feasibility"]["status"], "not_admitted")
        self.assertEqual(result["feasibility"]["selected_action"], result["action"])

    def test_accessible_zero_is_distinct_from_visible_total(self):
        case = self.cases["synthetic_inaccessible_resources"]
        adapted = adapt_measurement(case["measurement"])
        self.assertEqual(adapted["observation"]["inventory"]["PLANT"]["total"], 30)
        self.assertEqual(adapted["observation"]["inventory"]["PLANT"]["available"], 0)
        result = evaluate_task(case, "v2c_adapted")
        self.assertTrue(result["needs"]["hydration"]["critical"])
        self.assertEqual(result["action"], {"type": "WAIT"})

    def test_incomplete_workshops_do_not_enable_production(self):
        case = self.cases["synthetic_incomplete_workshops"]
        self.assertEqual(case["measurement"]["infrastructure"]["existing"]["STILL"], 1)
        self.assertEqual(case["measurement"]["infrastructure"]["completed"]["STILL"], 0)
        result = evaluate_task(case, "v2c_adapted")
        self.assertEqual(result["action"], {"type": "WAIT"})
        self.assertNotIn("BREW_1", result["scores"])

    def test_observed_pending_brew_prevents_duplicate(self):
        case = self.cases["synthetic_blocked_pending_order"]
        adapted = evaluate_task(case, "v2c_adapted")
        v1 = evaluate_task(case, "v1_portable")
        self.assertEqual(adapted["action"], {"type": "WAIT"})
        self.assertEqual(v1["action"], {"type": "BREW", "quantity": 1})

    def test_final_parameters_remain_unchanged(self):
        parameters = load_final_parameters()
        payload = json.dumps(parameters, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        self.assertEqual(hashlib.sha256(payload.encode("utf-8")).hexdigest(),
                         FINAL_PARAMETER_SHA256)


class OfflineAutomationTests(unittest.TestCase):
    def test_incremental_checkpoint_resume_and_analysis(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "smoke"
            checkpoint = execute(output, DEFAULT_PROTOCOL, resume=False,
                                 smoke=True, max_seconds=60)
            self.assertEqual(checkpoint["status"], "complete")
            self.assertEqual(checkpoint["completed_tasks"], 9)
            with patch(
                "real_game.v2c_calibration.offline_evaluation.evaluate_task",
                side_effect=AssertionError("completed task repeated"),
            ):
                resumed = execute(output, DEFAULT_PROTOCOL, resume=True,
                                  smoke=True, max_seconds=60)
            self.assertEqual(resumed["completed_tasks"], 9)
            analysis = analyze(output)
            self.assertFalse(analysis["survival_evidence"])
            self.assertEqual(analysis["real_recorded_tasks"], 3)
            self.assertTrue((output / "analysis" / "REPORT.md").is_file())

    def test_existing_output_requires_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "existing"
            output.mkdir()
            with self.assertRaises(FileExistsError):
                execute(output, DEFAULT_PROTOCOL, resume=False, smoke=True,
                        max_seconds=60)


if __name__ == "__main__":
    unittest.main()
