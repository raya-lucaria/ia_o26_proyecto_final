from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
import unittest
import uuid

from real_game.v2c_calibration.adapter import evaluate_adapted
from real_game.v2c_calibration.cases import load_cases
from real_game.v2c_calibration.nightly_cases import (
    FINAL_SIMULATOR_SEEDS, SPLITS, load_nightly_cases, measurement_fingerprint,
)
from real_game.v2c_calibration.nightly_pipeline import (
    PILOT_CASES, POLICIES, analyze, evaluate_task, execute, information_available,
    select_candidate,
)
from real_game.v2c_calibration.variants import V2CHybrid, V2CHybridProtected, V2CPartial
from strategies.heuristic.final_v2c import FINAL_PARAMETER_SHA256, load_final_parameters


def _original(case_id):
    return next(case for case in load_cases() if case["case_id"] == case_id)


class ExperimentalVariantTests(unittest.TestCase):
    def test_partial_uses_only_complete_score_families(self):
        measurement = deepcopy(_original("synthetic_scarce_drinks")["measurement"])
        measurement["agriculture"] = None
        result = V2CPartial().decide(measurement)
        self.assertIsNone(result["action"])
        self.assertEqual(result["decision_status"], "insufficient_information")
        self.assertIn("BREW", result["excluded_actions"])
        self.assertFalse(result["global_optimality_claimed"])

    def test_partial_matches_strict_action_when_required_fields_are_complete(self):
        measurement = _original("synthetic_scarce_drinks")["measurement"]
        partial = V2CPartial().decide(measurement)
        strict = evaluate_adapted(measurement)
        self.assertEqual(partial["action"], strict["action"])
        self.assertEqual(partial["action"]["type"], "BREW")

    def test_hybrid_fallback_is_explicit_on_real_record(self):
        measurement = _original("real_alondra_region3_readonly")["measurement"]
        result = V2CHybrid().decide(measurement)
        self.assertEqual(result["decision_source"], "v1_fallback_explicit")
        self.assertEqual(result["action"], {"type": "WAIT"})
        self.assertIn("unflagged", result["fallback_semantics"])

    def test_real_information_audit_preserves_unknowns(self):
        measurement = _original("real_alondra_region3_readonly")["measurement"]
        audit = information_available(measurement)
        self.assertEqual(audit["accessible_inventory_types"], [])
        self.assertFalse(audit["production_complete"])
        self.assertFalse(audit["container_state"])

    def test_protected_does_not_guess_missing_real_fields(self):
        measurement = _original("real_alondra_region3_readonly")["measurement"]
        result = V2CHybridProtected().decide(measurement)
        self.assertIsNone(result["action"])
        self.assertEqual(result["decision_status"], "insufficient_information")
        self.assertFalse(result["execution_authorized"])

    def test_protected_blocks_pending_redundant_brew(self):
        measurement = _original("synthetic_blocked_pending_order")["measurement"]
        result = V2CHybridProtected().decide(measurement)
        self.assertIsNone(result["action"])
        self.assertEqual(result["decision_status"], "external_intervention_required")

    def test_protected_exposes_incompatible_action_without_emitting_it(self):
        measurement = _original("synthetic_scarce_food")["measurement"]
        result = V2CHybridProtected().decide(measurement)
        self.assertIsNone(result["action"])
        self.assertEqual(result["proposed_action"]["type"], "GATHER_FOOD")
        self.assertEqual(result["decision_status"], "action_incompatible")

    def test_contradiction_blocks_every_new_variant(self):
        measurement = deepcopy(_original("synthetic_scarce_drinks")["measurement"])
        measurement["inventory"]["PLANT"].update(total=1, accessible=4)
        for policy in (V2CPartial(), V2CHybrid(), V2CHybridProtected()):
            result = policy.decide(measurement)
            self.assertIsNone(result["action"])
            self.assertEqual(result["decision_status"], "contradictory_observation")

    def test_final_parameters_remain_the_published_configuration(self):
        self.assertTrue(load_final_parameters())
        self.assertEqual(FINAL_PARAMETER_SHA256,
                         "9038ea8ed0d96282988f455b7726db9fb38824dc0ff0da66221a45c584d13823")


class NightlyProtocolTests(unittest.TestCase):
    def test_splits_are_unique_and_do_not_use_final_seeds(self):
        cases = load_nightly_cases()
        self.assertEqual({case["split"] for case in cases}, set(SPLITS))
        self.assertEqual(len(cases), len({case["case_id"] for case in cases}))
        self.assertEqual(len(cases), len({measurement_fingerprint(case["measurement"])
                                         for case in cases}))
        self.assertEqual(FINAL_SIMULATOR_SEEDS, tuple(range(4901, 4911)))
        self.assertTrue(all(case["provenance"].get("simulator_seed") is None
                            for case in cases if case["classification"] != "real_recorded"))

    def test_selection_can_choose_none(self):
        cases = [case for case in load_nightly_cases()
                 if case["case_id"] in PILOT_CASES]
        results = [evaluate_task(case, policy) for case in cases for policy in POLICIES]
        for row in results:
            if row["policy"].startswith("v2c_") and row["policy"] not in ("v2c_strict",):
                row["consistent"] = False
        self.assertIsNone(select_candidate(results)["selected"])

    def test_incremental_pilot_resume_and_analysis(self):
        output = Path(__file__).resolve().parents[1] / "results" / f"_nightly_unit_{uuid.uuid4().hex}"
        try:
            first = execute(output, Path(__file__).with_name("nightly_protocol.json"),
                            pilot=True, max_seconds=60)
            task_ids = set(first["results"])
            self.assertEqual(first["status"], "pilot_complete")
            self.assertEqual(len(task_ids), len(PILOT_CASES) * len(POLICIES))
            self.assertEqual({row["split"] for row in first["results"].values()}, {"development"})
            second = execute(output, Path(__file__).with_name("nightly_protocol.json"),
                             resume=True, pilot=True, max_seconds=60)
            self.assertEqual(task_ids, set(second["results"]))
            analysis = analyze(output)
            self.assertEqual(analysis["tasks"], len(task_ids))
            self.assertTrue((output / "analysis" / "REPORT.md").is_file())
            self.assertTrue((output / "analysis" / "critical_responses.svg").is_file())
        finally:
            if output.exists():
                shutil.rmtree(output)


if __name__ == "__main__":
    unittest.main()
