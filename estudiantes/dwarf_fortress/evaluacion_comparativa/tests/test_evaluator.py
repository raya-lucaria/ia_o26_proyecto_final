from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from evaluacion_comparativa.registry import RESERVED_FINAL_SEEDS, STRATEGIES
from evaluacion_comparativa.runner import (
    aggregate_run,
    atomic_json,
    parameter_fingerprint,
    run_preflight,
    validate_seeds,
)
from strategies.heuristic.policy import AdaptiveScorePolicy
from ga.agente_ga import AgenteGA, GENOMA, MAX_ORDENES


class EvaluatorTests(unittest.TestCase):
    def test_registry_has_requested_groups_and_native_cadences(self):
        self.assertEqual(set(STRATEGIES), {
            "wait", "portable_threshold", "adaptive_score_v1",
            "neural_v3_controlled", "agente_c", "pure_mcts",
            "policy_value", "neural_guided_mcts", "agente_ga",
        })
        self.assertEqual(STRATEGIES["adaptive_score_v1"].group, "portable")
        self.assertEqual(STRATEGIES["pure_mcts"].group, "oracle")
        self.assertEqual(STRATEGIES["agente_c"].group, "extended")
        self.assertEqual(STRATEGIES["agente_c"].native_decision_days, 2)
        self.assertEqual(STRATEGIES["agente_ga"].group, "extended")
        self.assertEqual(STRATEGIES["agente_ga"].native_decision_days, 1)
        self.assertEqual(STRATEGIES["pure_mcts"].native_decision_days, 7)

    def test_agente_ga_genome_is_fingerprinted_and_burst_is_bounded(self):
        from dwarf_sim import SurvivalSimulator, make_config

        config = make_config(
            "combined_scarcity", years=0.02, seed=42,
            decision_days=1, difficulty="normal", enemies="off",
        )
        simulator = SurvivalSimulator(config)
        observation, _ = simulator.reset(seed=42)
        policy = AgenteGA()
        policy.reset(observation, config)
        before = parameter_fingerprint(policy)
        action = policy.act(observation)
        self.assertTrue(isinstance(action, dict) or isinstance(action, list))
        if isinstance(action, list):
            self.assertLessEqual(len(action), MAX_ORDENES)
            self.assertTrue(all(isinstance(item, dict) for item in action))
        simulator.step(action)
        self.assertEqual(before, parameter_fingerprint(policy))
        policy.g["brew_disparo"] += 1
        self.assertNotEqual(before, parameter_fingerprint(policy))
        self.assertEqual(GENOMA["ritmo"], 1)

    def test_reserved_final_seeds_are_rejected(self):
        validate_seeds([42, 211])
        for seed in (1000, 1031, 3000, 3103):
            self.assertIn(seed, RESERVED_FINAL_SEEDS)
            with self.assertRaises(ValueError):
                validate_seeds([42, seed])

    def test_parameter_fingerprint_ignores_episode_memory(self):
        policy = AdaptiveScorePolicy()
        before = parameter_fingerprint(policy)
        policy.steps = 99
        policy._pending_brew = [1, 2]
        self.assertEqual(before, parameter_fingerprint(policy))

    def test_atomic_json_and_aggregate_ignore_errors(self):
        with tempfile.TemporaryDirectory(
            dir=Path(__file__).resolve().parents[2]
        ) as directory:
            run_dir = Path(directory)
            manifest = {
                "schema_version": 1,
                "run_id": "unit",
                "manifest_id": "manifest-unit",
                "experiment": {
                    "strategies": ["wait", "portable_threshold"],
                    "scenarios": ["scarce_drinks"],
                    "environment_seeds": [42],
                    "policy_seeds": [0],
                },
            }
            atomic_json(run_dir / "manifest.json", manifest)
            complete = {
                "schema_version": 1, "status": "complete",
                "run_id": "unit", "manifest_id": "manifest-unit",
                "job_id": "job-wait", "strategy": "wait", "group": "portable",
                "scenario": "scarce_drinks", "environment_seed": 42,
                "policy_seed": 0, "restricted_survival_days": 10,
                "censored": False, "food_unmet_dwarf_days": 1,
                "hydration_unmet_dwarf_days": 2, "drinks_produced": 0,
                "actions_rejected": 0, "pending_orders_total": 0,
                "wall_seconds": 0.1, "cpu_seconds": 0.1,
                "search_transitions": 0, "parameters_unchanged": True,
                "decision_days": 1,
            }
            atomic_json(run_dir / "episodes/job-wait.json", complete)
            error = {
                "schema_version": 1, "status": "error",
                "run_id": "unit", "manifest_id": "manifest-unit",
                "job_id": "job-threshold", "strategy": "portable_threshold",
                "group": "portable", "scenario": "scarce_drinks",
                "environment_seed": 42, "policy_seed": 0, "error": "expected",
            }
            atomic_json(run_dir / "episodes/job-threshold.json", error)
            result = aggregate_run(run_dir)
            self.assertEqual(result["valid_episode_count"], 1)
            self.assertEqual(result["invalid_episode_count"], 1)
            self.assertFalse(result["paired_comparison_complete"])
            self.assertEqual(
                result["incomplete_pairs"][0]["missing_strategies"],
                ["portable_threshold"],
            )
            parsed = json.loads((run_dir / "aggregate.json").read_text(encoding="utf-8"))
            self.assertEqual(parsed["valid_episode_count"], 1)

    def test_preflight_self_contained_policies(self):
        with tempfile.TemporaryDirectory(
            dir=Path(__file__).resolve().parents[2]
        ) as directory:
            result = run_preflight(
                ["wait", "portable_threshold", "adaptive_score_v1", "agente_c", "agente_ga", "pure_mcts"],
                Path(directory),
            )
            self.assertTrue(all(row["runnable"] for row in result["strategies"].values()))


if __name__ == "__main__":
    unittest.main()
