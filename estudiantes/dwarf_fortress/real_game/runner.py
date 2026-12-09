"""Supervised real Dwarf Fortress policy trials.

The executable uses genuine DFHack, not dwarf_sim.step(). It intentionally fails
closed for game actions that have not been implemented and verified. Its
GA Multi path has been exercised on Silvia; see real_game/evidence for the
recorded live observations and the limits of those results.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

TEAM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEAM))
sys.path.insert(0, str(TEAM / "simulator"))
from dwarf_sim.real_probe import probe_game  # noqa: E402
from dwarf_sim.portable import from_real_snapshot  # noqa: E402
from real_game.site_actions import SiteActions  # noqa: E402
from ga.real.agente_ga_real import (  # noqa: E402
    AdaptadorReal, AgenteGAReal, DECISION_DAYS, LUA_EXTRA,
)

TICKS_PER_DAY = 1200
TICKS_PER_YEAR = 403200
# Only these workorders have historical production evidence in the repository.
IMPLEMENTED = frozenset(("WAIT", "BREW", "MAKE_BARREL"))
POLICY_DAYS = {"heuristic": 1, "policy_value": 7, "mcts": 7, "ga": 1,
               "ga_multi": DECISION_DAYS}
START = "DF_REAL_BEGIN"
END = "DF_REAL_END"
_VERBOSE = False
_COLORS = {"purple": "\033[95m", "cyan": "\033[96m", "green": "\033[92m",
           "yellow": "\033[93m", "red": "\033[91m", "reset": "\033[0m"}


def demo(message, color="cyan"):
    if not _VERBOSE:
        return
    enabled = sys.stdout.isatty() and os.environ.get("TERM") != "dumb"
    prefix = _COLORS[color] if enabled else ""
    suffix = _COLORS["reset"] if enabled else ""
    print(f"{prefix}{message}{suffix}", flush=True)


@contextmanager
def demo_command(label, command):
    demo(f"DFHack → {label}: {' '.join(map(str, command))}", "cyan")
    try:
        yield
    except Exception as exc:
        demo(f"DFHack error: {exc}", "red")
        raise
STATUS_LUA = (
    'local s={world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded(),'
    'fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState()};'
    'if s.world and s.map and s.fort then '
    's.save=df.global.world.cur_savegame.save_dir;'
    's.year=df.global.cur_year;s.tick=df.global.cur_year_tick;'
    's.citizens=#dfhack.units.getCitizens() end;'
    'print[[' + START + ']];print(require[[json]].encode(s));print[[' + END + ']]'
)
FACILITIES_LUA = (
    'local s={still=0,carpenter=0,farm_tiles=0};'
    'for _,b in ipairs(df.global.world.buildings.all) do '
    'if b:getBuildStage()==b:getMaxBuildStage() then '
    'local k=tostring(df.building_type[b:getType()]);'
    'if k==[[Workshop]] then local w=tostring(df.workshop_type[b.type]);'
    'if w==[[Still]] then s.still=s.still+1 end;'
    'if w==[[Carpenters]] then s.carpenter=s.carpenter+1 end '
    'elseif k==[[FarmPlot]] then '
    's.farm_tiles=s.farm_tiles+(b.x2-b.x1+1)*(b.y2-b.y1+1) end '
    'end end;'
    'print[[' + START + ']];print(require[[json]].encode(s));print[[' + END + ']]'
)
JOBS_LUA = (
    'local jobs={};local node=df.global.world.jobs.list;local seen=0;'
    'while node and seen<500 do '
    'if node.item then local j=node.item;'
    'table.insert(jobs,{id=j.id,job=tostring(df.job_type[j.job_type])}) end;'
    'node=node.next;seen=seen+1 end;'
    'print[[' + START + ']];print(require[[json]].encode({jobs=jobs,truncated=node~=nil}));'
    'print[[' + END + ']]'
)


def parse_json(out: str, err: str = "", rc: int = 0) -> dict:
    if rc != 0 or "stack traceback:" in out + err or "(lua command):" in out + err:
        raise RuntimeError("DFHack command failed: " + (out + err)[-800:])
    i = out.find(START)
    j = out.find(END, i + len(START)) if i >= 0 else -1
    if i < 0 or j < 0:
        raise ValueError("Expected marked DFHack JSON object")
    raw = out[i + len(START):j].strip()
    obj, end = json.JSONDecoder().raw_decode(raw)
    if not isinstance(obj, dict) or raw[end:].strip():
        raise ValueError("Unexpected DFHack JSON payload")
    return obj


class DFHack:
    def __init__(self, root: str):
        self.root = Path(root).expanduser().resolve()
        self.exe = self.root / "hack" / "dfhack-run.exe"
        if not self.exe.is_file():
            raise FileNotFoundError(self.exe)

    def call(self, *args, timeout=30):
        command = [str(self.exe), *map(str, args)]
        with demo_command("request", command):
            p = subprocess.run(command, cwd=self.root, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout)
        demo(f"DFHack response (exit {p.returncode}): {(p.stdout + p.stderr).strip()}", "cyan")
        if p.returncode or "stack traceback:" in (p.stdout + p.stderr) or "(lua command):" in (p.stdout + p.stderr):
            raise RuntimeError("DFHack returned an error: " + (p.stdout + p.stderr)[-800:])
        return p.stdout

    def status(self):
        # A fresh status is checked before EVERY mutation, not just at startup.
        p = subprocess.run([str(self.exe), "lua", STATUS_LUA], cwd=self.root,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=30)
        state = parse_json(p.stdout, p.stderr, p.returncode)
        if not all(state.get(k) is True for k in ("world", "map", "fort")):
            raise RuntimeError("A loaded Fortress Mode game is required")
        if type(state.get("save")) is not str or not state["save"]:
            raise RuntimeError("No verified save identity")
        return state

    def snapshot(self):
        snap = probe_game(self.root, timeout=30)
        if not snap["world"] or not snap["map"] or not snap["fort"]:
            raise RuntimeError("Game not ready")
        snap["source"] = "real_dfhack_read_only"
        return snap

    def facilities(self):
        p = subprocess.run([str(self.exe), "lua", FACILITIES_LUA],
                           cwd=self.root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
        return parse_json(p.stdout, p.stderr, p.returncode)

    def jobs(self):
        p = subprocess.run([str(self.exe), "lua", JOBS_LUA],
                           cwd=self.root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
        return parse_json(p.stdout, p.stderr, p.returncode)

    def ga_details(self):
        return parse_json(self.call("lua", LUA_EXTRA))

    def require_paused_copy(self, expected_save):
        x = self.status()
        if x.get("save") != expected_save or x.get("paused") is not True:
            raise RuntimeError("Wrong save or fortress is not paused")
        return x

    def submit(self, action, expected_save, site_actions=None):
        self.require_paused_copy(expected_save)
        action = normalized_actions(action)
        if len(action) != 1:
            raise ValueError("Use submit_batch for a policy burst")
        a = action[0]
        typ, qty = a["type"], a["quantity"]
        if typ == "WAIT":
            return {"requested": a, "accepted": True, "submitted": False, "reason": "WAIT"}
        if typ not in IMPLEMENTED:
            if site_actions is None:
                raise NotImplementedError("Real action not configured: " + typ)
            return site_actions.execute(self, a, expected_save)
        if typ == "BREW":
            # Verified reaction identifier from team's local DFHack evidence.
            self.call("lua", 'dfhack.run_script("workorder","CustomReaction","BREW_DRINK_FROM_PLANT",' + str(qty) + ')')
        elif typ == "MAKE_BARREL":
            self.call("lua", 'dfhack.run_script("workorder","MakeBarrel",' + str(qty) + ')')
        else:
            raise ValueError("Unsupported real command: " + typ)
        # Successful invocation means command submitted, NOT that the job started or finished.
        return {"requested": a, "accepted": True, "submitted": True, "completed": False,
                "reason": "workorder_invoked_not_job_completed"}

    def submit_batch(self, actions, expected_save, site_actions=None):
        xs = normalized_actions(actions)
        counts = {}
        for a in xs:
            counts[a["type"]] = counts.get(a["type"], 0) + a["quantity"]
        unsupported = sorted({kind for kind, qty in counts.items()
            if kind not in IMPLEMENTED and
            (site_actions is None or not site_actions.supported(kind, qty))})
        if unsupported:
            raise NotImplementedError("Real actions not implemented: " + ", ".join(unsupported))
        # Prevalidate entire burst before executing any action; no silent dropping.
        if len(xs) > 6:
            raise ValueError("Max six actions per decision")
        result = []
        for a in xs:
            result.append(self.submit(a, expected_save, site_actions=site_actions))
        return result

    def advance(self, expected_save, ticks, wall_seconds):
        if ticks == 0:
            return None
        if not 1 <= ticks <= 10000 or not 5 <= wall_seconds <= 600:
            raise ValueError("Time advancement exceeds watchdog bounds")
        self.require_paused_copy(expected_save)
        script = TEAM / "diagnostics" / "advance.ps1"
        if not script.is_file():
            raise FileNotFoundError(script)
        # Keep the native policy interval intact while limiting each real-game
        # watchdog invocation to the verified Hermy chunk size. A seven-day
        # policy interval is therefore seven independently verified chunks,
        # not one long unpause.
        chunk_limit = TICKS_PER_DAY
        remaining = ticks
        outputs = []
        try:
            while remaining:
                chunk = min(chunk_limit, remaining)
                print(f"  Tick checkpoint {ticks - remaining}/{ticks}", flush=True)
                demo(f"Watchdog started for {chunk} ticks, wall limit {wall_seconds}s", "yellow")
                p = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                     "-File", str(script), "-Ticks", str(chunk),
                     "-WallTimeoutSeconds", str(wall_seconds),
                     "-DfRoot", str(self.root), "-ExpectedSave", expected_save],
                    cwd=self.root, capture_output=True, text=True, timeout=wall_seconds + 40,
                    encoding="utf-8", errors="replace")
                demo(f"Watchdog response (exit {p.returncode}): {p.stdout.strip()} "
                     f"{p.stderr.strip()}", "cyan" if p.returncode == 0 else "red")
                if p.returncode:
                    raise RuntimeError("Bounded advancement failed: " + (p.stdout + p.stderr)[-800:])
                outputs.append(p.stdout.strip())
                remaining -= chunk
            return "\n".join(outputs)
        finally:
            # Failure to verify the pause is an explicit unsafe abort. Never
            # silently continue if the game may still be running.
            x = self.status()
            if x["save"] != expected_save:
                raise RuntimeError("Save switched during bounded advancement")
            self.call("lua", "df.global.pause_state=true", timeout=10)
            time.sleep(0.5)
            if not self.status()["paused"]:
                raise RuntimeError("Unable to verify game pause after advancement")


def normalized_actions(actions):
    xs = actions if isinstance(actions, list) else [actions]
    if not isinstance(xs, list) or not xs or len(xs) > 6:
        raise ValueError("Policy must produce between 1 and 6 actions")
    out = []
    for a in xs:
        if not isinstance(a, dict) or set(a) - {"type", "quantity"}:
            raise ValueError("Invalid policy action format")
        kind = a.get("type")
        qty = a.get("quantity", 1)
        if kind not in ("WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD",
                        "GATHER_WOOD", "MINE_STONE", "EXPAND_FARM",
                        "BUILD_STILL", "BUILD_CARPENTER", "BUILD_STORAGE"):
            raise ValueError("Unknown action " + str(kind))
        if type(qty) is not int or not 1 <= qty <= 30 or (kind == "WAIT" and qty != 1):
            raise ValueError("Invalid action quantity")
        out.append({"type": kind, "quantity": qty})
    return out


def extended_observation(snapshot, facilities, baseline_clock):
    """Best-effort GA projection. NOT equivalent to simulator's complete observation.

    Caller must explicitly opt into approximate inputs. No hidden needs, path
    access or farm status is inferred as verified fact.
    """
    usable = {}
    for item in snapshot.get("items", []):
        if not any(item.get(f) for f in ("forbidden", "rotten", "in_job")):
            k = item["type"]
            usable[k] = usable.get(k, 0) + item["units"]
    def amount(k):
        return usable.get(k, 0)
    # In real DF, generic FOOD is not a single item type; this is an estimate.
    food_types = ("FOOD", "MEAT", "FISH", "EGG", "CHEESE", "PREPARED_FOOD")
    inv = {k: {"available": sum(amount(t) for t in food_types) if k == "FOOD" else amount(k)}
           for k in ("FOOD", "PLANT", "SEEDS", "WOOD", "STONE")}
    barrels = [i for i in snapshot["items"] if i["type"] == "BARREL"]
    empty = sum(1 for b in barrels if b.get("contained_stacks") == 0
                and not any(b.get(f) for f in ("forbidden", "rotten", "in_job")))
    drinks = amount("DRINK")
    orders = snapshot.get("orders", [])
    queued = {}
    for order in orders:
        s = (str(order.get("job", "")) + " " + str(order.get("reaction", ""))).upper()
        k = ("BREW" if "BREW_DRINK_FROM_PLANT" in s else
             "MAKE_BARREL" if "MAKEBARREL" in s.replace("_", "") else None)
        if k:
            queued[k] = queued.get(k, 0) + int(order.get("amount_left") or 0)
    now = snapshot["year"] * TICKS_PER_YEAR + snapshot["year_tick"]
    return {
        "time": {"day": max(0, (now - baseline_clock) // TICKS_PER_DAY)},
        "population": {"alive": sum(u["alive"] for u in snapshot["citizens"])},
        "inventory": inv,
        "storage": {"drink_units_accessible": drinks, "empty_available": empty,
                    "food_stockpile_capacity": 0,
                    "food_units_stored": inv["FOOD"]["available"] + inv["PLANT"]["available"]},
        "infrastructure": {"completed": {"STILL": facilities.get("still", 0),
                                          "CARPENTER": facilities.get("carpenter", 0),
                                          "FARM_TILES": facilities.get("farm_tiles", 0)},
                           "pending": {"FARM": 0, "STILL": 0, "CARPENTER": 0}},
        "production": {"queued": queued, "running": {}},
        "environment": {"difficulty": "normal", "soil_factor": 1,
                        "wood_factor": 1, "stone_factor": 1},
        "_approximation_warnings": [
            "Inventory accessibility is based on item flags, not pathing.",
            "Real food item types are incompletely classified.",
            "No observed active jobs, farm orders, or pending construction.",
            "Farming, land multipliers and game difficulty are provisional.",
            "Do not compare this GA projection to original full-state simulator results."],
    }


def surrogate_simulator(observation, *, decision_days=7):
    """Approximate one-step reconstructed world for MODEL-BASED MCTS only."""
    from dwarf_sim import SurvivalSimulator, make_config
    stocks = observation["inventory"]["by_type"] or {}
    def units(k):
        return max(0, int((stocks.get(k) or {}).get("unflagged_units") or 0))
    storage = observation["storage"]
    init = {"FOOD": units("FOOD"), "PLANT": units("PLANT"),
            "SEEDS": units("SEEDS"), "WOOD": units("WOOD"),
            "STONE": units("STONE"),
            "drinks": max(0, int(storage["drink_units_total"] or 0)),
            "barrels": max(0, int(storage["barrels_total"] or 0))}
    cfg = make_config("convenient", initial=init,
                      population=max(1, len(observation["population"]["current_citizen_ids"])),
                      years=0.25, decision_days=decision_days, seed=42,
                      record_events=False, record_actions=False,
                      record_daily=False, record_transitions=False)
    return SurvivalSimulator(cfg)


def select_policy(name, obs, snapshot, facilities, baseline_clock, checkpoint, mcts_sims,
                  approximate_inputs):
    if name == "heuristic":
        from strategies.heuristic.policy import AdaptiveScorePolicy
        file = TEAM / "strategies" / "heuristic" / "selected_parameters_v1.json"
        p = AdaptiveScorePolicy(json.loads(file.read_text(encoding="utf-8")))
        return p, obs, "original_portable"
    if name == "policy_value":
        from strategies.policy_value.policy import PolicyValuePolicy
        file = Path(checkpoint) if checkpoint else Path(os.environ.get("ARTEFACTOS", TEAM / "artifacts")) / "policy_value" / "model.pt"
        if not file.is_file():
            raise FileNotFoundError("Policy-value checkpoint missing: " + str(file))
        p = PolicyValuePolicy(file)
        return p, obs, "original_portable"
    if name == "ga":
        if not approximate_inputs:
            raise RuntimeError("GA requires --allow-approximation: real observations differ from training")
        from ga.agente_ga import AgenteGA
        return AgenteGA(), extended_observation(snapshot, facilities, baseline_clock), "approximate_extended"
    if name == "mcts":
        if not approximate_inputs:
            raise RuntimeError("MCTS requires --allow-approximation: no real simulator cloning")
        from strategies.mcts.policy import PureMCTSPolicy
        p = PureMCTSPolicy(environment=surrogate_simulator(obs),
                           simulations=mcts_sims, depth=3, seed=42)
        return p, obs, "model_based_mcts_not_oracle"
    raise ValueError(name)


def real_supported_actions(observation, facilities):
    """Do not advertise production when its real workshop is missing."""
    actions = observation["supported_actions"]
    actions["WAIT"] = True
    actions["BREW"] = int(facilities.get("still", 0)) > 0
    actions["MAKE_BARREL"] = int(facilities.get("carpenter", 0)) > 0
    return observation


def inventory_summary(snapshot):
    totals = {}
    for item in snapshot.get("items", []):
        k = item["type"]
        totals[k] = totals.get(k, 0) + item["units"]
    return {k: totals.get(k, 0) for k in ("FOOD", "PLANT", "SEEDS", "WOOD", "STONE", "DRINK", "BARREL")}


def baseline_deaths(original_ids, snapshot):
    current = {u["id"] for u in snapshot["citizens"]}
    statuses = {u["id"]: u["alive"] for u in snapshot.get("unit_status", [])}
    return {"confirmed_dead": sorted(i for i in original_ids if statuses.get(i) is False),
            "missing_unverified": sorted(i for i in original_ids
                                         if i not in current and statuses.get(i) is not False)}


def elapsed_game_ticks(before_year, before_tick, after_year, after_tick):
    return (after_year - before_year) * TICKS_PER_YEAR + after_tick - before_tick


def _write_trial(path, record):
    """Atomically checkpoint each result in case Windows or DFHack freezes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def run(args):
    max_steps = 168 if getattr(args, "overnight", False) else 12
    if args.steps < 1 or args.steps > max_steps:
        raise ValueError(f"1..{max_steps} steps per "
                         f"{'overnight' if getattr(args, 'overnight', False) else 'supervised'} invocation")
    if args.steps > 1 and args.advance_ticks != POLICY_DAYS[args.policy] * TICKS_PER_DAY:
        raise ValueError("Multiple steps must preserve the policy native decision cadence")
    if args.execute and (not args.allow_mutation or not args.authorized_copy or not args.expected_save):
        raise RuntimeError("Execution requires --allow-mutation --authorized-copy --expected-save")
    if args.policy == "ga_multi" and not args.allow_approximation:
        raise RuntimeError("GA requires --allow-approximation: real observations differ from training")
    if args.execute and args.policy in ("ga", "mcts") and not args.allow_approximation:
        raise RuntimeError("Refusing to execute an approximate policy without explicit consent")
    if args.execute and args.advance_ticks > 10000:
        raise RuntimeError("Requested advancement exceeds verified per-step script limit")
    if args.advance_ticks and not args.execute:
        raise ValueError("--advance-ticks requires --execute")
    path = Path(args.out)
    # Fail before any game mutation, not after submitting orders.
    if path.exists() or path.with_suffix(path.suffix + ".tmp").exists():
        raise FileExistsError("Use a new output path; previous evidence exists: " + str(path))
    cli = DFHack(args.df_root)
    status = cli.status()
    if status["paused"] is not True:
        raise RuntimeError("Fortress must be paused at start")
    if args.expected_save and status["save"] != args.expected_save:
        raise RuntimeError("Loaded save does not match --expected-save")
    site_actions = None
    if getattr(args, "site_plan", None):
        if not args.execute or not args.allow_approximation or not args.expected_save:
            raise RuntimeError("Site actions require --execute, --allow-approximation, and --expected-save")
        if not getattr(args, "site_ledger", None):
            raise RuntimeError("Supply --site-ledger to avoid repeating designations after a crash")
        site_actions = SiteActions(args.site_plan, args.expected_save, cli.root, args.site_ledger)
    snapshot = cli.snapshot()
    if not snapshot.get("world_folder"):
        raise RuntimeError("Real-game probe did not identify loaded world folder")
    baseline_world = snapshot["world_folder"]
    facilities = cli.facilities()
    baseline_clock = status["year"] * TICKS_PER_YEAR + status["tick"]
    original_ids = [u["id"] for u in snapshot["citizens"]]
    obs = real_supported_actions(from_real_snapshot(snapshot), facilities)
    adapter = None
    adapter_path = path.with_suffix(".adapter.json")
    if args.policy == "ga_multi":
        adapter_path = Path(args.ga_journal) if args.ga_journal else adapter_path
        if not args.ga_journal and (adapter_path.exists() or adapter_path.with_suffix(".json.tmp").exists()):
            raise FileExistsError("Use a new adapter journal path: " + str(adapter_path))
        adapter = AdaptadorReal(adapter_path, solo_lectura=not args.execute)
        def supports_action(kind, qty):
            return kind in IMPLEMENTED or (
                site_actions is not None and site_actions.supported(kind, qty))

        policy = AgenteGAReal(soporta=supports_action if args.execute else None)
        features = adapter.observar(snapshot, cli.ga_details())
        model_type = "multiscenario_evolved_genome_real_adapter"
    else:
        policy, features, model_type = select_policy(
            args.policy, obs, snapshot, facilities, baseline_clock,
            args.checkpoint, args.mcts_simulations, args.allow_approximation)
    if model_type == "original_portable":
        # Advertise only verified workshop availability. Do not mutate the
        # canonical read-only portable adapter module.
        features = real_supported_actions(features, facilities)
    policy.reset(features, {"decision_days": POLICY_DAYS[args.policy]})
    results = []
    unsafe = False
    record = {"schema": "real_game_trial_v1",
              "captured_at": datetime.now(timezone.utc).isoformat(),
              "source": "real_dwarf_fortress_dfhack", "experimental": True,
              "verified_real_survival": False, "policy": args.policy,
              "execute": args.execute, "save": status["save"],
              "world_folder": baseline_world,
              "df_version": snapshot.get("df_version"),
              "dfhack_version": snapshot.get("dfhack_version"),
              "requested_steps": args.steps, "ticks_per_decision": args.advance_ticks,
              "embark_selection": "manual_before_fortress_mode",
              "results": results, "unsafe_abort": False, "status": "in_progress"}
    _write_trial(path, record)
    print(f"{args.policy} | {status['save']} | {args.steps} decision(s) | {path}", flush=True)
    run_started = time.monotonic()
    try:
        for step in range(args.steps):
            pre = cli.status()
            if pre["save"] != status["save"] or not pre["paused"]:
                raise RuntimeError("Fortress changed or is unpaused")
            snapshot = cli.snapshot()
            if snapshot.get("world_folder") != baseline_world:
                raise RuntimeError("World changed during experiment")
            facilities = cli.facilities()
            obs = real_supported_actions(from_real_snapshot(snapshot), facilities)
            if adapter is not None:
                details = cli.ga_details()
                features = adapter.observar(snapshot, details)
            elif args.policy == "ga":
                features = extended_observation(snapshot, facilities, baseline_clock)
            else:
                features = obs
            if args.policy == "mcts":
                policy.environment = surrogate_simulator(obs)
            requested = normalized_actions(policy.act(features))
            pending_types = {}
            for act in requested:
                pending_types[act["type"]] = pending_types.get(act["type"], 0) + act["quantity"]
            unsupported = sorted({kind for kind, qty in pending_types.items()
                if kind not in IMPLEMENTED and
                (site_actions is None or not site_actions.supported(kind, qty))})
            entry = {"step": step, "save": pre["save"], "time": [pre["year"], pre["tick"]],
                     "world_folder": baseline_world, "observation": features,
                     "before_facilities": facilities,
                     "policy": args.policy, "model_type": model_type,
                     "requested": requested, "unsupported": unsupported,
                     "mode": "execute" if args.execute else "preview",
                     "baseline_ids": original_ids, "snapshot_deaths": baseline_deaths(original_ids, snapshot),
                     "before_orders": snapshot.get("orders"),
                     "before_jobs": cli.jobs(),
                     "before_inventory": inventory_summary(snapshot),
                     "status": "pending_submission" if args.execute else "preview_only"}
            results.append(entry)
            if adapter is not None:
                entry["policy_constraints"] = policy.bloqueos
                entry["before_ga_details"] = details
            _write_trial(path, record)
            actions_label = ", ".join(f"{a['type']} x{a['quantity']}" for a in requested)
            demo(f"Decision {step + 1}/{args.steps} | year {pre['year']} tick {pre['tick']} "
                 f"| elapsed game days {features.get('time', {}).get('day', 0)}", "purple")
            demo(f"Original dwarves alive: {len(original_ids) - len(entry['snapshot_deaths']['confirmed_dead'])}/"
                 f"{len(original_ids)}; resources {entry['before_inventory']}", "cyan")
            demo(f"Infrastructure completed {facilities}; pending {features.get('infrastructure', {}).get('pending', {})}", "cyan")
            if adapter is not None:
                demo(f"GA genome evaluation: fixed AgenteGAMulti genome; no numeric fitness score is computed", "purple")
                demo(f"GA selected: {actions_label}", "purple")
                for blocked in policy.bloqueos:
                    demo(f"Blocked {blocked['accion']}: {blocked['falta']}", "yellow")
                demo(f"Production orders {entry['before_orders']}; observed jobs "
                     f"{entry['before_ga_details'].get('trabajos', [])}", "cyan")
            print(f"[{step + 1}/{args.steps}] year {pre['year']} tick {pre['tick']} | "
                  f"{actions_label} | stock {entry['before_inventory']}", flush=True)
            if args.execute:
                if unsupported:
                    demo(f"Unsupported actions: {unsupported}", "yellow")
                    entry["status"] = "blocked_unsupported_action"
                    record["stop_reason"] = entry["status"]
                    _write_trial(path, record)
                    break
                entry["status"] = "submitting_unconfirmed"
                _write_trial(path, record)
                entry["submissions"] = cli.submit_batch(requested, args.expected_save,
                                                         site_actions=site_actions)
                demo(f"Action results: {json.dumps(entry['submissions'], ensure_ascii=False)}", "green")
                entry["status"] = "submitted_not_verified_completed"
                _write_trial(path, record)
                if adapter is not None:
                    adapter.registrar(entry["submissions"], features["time"]["day"])
                if args.advance_ticks:
                    print(f"  Advancing {args.advance_ticks} ticks", flush=True)
                    entry["status"] = "advancing_unconfirmed"
                    _write_trial(path, record)
                    entry["advance"] = cli.advance(args.expected_save, args.advance_ticks, args.wall_timeout)
                    entry["status"] = "advanced_snapshot_pending"
                    _write_trial(path, record)
                after = cli.snapshot()
                if after.get("world_folder") != baseline_world:
                    raise RuntimeError("World changed during time advancement")
                post = cli.status()
                if post["save"] != status["save"] or post["paused"] is not True:
                    raise RuntimeError("Fortress changed or is not paused after action")
                entry["after_time"] = [after["year"], after["year_tick"]]
                entry["advanced_ticks"] = elapsed_game_ticks(
                    pre["year"], pre["tick"], after["year"], after["year_tick"])
                entry["after_deaths"] = baseline_deaths(original_ids, after)
                entry["after_orders"] = after.get("orders")
                entry["after_jobs"] = cli.jobs()
                entry["after_inventory"] = inventory_summary(after)
                entry["verification_note"] = "Only workorder invocation verified; job start/completion unverified"
                after_facilities = cli.facilities()
                entry["after_facilities"] = after_facilities
                next_portable = real_supported_actions(from_real_snapshot(after), after_facilities)
                entry["next_observation"] = next_portable
                _write_trial(path, record)
                if args.advance_ticks and entry["advanced_ticks"] != args.advance_ticks:
                    raise RuntimeError("Game clock did not advance exactly requested ticks")
                next_features = (extended_observation(after, cli.facilities(), baseline_clock)
                                 if args.policy == "ga" else next_portable)
                if adapter is not None:
                    after_details = cli.ga_details()
                    next_features = adapter.observar(after, after_details)
                    entry["after_ga_details"] = after_details
                    entry["next_ga_observation"] = next_features
                    demo(f"Production orders after interval: {after.get('orders')}; "
                         f"jobs {after_details['trabajos']}", "green")
                    demo(f"Infrastructure after interval: {after_facilities}", "green")
                callback = getattr(policy, "observe_transition", None)
                if callable(callback):
                    callback(features, requested if len(requested) > 1 else requested[0],
                             0, next_features, False, False,
                             {"action_results": entry["submissions"]})
                entry["status"] = "observed_after_submission_not_verified_completed"
                entry["verification_note"] = ("Paused and observed after bounded real-game advancement; "
                                              "workorder submission does not prove job completion")
                print(f"  Paused after {entry['advanced_ticks']} ticks | "
                      f"stock {entry['after_inventory']}", flush=True)
                demo(f"Decision complete | actual ticks {entry['advanced_ticks']} | "
                     f"wall runtime {time.monotonic() - run_started:.1f}s", "green")
            _write_trial(path, record)
            if unsupported:
                break
    except KeyboardInterrupt as exc:
        unsafe = True
        results.append({"error": "KeyboardInterrupt", "status": "aborted"})
        record["stop_reason"] = "operator_interrupt_during_uncertain_stage"
        raise
    except Exception as exc:
        demo(f"Experiment error: {exc}", "red")
        unsafe = True
        results.append({"error": str(exc), "status": "aborted"})
        record["stop_reason"] = str(exc)
        raise
    finally:
        record["unsafe_abort"] = unsafe
        record["status"] = "aborted" if unsafe else "finished"
        record.setdefault("stop_reason", "completed_requested_decisions" if args.execute
                          else "read_only_preview")
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        _write_trial(path, record)
        print(json.dumps({"report": str(path), "decisions": len(results),
                          "unsafe_abort": unsafe}, indent=2))


def main(argv=None):
    global _VERBOSE
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--policy", required=True, choices=sorted(POLICY_DAYS))
    ap.add_argument("--df-root", default=os.environ.get("DF_ROOT"))
    ap.add_argument("--expected-save")
    ap.add_argument("--execute", action="store_true", help="Actually submit workorders")
    ap.add_argument("--allow-mutation", action="store_true")
    ap.add_argument("--authorized-copy", action="store_true",
                    help="Operator confirms loaded save is disposable, not original")
    ap.add_argument("--allow-approximation", action="store_true",
                    help="Explicitly permit GA projection or model-based MCTS")
    ap.add_argument("--checkpoint", help="Optional policy_value checkpoint")
    ap.add_argument("--site-plan", help="Operator-approved site action plan JSON (GA)")
    ap.add_argument("--site-ledger", help="Durable cursor ledger, new file after each save reset")
    ap.add_argument("--ga-journal", help="Persistent ga_multi order journal")
    ap.add_argument("--verbose", "--demo", action="store_true",
                    help="Print live observations, DFHack commands and results")
    ap.add_argument("--overnight", action="store_true",
                    help="Allow up to 168 decisions in this continuous process")
    ap.add_argument("--steps", type=int, default=1)
    ap.add_argument("--advance-ticks", type=int, default=0)
    ap.add_argument("--wall-timeout", type=int, default=60)
    ap.add_argument("--mcts-simulations", type=int, default=8)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    _VERBOSE = args.verbose
    if not args.df_root:
        ap.error("Set DF_ROOT or provide --df-root")
    if not 1 <= args.mcts_simulations <= 32:
        ap.error("--mcts-simulations must be 1..32")
    if not 0 <= args.advance_ticks <= 10000:
        ap.error("--advance-ticks must be 0..10000")
    run(args)


if __name__ == "__main__":
    main()
