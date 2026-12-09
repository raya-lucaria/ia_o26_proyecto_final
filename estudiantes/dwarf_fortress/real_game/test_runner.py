"""Offline contract and safety regression checks; never launch the game."""
import unittest

from real_game.runner import (
    START, END, normalized_actions, parse_json, extended_observation,
    baseline_deaths, elapsed_game_ticks, IMPLEMENTED, DFHack, run, _write_trial,
)


def sample():
    return {
        "year": 5, "year_tick": 1200,
        "citizens": [{"id": 90, "alive": True}, {"id": 91, "alive": True}],
        "unit_status": [{"id": 90, "alive": True}, {"id": 91, "alive": False}],
        "items": [
            {"type": "PLANT", "units": 10, "forbidden": False, "in_job": False,
             "rotten": False, "contained_stacks": 0},
            {"type": "WOOD", "units": 3, "forbidden": True, "in_job": False,
             "rotten": False, "contained_stacks": 0},
            {"type": "DRINK", "units": 40, "forbidden": False, "in_job": False,
             "rotten": False, "contained_stacks": 0},
            {"type": "BARREL", "units": 1, "forbidden": False, "in_job": False,
             "rotten": False, "contained_stacks": 0},
        ],
        "orders": [{"job": "CustomReaction", "reaction": "BREW_DRINK_FROM_PLANT",
                    "amount_left": 2}],
    }


class SafetyTests(unittest.TestCase):
    def test_elapsed_game_ticks_across_year_boundary(self):
        self.assertEqual(elapsed_game_ticks(5, 403100, 6, 1100), 1200)
        self.assertNotEqual(elapsed_game_ticks(5, 403100, 6, 1101), 1200)

    def test_multiline_json_and_noisy_terminal(self):
        actual = parse_json("noise\n" + START + "\n{\n \"save\":\"test1\", \"paused\":true\n}\n"
                            + END + "\n")
        self.assertEqual(actual["save"], "test1")

    def test_errors_even_if_exit_zero(self):
        with self.assertRaises(RuntimeError):
            parse_json("stack traceback:\n" + START + "{}" + END)
        with self.assertRaises(ValueError):
            parse_json(START + "{} []" + END)

    def test_no_action_substitution(self):
        actions = [{"type": "BREW", "quantity": 2},
                   {"type": "GATHER_FOOD", "quantity": 1}]
        self.assertEqual(normalized_actions(actions), actions)
        self.assertNotIn("GATHER_FOOD", IMPLEMENTED)

    def test_reject_bad_action(self):
        for a in ({"type": "HACK"}, {"type": "WAIT", "quantity": 3},
                  {"type": "BREW", "quantity": True},
                  {"type": "BREW", "quantity": 31},
                  {"type": "BREW", "quantity": 1, "spawn_items": True}):
            with self.subTest(action=a), self.assertRaises(ValueError):
                normalized_actions(a)

    def test_reject_large_burst(self):
        with self.assertRaises(ValueError):
            normalized_actions([{"type": "BREW", "quantity": 1}] * 7)

    def test_no_partial_burst_execution(self):
        fake = object.__new__(DFHack)
        calls = []
        fake.submit = lambda a, expected: calls.append(a)
        with self.assertRaises(NotImplementedError):
            fake.submit_batch([{"type": "BREW", "quantity": 1},
                               {"type": "GATHER_FOOD", "quantity": 1}], "test1")
        self.assertEqual(calls, [])

    def test_trial_journal_persists_uncertain_submission_without_overwriting(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "trial.json"
            trial = {"status": "in_progress", "results": []}
            _write_trial(log, trial)
            trial["results"].append({"status": "submitting_unconfirmed"})
            _write_trial(log, trial)
            self.assertEqual(
                __import__("json").loads(log.read_text(encoding="utf-8")),
                trial,
            )
            self.assertFalse(log.with_suffix(".json.tmp").exists())

    def test_existing_trial_output_is_rejected_before_connecting_to_game(self):
        import tempfile
        from pathlib import Path
        from argparse import Namespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "already_saved.json"
            log.write_text('{"results":[]}', encoding="utf-8")
            args = Namespace(steps=1, advance_ticks=0, execute=False,
                             policy="heuristic", out=str(log), df_root="unused")
            with patch("real_game.runner.DFHack") as game:
                with self.assertRaises(FileExistsError):
                    run(args)
                game.assert_not_called()
            self.assertEqual(log.read_text(encoding="utf-8"), '{"results":[]}')

    def test_168_steps_require_overnight_flag(self):
        from argparse import Namespace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        with TemporaryDirectory() as directory:
            args = Namespace(steps=168, overnight=False, advance_ticks=2400, execute=False,
                             allow_mutation=False, authorized_copy=False, expected_save=None,
                             policy="ga_multi", allow_approximation=True,
                             df_root="unused",
                             out=str(Path(directory) / "trial.json"))
            with self.assertRaisesRegex(ValueError, "1..12"):
                run(args)

            args.overnight = True
            args.execute = True
            args.allow_mutation = True
            args.authorized_copy = True
            args.expected_save = "test2"
            with patch("real_game.runner.DFHack") as game:
                with self.assertRaisesRegex(RuntimeError, "Fortress must be paused"):
                    run(args)
                game.assert_called_once()

    def test_mutation_requires_explicit_authorization(self):
        from argparse import Namespace
        args = Namespace(steps=1, advance_ticks=0, execute=True,
                         allow_mutation=False, authorized_copy=False,
                         expected_save="test1", policy="heuristic")
        with self.assertRaises(RuntimeError):
            run(args)

    def test_projection_declares_missing_information(self):
        obs = extended_observation(sample(), {"still": 1, "carpenter": 2, "farm_tiles": 4},
                                   baseline_clock=5 * 403200)
        self.assertEqual(obs["inventory"]["PLANT"]["available"], 10)
        self.assertEqual(obs["inventory"]["WOOD"]["available"], 0)
        self.assertEqual(obs["storage"]["drink_units_accessible"], 40)
        self.assertEqual(obs["production"]["queued"]["BREW"], 2)
        self.assertEqual(obs["infrastructure"]["completed"]["FARM_TILES"], 4)
        self.assertTrue(obs["_approximation_warnings"])

    def test_multiscenario_preview_uses_adapter_and_records_constraints(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from real_game.runner import main

        team = Path(__file__).resolve().parents[1]
        fixture = team / "ga" / "real" / "captura_ejemplo.json"
        capture = json.loads(fixture.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory, patch("real_game.runner.DFHack") as dfhack:
            client = dfhack.return_value
            client.status.return_value = {
                "save": "trial", "paused": True,
                "year": capture["year"], "tick": capture["year_tick"],
            }
            client.snapshot.return_value = capture
            client.facilities.return_value = {}
            client.jobs.return_value = {"jobs": [], "truncated": False}
            client.ga_details.return_value = {
                "libres": 7, "adultos": 7, "trabajos_truncados": False,
            }
            out = Path(directory) / "preview.json"
            main(["--policy", "ga_multi", "--allow-approximation", "--df-root", "unused",
                  "--out", str(out)])
            result, = json.loads(out.read_text(encoding="utf-8"))["results"]
            self.assertEqual(result["model_type"], "multiscenario_evolved_genome_real_adapter")
            self.assertTrue(result["observation"]["real"]["completo"])
            self.assertTrue(result["policy_constraints"])
            self.assertIn("BUILD_STILL", result["unsupported"])
            self.assertEqual(result["before_ga_details"]["adultos"], 7)
            self.assertFalse(out.with_suffix(".adapter.json").exists())
            client.submit_batch.assert_not_called()

    def test_death_vs_missing_is_distinct(self):
        result = baseline_deaths([90, 91, 92], sample())
        self.assertEqual(result["confirmed_dead"], [91])
        self.assertEqual(result["missing_unverified"], [92])


if __name__ == "__main__":
    unittest.main()
