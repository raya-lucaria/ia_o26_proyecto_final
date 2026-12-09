"""Operator-approved DFHack designations for extended genetic-agent actions.

These are real DFHack operations, NOT simulated production. A designation
means the game was asked to do work, never that workers completed it.
Only use with a disposable saved fortress and an operator-inspected site plan.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

GATHER = {"GATHER_FOOD": "edible_shrubs", "GATHER_WOOD": "trees"}
BUILD = {
    "MINE_STONE": "dig",
    "EXPAND_FARM": "build",
    "BUILD_STILL": "build",
    "BUILD_CARPENTER": "build",
    "BUILD_STORAGE": "place",
}
ACTIONS = frozenset(GATHER) | frozenset(BUILD)
BLUEPRINT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.csv\Z")


def _write_atomic(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


class SiteActions:
    """Allowlisted actions, exact save binding, dry-runs, and durable slot ledger.

    Each quickfort cursor is a *preapproved* coordinate in a disposable save.
    Cursors are reserved *before* mutation, so an interrupted run cannot
    accidentally reapply a prior blueprint. On restore, use a NEW ledger file.
    """

    def __init__(self, path, expected_save, df_root, ledger_path):
        self.path = Path(path).resolve()
        self.root = Path(df_root).resolve()
        self.ledger_path = Path(ledger_path).resolve()
        raw = self.path.read_bytes()
        self.plan_sha = hashlib.sha256(raw).hexdigest()
        self.data = json.loads(raw.decode("utf-8"))
        if not isinstance(self.data, dict) or self.data.get("expected_save") != expected_save:
            raise ValueError("Site plan must name the explicitly authorized save")
        acts = self.data.get("actions")
        if not isinstance(acts, dict) or set(acts) - ACTIONS:
            raise ValueError("Site plan has missing, unknown, or unsafe actions")
        self.actions = acts
        self._validate()
        if self.ledger_path.exists():
            self.ledger = json.loads(self.ledger_path.read_text(encoding="utf-8"))
            if self.ledger.get("plan_sha256") != self.plan_sha or self.ledger.get("save") != expected_save:
                raise RuntimeError("Ledger belongs to a different site plan or game save")
        else:
            self.ledger = {"plan_sha256": self.plan_sha, "save": expected_save,
                           "next_cursor": {}}

    def _validate(self):
        for kind, recipe in self.actions.items():
            if not isinstance(recipe, dict):
                raise ValueError("Invalid site action recipe: " + kind)
            if kind in GATHER:
                if recipe != {"designate": GATHER[kind]}:
                    raise ValueError("Gathering recipe must explicitly name the permitted type")
                continue
            name = recipe.get("blueprint")
            positions = recipe.get("positions")
            if (not isinstance(name, str) or not BLUEPRINT.fullmatch(name)
                    or not isinstance(positions, list) or not positions):
                raise ValueError("Quickfort action needs a safe .csv blueprint and positions: " + kind)
            if any(not isinstance(x, list) or len(x) != 3
                   or any(type(v) is not int or v < 0 for v in x) for x in positions):
                raise ValueError("Invalid Quickfort cursor coordinates")
            if len({tuple(x) for x in positions}) != len(positions):
                raise ValueError("Duplicate Quickfort coordinates")
            blueprint_path = self.root / "dfhack-config" / "blueprints" / name
            if not blueprint_path.is_file():
                raise FileNotFoundError("Operator-approved blueprint missing: " + str(blueprint_path))
            head = blueprint_path.read_text(encoding="utf-8-sig").splitlines()[0].split(",")[0].strip().lower()
            if not head.startswith("#" + BUILD[kind]):
                raise ValueError(kind + " blueprint must use #" + BUILD[kind])

    def supported(self, kind, quantity):
        if kind not in self.actions or type(quantity) is not int or not 1 <= quantity <= 30:
            return False
        if kind in GATHER:
            return True
        next_index = self.ledger["next_cursor"].get(kind, 0)
        return next_index + quantity <= len(self.actions[kind]["positions"])

    def execute(self, cli, action, expected_save):
        kind, qty = action["type"], action["quantity"]
        if not self.supported(kind, qty):
            raise NotImplementedError("No approved real-game site action/slots for " + kind)
        cli.require_paused_copy(expected_save)
        if kind in GATHER:
            # In getplants, -n limits EACH species, not the total number of jobs.
            # This is a documented approximation, not a 1:1 translation.
            args = (["getplants", "--edible", "-a", "-n", str(qty)]
                    if kind == "GATHER_FOOD" else
                    ["getplants", "-t", "-a", "-n", str(qty)])
            preview = cli.call(*args, "--dry-run")
            cli.require_paused_copy(expected_save)
            output = cli.call(*args)
            return {"requested": action, "accepted": True, "submitted": True, "completed": False,
                    "execution": "getplants_designation", "semantics": "per_species_limit_not_job_count",
                    "preview": preview[-500:], "command_output": output[-500:]}
        recipe = self.actions[kind]
        start = self.ledger["next_cursor"].get(kind, 0)
        positions = recipe["positions"][start:start + qty]
        name = recipe["blueprint"]
        for xyz in positions:
            cli.call("quickfort", "run", name, "--cursor",
                     ",".join(map(str, xyz)), "--dry-run")
        cli.require_paused_copy(expected_save)
        # Reserve BEFORE mutation: a crash is at worst an unused slot, not
        # an uncontrolled duplicate designation.
        self.ledger["next_cursor"][kind] = start + qty
        _write_atomic(self.ledger_path, self.ledger)
        for xyz in positions:
            cli.require_paused_copy(expected_save)
            cli.call("quickfort", "run", name, "--cursor", ",".join(map(str, xyz)))
        return {"requested": action, "accepted": True, "submitted": True, "completed": False,
                "execution": "quickfort_designation", "blueprint": name,
                "positions": positions, "semantics": "designations_not_completed_jobs"}
