import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import unittest
import uuid
from unittest import mock

from strategies.heuristic.extended_policy import ExtendedHeuristicParameters
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.v2c_optimization import (
    _write_leaderboard_nonfatal,
    execute_plan,
    generate_candidate_plan,
    make_manifest,
    write_v2c_json_atomic,
)
from strategies.heuristic.v2c_policy import V2CHydrationParameters


HERE = Path(__file__).resolve().parent


def fake_episode(candidate, scenario, seed, horizon):
    candidate_id = candidate["candidate_id"]
    return {
        "episode_id": f"{candidate_id}|{scenario}|{seed}",
        "candidate_id": candidate_id,
        "scenario": scenario,
        "seed": seed,
        "horizon_days": horizon,
        "survival_days": horizon,
        "censored": True,
        "first_death_cause": "",
        "dwarf_days_alive": 98,
        "food_unmet_dwarf_days": 0,
        "hydration_unmet_dwarf_days": 0,
        "food_unmet_rate": 0.0,
        "hydration_unmet_rate": 0.0,
        "food_produced": 1,
        "drinks_produced": 1,
        "plants_harvested": 1,
        "plants_brewed": 0,
        "wood_gathered": 0,
        "barrels_made": 0,
        "material_spent": {},
        "investments_completed": {},
        "jobs_completed": {},
        "actions_submitted": {"WAIT": horizon},
        "actions_rejected": 0,
        "blocked_orders_end": {},
        "blocked_orders_end_total": 0,
        "decisions": horizon,
        "wall_seconds": 0.001,
        "cpu_seconds": 0.001,
    }


class V2CAtomicWriteTests(unittest.TestCase):
    def setUp(self):
        results = HERE / "results"
        results.mkdir(exist_ok=True)
        self.root = results / ("atomic_write_test_" + uuid.uuid4().hex)
        self.root.mkdir()

    def tearDown(self):
        shutil.rmtree(self.root)

    def manifest(self):
        candidates = generate_candidate_plan(
            HeuristicParameters(),
            ExtendedHeuristicParameters(),
            V2CHydrationParameters(),
            max_configs=1,
            search_seed=1,
        )
        return make_manifest(
            phase="development",
            candidates=candidates,
            scenarios=("scenario",),
            seeds=(1009,),
            horizon_days=14,
            search_seed=1,
            max_seconds=60,
            top_k=20,
            seed_audit={"test": True},
        )

    def test_unique_temporary_and_progressive_retry_then_success(self):
        path = self.root / "leaderboard.json"
        real_replace = os.replace
        sources = []

        def flaky_replace(source, destination):
            sources.append(Path(source))
            if len(sources) < 3:
                raise PermissionError(13, "simulated Windows access denial")
            return real_replace(source, destination)

        with mock.patch(
            "strategies.heuristic.v2c_optimization.os.replace",
            side_effect=flaky_replace,
        ), mock.patch(
            "strategies.heuristic.v2c_optimization.time.sleep"
        ) as sleep:
            write_v2c_json_atomic(
                path, {"ok": True}, max_attempts=4,
                initial_delay_seconds=0.01,
            )

        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"ok": True})
        self.assertEqual(sleep.call_args_list, [mock.call(0.01), mock.call(0.02)])
        self.assertEqual(len(set(sources)), 1)
        self.assertNotEqual(sources[0].name, "leaderboard.json.tmp")
        self.assertIn("leaderboard.json", sources[0].name)
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_persistent_checkpoint_replace_failure_is_not_hidden(self):
        path = self.root / "checkpoint.json"
        with mock.patch(
            "strategies.heuristic.v2c_optimization.os.replace",
            side_effect=PermissionError(13, "persistent denial"),
        ) as replace, mock.patch(
            "strategies.heuristic.v2c_optimization.time.sleep"
        ):
            with self.assertRaises(PermissionError):
                write_v2c_json_atomic(
                    path, {"episode": 894}, max_attempts=3,
                    initial_delay_seconds=0,
                )
        self.assertEqual(replace.call_count, 3)
        self.assertFalse(path.exists())

    def test_leaderboard_failure_is_nonfatal_after_strict_checkpoint(self):
        output = self.root / "run"
        manifest = self.manifest()
        real_write = write_v2c_json_atomic

        def fail_only_leaderboard(path, value, **kwargs):
            if Path(path).name == "leaderboard.json":
                raise PermissionError(13, "leaderboard locked")
            return real_write(path, value, **kwargs)

        stderr = io.StringIO()
        with mock.patch(
            "strategies.heuristic.v2c_optimization.write_v2c_json_atomic",
            side_effect=fail_only_leaderboard,
        ), contextlib.redirect_stderr(stderr):
            checkpoint = execute_plan(
                output, manifest, resume=False, evaluator=fake_episode
            )

        self.assertEqual(checkpoint["status"], "complete")
        self.assertEqual(checkpoint["completed_episode_count"], 1)
        self.assertGreaterEqual(checkpoint["leaderboard_write_failures"], 1)
        saved = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["completed_episode_count"], 1)
        self.assertIn("leaderboard update failed", stderr.getvalue())
        summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["leaderboard_write_succeeded"])

    def test_resume_after_leaderboard_failure_does_not_repeat_episode(self):
        output = self.root / "resume"
        manifest = self.manifest()
        real_write = write_v2c_json_atomic
        first_calls = []

        def evaluator(candidate, scenario, seed, horizon):
            first_calls.append((candidate["candidate_id"], scenario, seed))
            return fake_episode(candidate, scenario, seed, horizon)

        def fail_only_leaderboard(path, value, **kwargs):
            if Path(path).name == "leaderboard.json":
                raise PermissionError(13, "leaderboard locked")
            return real_write(path, value, **kwargs)

        with mock.patch(
            "strategies.heuristic.v2c_optimization.write_v2c_json_atomic",
            side_effect=fail_only_leaderboard,
        ), contextlib.redirect_stderr(io.StringIO()):
            execute_plan(output, manifest, resume=False, evaluator=evaluator)

        resumed_calls = []

        def resumed_evaluator(candidate, scenario, seed, horizon):
            resumed_calls.append((candidate["candidate_id"], scenario, seed))
            return fake_episode(candidate, scenario, seed, horizon)

        checkpoint = execute_plan(
            output, manifest, resume=True, evaluator=resumed_evaluator
        )
        self.assertEqual(len(first_calls), 1)
        self.assertEqual(resumed_calls, [])
        self.assertEqual(checkpoint["completed_episode_count"], 1)
        self.assertTrue((output / "leaderboard.json").exists())

    def test_checkpoint_failure_during_leaderboard_recovery_propagates(self):
        checkpoint = {}
        calls = []

        def fail_both(path, value, **kwargs):
            calls.append(Path(path).name)
            raise PermissionError(13, "locked")

        with mock.patch(
            "strategies.heuristic.v2c_optimization.write_v2c_json_atomic",
            side_effect=fail_both,
        ), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(PermissionError):
                _write_leaderboard_nonfatal(
                    self.root / "leaderboard.json",
                    {"top": []},
                    self.root / "checkpoint.json",
                    checkpoint,
                )
        self.assertEqual(calls, ["leaderboard.json", "checkpoint.json"])


if __name__ == "__main__":
    unittest.main()
