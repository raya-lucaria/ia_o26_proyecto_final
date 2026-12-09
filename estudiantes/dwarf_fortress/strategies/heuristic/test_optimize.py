import json
from pathlib import Path
import tempfile
import unittest

from strategies.heuristic.evaluation import EvaluationSpec, evaluate_episode
from strategies.heuristic.optimize import (
    OptimizationSettings, SEARCH_SPACE, aggregate, run_optimization,
    sample_parameters,
)
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters


class OptimizerTests(unittest.TestCase):
    def test_sampling_is_reproducible_and_in_range(self):
        a = sample_parameters(7, 1234)
        b = sample_parameters(7, 1234)
        self.assertEqual(a, b)
        self.assertGreaterEqual(a.urgency_weight, SEARCH_SPACE["urgency_weight"][0])
        self.assertLessEqual(a.urgency_weight, SEARCH_SPACE["urgency_weight"][1])
        self.assertLessEqual(a.critical_reserve_days, a.target_reserve_days)

    def test_aggregate_uses_survival_as_first_ranking_component(self):
        row = {
            "survival_days": 20, "censored": False,
            "hydration_unmet_dwarf_days": 3, "actions_rejected": 0,
            "blocked_or_running_orders_end": {"BREW": 1, "MAKE_BARREL": 0},
            "drinks_produced": 25, "wall_seconds": 0.1,
        }
        summary = aggregate([row, {**row, "survival_days": 30}])
        self.assertEqual(summary["survival_days_mean"], 25)
        self.assertEqual(summary["ranking_key"][0], 25)

    def test_short_run_checkpoints_resumes_and_loads_best(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "search"
            base = dict(
                output=output, max_configurations=3, max_hours=0.1,
                search_seed=77, horizon_days=30, validation_top_k=2,
                development_scenarios=("scarce_drinks",),
                development_seeds=(11, 13),
                validation_scenarios=("scarce_drinks",),
                validation_seeds=(17,),
            )
            state = run_optimization(OptimizationSettings(**base))
            self.assertEqual(state["status"], "complete")
            self.assertEqual(state["completed_development_configurations"], 3)
            self.assertEqual(state["completed_validation_configurations"], 2)
            for name in ("manifest.json", "checkpoint.json", "episodes.jsonl",
                         "best_development.json", "best_validated.json"):
                self.assertTrue((output / name).is_file(), name)
            before = (output / "episodes.jsonl").read_text(encoding="utf-8")
            resumed = run_optimization(OptimizationSettings(**base, resume=True))
            after = (output / "episodes.jsonl").read_text(encoding="utf-8")
            self.assertEqual(resumed["status"], "complete")
            self.assertEqual(before, after)

            saved = json.loads((output / "best_validated.json").read_text(encoding="utf-8"))
            parameters = HeuristicParameters.from_dict(saved["parameters"])
            row = evaluate_episode(
                "saved", lambda: AdaptiveScorePolicy(parameters),
                EvaluationSpec("scarce_drinks", 20, (19,)), 19,
            )
            self.assertGreater(row["survival_days"], 0)

    def test_time_limit_stops_without_fabricating_results(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = OptimizationSettings(
                output=Path(directory) / "limited",
                max_configurations=2,
                max_hours=1e-12,
                development_scenarios=("scarce_drinks",),
                development_seeds=(11,),
                validation_scenarios=("scarce_drinks",),
                validation_seeds=(13,),
            )
            state = run_optimization(settings)
            self.assertEqual(state["status"], "time_limit")
            self.assertEqual(state["episode_rows"], 0)

    def test_reserved_time_validates_completed_candidates(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = OptimizationSettings(
                output=Path(directory) / "reserved",
                max_configurations=100_000,
                max_hours=0.0005,
                validation_top_k=2,
                validation_reserve_minutes=15,
                horizon_days=10,
                development_scenarios=("scarce_drinks",),
                development_seeds=(11,),
                validation_scenarios=("scarce_drinks",),
                validation_seeds=(13,),
            )
            state = run_optimization(settings)
            self.assertEqual(state["status"], "development_limit_validation_complete")
            self.assertGreater(state["completed_development_configurations"], 0)
            self.assertLess(state["completed_development_configurations"], 100_000)
            self.assertEqual(state["completed_validation_configurations"], 2)

    def test_existing_run_requires_explicit_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            kwargs = dict(
                output=Path(directory) / "run", max_configurations=1,
                max_hours=0.1, horizon_days=10,
                development_scenarios=("scarce_drinks",), development_seeds=(2,),
                validation_scenarios=("scarce_drinks",), validation_seeds=(3,),
            )
            run_optimization(OptimizationSettings(**kwargs))
            with self.assertRaises(FileExistsError):
                run_optimization(OptimizationSettings(**kwargs))


if __name__ == "__main__":
    unittest.main()
