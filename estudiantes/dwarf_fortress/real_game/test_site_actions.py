"""Offline-only coverage of operator-approved designation actions."""
import json
from pathlib import Path
import tempfile
import unittest

from real_game.site_actions import SiteActions
from real_game.runner import real_supported_actions


class FakeCLI:
    def __init__(self):
        self.calls = []
        self.checked = []
    def require_paused_copy(self, save):
        self.checked.append(save)
    def call(self, *args, **kwargs):
        self.calls.append(args)
        return "dry-run / designated"


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        folder = self.root / "dfhack-config" / "blueprints"
        folder.mkdir(parents=True)
        (folder / "farm_one.csv").write_text("#build\n", encoding="utf-8")
        (folder / "mine_one.csv").write_text("#dig\n", encoding="utf-8")
        self.plan = self.root / "plan.json"
        self.ledger = self.root / "cursor_ledger.json"
        self.data = {
            "expected_save": "test1",
            "actions": {
                "GATHER_FOOD": {"designate": "edible_shrubs"},
                "GATHER_WOOD": {"designate": "trees"},
                "EXPAND_FARM": {"blueprint": "farm_one.csv",
                                "positions": [[15, 25, 3], [18, 25, 3]]},
                "MINE_STONE": {"blueprint": "mine_one.csv",
                               "positions": [[45, 25, 3]]}
            }}
        self.plan.write_text(json.dumps(self.data), encoding="utf-8")

    def load(self):
        return SiteActions(self.plan, "test1", self.root, self.ledger)

    def test_ga_gather_designations_are_explicitly_approximate(self):
        executor = self.load()
        cli = FakeCLI()
        result = executor.execute(cli, {"type": "GATHER_FOOD", "quantity": 2}, "test1")
        self.assertEqual(cli.calls[0], ("getplants", "--edible", "-a", "-n", "2", "--dry-run"))
        self.assertEqual(cli.calls[1], ("getplants", "--edible", "-a", "-n", "2"))
        self.assertFalse(result["completed"])
        self.assertIn("per_species", result["semantics"])

    def test_blueprint_requires_dry_run_and_ledger_prevents_duplicates(self):
        executor = self.load()
        cli = FakeCLI()
        executor.execute(cli, {"type": "EXPAND_FARM", "quantity": 1}, "test1")
        self.assertEqual(cli.calls[0][-1], "--dry-run")
        self.assertEqual(cli.calls[-1][-2:], ("--cursor", "15,25,3"))
        self.assertEqual(json.loads(self.ledger.read_text())["next_cursor"]["EXPAND_FARM"], 1)
        next_run = self.load()
        self.assertTrue(next_run.supported("EXPAND_FARM", 1))
        next_run.execute(FakeCLI(), {"type": "EXPAND_FARM", "quantity": 1}, "test1")
        self.assertFalse(self.load().supported("EXPAND_FARM", 1))

    def test_refuses_wrong_save_unknown_action_missing_slots_and_changed_plan(self):
        with self.assertRaises(ValueError):
            SiteActions(self.plan, "master", self.root, self.ledger)
        executor = self.load()
        self.assertFalse(executor.supported("MAGIC", 1))
        self.assertFalse(executor.supported("EXPAND_FARM", 3))
        executor.execute(FakeCLI(), {"type": "EXPAND_FARM", "quantity": 1}, "test1")
        self.data["actions"]["EXPAND_FARM"]["positions"][0] = [13, 25, 3]
        self.plan.write_text(json.dumps(self.data), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            self.load()

    def test_rejects_blueprint_wrong_mode(self):
        self.data["actions"]["EXPAND_FARM"]["blueprint"] = "mine_one.csv"
        self.plan.write_text(json.dumps(self.data), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.load()

    def test_real_workshops_not_synthesized(self):
        obs = {"supported_actions": {"WAIT": True, "BREW": False, "MAKE_BARREL": False}}
        self.assertFalse(real_supported_actions(obs, {"still": 0, "carpenter": 0})["supported_actions"]["BREW"])
        self.assertTrue(real_supported_actions(obs, {"still": 1, "carpenter": 1})["supported_actions"]["MAKE_BARREL"])


if __name__ == "__main__":
    unittest.main()
