import json
from pathlib import Path
import shutil
import unittest
import uuid

from strategies.heuristic.extended_policy import ExtendedHeuristicParameters
from strategies.heuristic.optimize_v2c import seed_audit
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.v2c_optimization import (
    DEFAULT_MAX_SECONDS,
    build_leaderboard,
    execute_plan,
    generate_candidate_plan,
    lexicographic_rank_key,
    make_manifest,
    summarize_candidate,
    validate_parameters,
)
from strategies.heuristic.v2c_policy import V2CHydrationParameters


HERE = Path(__file__).resolve().parent


def originals():
    return HeuristicParameters(), ExtendedHeuristicParameters(), V2CHydrationParameters()


def fake_row(candidate_id="cfg", scenario="s", seed=1, *, survival=168,
             censored=True, exposure=100, food=0, hydration=0,
             rejected=0, blocked=0, plant_spent=0):
    return {
        "episode_id": f"{candidate_id}|{scenario}|{seed}",
        "candidate_id": candidate_id,
        "scenario": scenario,
        "seed": seed,
        "horizon_days": 168,
        "survival_days": survival,
        "censored": censored,
        "first_death_cause": "",
        "dwarf_days_alive": exposure,
        "food_unmet_dwarf_days": food,
        "hydration_unmet_dwarf_days": hydration,
        "food_unmet_rate": food / exposure,
        "hydration_unmet_rate": hydration / exposure,
        "food_produced": 10,
        "drinks_produced": 10,
        "plants_harvested": 10,
        "plants_brewed": plant_spent,
        "wood_gathered": 0,
        "barrels_made": 0,
        "material_spent": {"PLANT": plant_spent},
        "investments_completed": {},
        "jobs_completed": {},
        "actions_submitted": {"WAIT": survival},
        "actions_rejected": rejected,
        "blocked_orders_end": {"BREW": blocked} if blocked else {},
        "blocked_orders_end_total": blocked,
        "decisions": survival,
        "wall_seconds": 0.01,
        "cpu_seconds": 0.01,
    }


class CandidateGenerationTests(unittest.TestCase):
    def test_original_configuration_is_mandatory_first_candidate(self):
        base, extended, hydration = originals()
        plan = generate_candidate_plan(
            base, extended, hydration, max_configs=3, search_seed=11
        )
        self.assertEqual(plan[0]["candidate_id"], "v2c_original")
        self.assertTrue(plan[0]["is_original_reference"])
        self.assertEqual(plan[0]["parameters"]["base"], base.as_dict())
        self.assertEqual(plan[0]["parameters"]["extended"], extended.as_dict())
        self.assertEqual(plan[0]["parameters"]["hydration"], hydration.as_dict())

    def test_candidate_generation_is_reproducible_and_seeded(self):
        base, extended, hydration = originals()
        left = generate_candidate_plan(
            base, extended, hydration, max_configs=8, search_seed=123
        )
        right = generate_candidate_plan(
            base, extended, hydration, max_configs=8, search_seed=123
        )
        other = generate_candidate_plan(
            base, extended, hydration, max_configs=8, search_seed=124
        )
        self.assertEqual(left, right)
        self.assertNotEqual(left[1:], other[1:])

    def test_all_generated_candidates_satisfy_parameter_constraints(self):
        plan = generate_candidate_plan(
            *originals(), max_configs=30, search_seed=7
        )
        for candidate in plan:
            validate_parameters(candidate["parameters"])
            self.assertLessEqual(
                candidate["parameters"]["base"]["critical_reserve_days"],
                candidate["parameters"]["base"]["target_reserve_days"],
            )
            self.assertLessEqual(
                candidate["parameters"]["extended"]["food_critical_reserve_days"],
                candidate["parameters"]["extended"]["food_target_reserve_days"],
            )

    def test_seed_audit_separates_all_declared_splits(self):
        development = seed_audit("development", (1009, 1013))
        validation = seed_audit("validation", (2003, 2011))
        self.assertTrue(development["disjoint_from_final_test"])
        self.assertTrue(validation["disjoint_from_final_test"])
        with self.assertRaises(RuntimeError):
            seed_audit("development", (3001,))


class RankingAndNormalizationTests(unittest.TestCase):
    def test_rates_are_pooled_by_exposure_not_mean_of_episode_rates(self):
        rows = [
            fake_row(exposure=100, food=10, hydration=10),
            fake_row(seed=2, exposure=300, food=10, hydration=10),
        ]
        summary = summarize_candidate(rows)
        self.assertAlmostEqual(summary["food_unmet_rate"], 20 / 400)
        self.assertAlmostEqual(summary["hydration_unmet_rate"], 20 / 400)

    def test_survival_precedes_all_secondary_metrics(self):
        survivor = summarize_candidate([
            fake_row(survival=168, censored=True, food=90, hydration=30,
                     rejected=2, blocked=2, plant_spent=20)
        ])
        shorter = summarize_candidate([
            fake_row(survival=167, censored=False, food=0, hydration=0)
        ])
        self.assertLess(lexicographic_rank_key(survivor),
                        lexicographic_rank_key(shorter))

    def test_hydration_then_food_then_invalid_orders_break_ties(self):
        clean = summarize_candidate([fake_row(food=1, hydration=0)])
        thirsty = summarize_candidate([fake_row(food=0, hydration=1)])
        hungry = summarize_candidate([fake_row(food=2, hydration=0)])
        rejected = summarize_candidate([fake_row(food=1, hydration=0, rejected=1)])
        self.assertLess(lexicographic_rank_key(clean),
                        lexicographic_rank_key(thirsty))
        self.assertLess(lexicographic_rank_key(clean),
                        lexicographic_rank_key(hungry))
        self.assertLess(lexicographic_rank_key(clean),
                        lexicographic_rank_key(rejected))

    def test_leaderboard_keeps_only_twenty_complete_full_configs(self):
        checkpoint = {"configurations": {}}
        base, extended, hydration = originals()
        parameters = {
            "base": base.as_dict(),
            "extended": extended.as_dict(),
            "hydration": hydration.as_dict(),
        }
        for index in range(25):
            summary = summarize_candidate([
                fake_row(candidate_id=f"c{index}", survival=168 - index)
            ])
            checkpoint["configurations"][f"c{index}"] = {
                "complete": True,
                "is_original_reference": index == 0,
                "parameters": parameters,
                "summary": summary,
            }
        checkpoint["configurations"]["partial"] = {
            "complete": False,
            "is_original_reference": False,
            "parameters": parameters,
            "summary": None,
        }
        leaderboard = build_leaderboard(checkpoint, top_k=20)
        self.assertEqual(leaderboard["completed_configurations"], 25)
        self.assertEqual(len(leaderboard["top"]), 20)
        self.assertNotIn("partial", {row["candidate_id"] for row in leaderboard["top"]})


class CheckpointAndResumeTests(unittest.TestCase):
    def setUp(self):
        ignored_results = HERE / "results"
        ignored_results.mkdir(exist_ok=True)
        self.test_root = ignored_results / ("optimizer_test_" + uuid.uuid4().hex)
        self.test_root.mkdir()
        self.output = self.test_root / "search"
        candidates = generate_candidate_plan(
            *originals(), max_configs=2, search_seed=9
        )
        self.manifest = make_manifest(
            phase="development",
            candidates=candidates,
            scenarios=("one", "two"),
            seeds=(1, 2),
            horizon_days=168,
            search_seed=9,
            max_seconds=60,
            top_k=20,
            seed_audit={"test": True},
        )

    def tearDown(self):
        shutil.rmtree(self.test_root)

    def test_incremental_checkpoint_and_resume_skip_completed_episodes(self):
        calls = []

        def evaluator(candidate, scenario, seed, horizon):
            episode_id = f"{candidate['candidate_id']}|{scenario}|{seed}"
            calls.append(episode_id)
            return fake_row(candidate["candidate_id"], scenario, seed)

        first = execute_plan(
            self.output, self.manifest, resume=False,
            evaluator=evaluator, episode_limit=3,
        )
        self.assertEqual(first["status"], "interrupted_for_test")
        self.assertEqual(first["completed_episode_count"], 3)
        checkpoint_on_disk = json.loads(
            (self.output / "checkpoint.json").read_text(encoding="utf-8")
        )
        self.assertEqual(checkpoint_on_disk["completed_episode_count"], 3)

        second = execute_plan(
            self.output, self.manifest, resume=True, evaluator=evaluator
        )
        self.assertEqual(second["status"], "complete")
        self.assertEqual(second["completed_episode_count"], 8)
        self.assertEqual(len(calls), 8)
        self.assertEqual(len(set(calls)), 8)
        lines = (self.output / "episodes.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
        self.assertEqual(len(lines), 8)

    def test_existing_output_requires_resume(self):
        def evaluator(candidate, scenario, seed, horizon):
            return fake_row(candidate["candidate_id"], scenario, seed)

        execute_plan(
            self.output, self.manifest, resume=False,
            evaluator=evaluator, episode_limit=1,
        )
        with self.assertRaises(FileExistsError):
            execute_plan(
                self.output, self.manifest, resume=False,
                evaluator=evaluator, episode_limit=1,
            )

    def test_resume_rejects_changed_manifest(self):
        def evaluator(candidate, scenario, seed, horizon):
            return fake_row(candidate["candidate_id"], scenario, seed)

        execute_plan(
            self.output, self.manifest, resume=False,
            evaluator=evaluator, episode_limit=1,
        )
        changed = json.loads(json.dumps(self.manifest))
        changed["horizon_days"] = 99
        with self.assertRaises(ValueError):
            execute_plan(self.output, changed, resume=True, evaluator=evaluator)

    def test_manifest_enforces_hard_time_limit(self):
        with self.assertRaises(ValueError):
            make_manifest(
                phase="development", candidates=self.manifest["candidate_plan"],
                scenarios=("one",), seeds=(1,), horizon_days=168,
                search_seed=9, max_seconds=DEFAULT_MAX_SECONDS + 1,
                top_k=20, seed_audit={},
            )

    def test_keyboard_interrupt_is_checkpointed_and_resumable(self):
        def interrupted(candidate, scenario, seed, horizon):
            raise KeyboardInterrupt

        first = execute_plan(
            self.output, self.manifest, resume=False, evaluator=interrupted
        )
        self.assertEqual(first["status"], "interrupted_by_user")
        self.assertEqual(first["completed_episode_count"], 0)

        def evaluator(candidate, scenario, seed, horizon):
            return fake_row(candidate["candidate_id"], scenario, seed)

        second = execute_plan(
            self.output, self.manifest, resume=True, evaluator=evaluator
        )
        self.assertEqual(second["status"], "complete")
        self.assertEqual(second["completed_episode_count"], 8)

    def test_time_limit_stops_before_new_episode(self):
        limited = json.loads(json.dumps(self.manifest))
        limited["time_limit_seconds"] = 1e-12
        calls = []

        def evaluator(candidate, scenario, seed, horizon):
            calls.append(1)
            return fake_row(candidate["candidate_id"], scenario, seed)

        checkpoint = execute_plan(
            self.output, limited, resume=False, evaluator=evaluator
        )
        self.assertEqual(checkpoint["status"], "time_limit")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
