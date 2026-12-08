"""Bounded, resumable local A experiment. Run with Python from any directory."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
import traceback
try:
    import psutil
except ImportError:
    psutil = None

SIMULATOR = Path(__file__).resolve().parents[2] / "simulator"
sys.path.insert(0, str(SIMULATOR))
from dwarf_sim.config import make_config
from dwarf_sim.portable import PortableSimulator, PortableThresholdPolicy
from policy import ACTIONS, ACTION_VERSION, PureMCTSPolicy, action_mask

TRAIN_SEEDS = tuple(range(1000, 1100))
VALIDATION_SEEDS = tuple(range(2000, 2100))
FINAL_SEEDS = tuple(range(3000, 3100))
SCENARIOS = ("scarce_food", "scarce_drinks", "container_shortage", "combined_scarcity")
VERSION = "oracle-mcts-demo-v1"


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def sha():
    return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                   cwd=Path(__file__).resolve().parents[4], text=True).strip()


def episode(scenario, seed, policy_name, args, collect=False):
    cfg = make_config(scenario, seed=seed, years=args.years,
                      decision_days=args.decision_days, randomized_start=True,
                      record_events=False, record_daily=False,
                      record_actions=False, record_transitions=False)
    env = PortableSimulator(cfg)
    obs, _ = env.reset(seed=seed)
    if policy_name == "mcts":
        policy = PureMCTSPolicy(env.sim, simulations=args.max_search_sims,
                                depth=args.depth, seed=seed + 777)
    elif policy_name == "threshold":
        policy = PortableThresholdPolicy()
    else:
        policy = None
    if policy:
        policy.reset(obs, cfg.as_dict())
    decisions = []
    start = time.perf_counter()
    cpu_start = time.process_time()
    done = capped = False
    while not (done or capped):
        day = env.sim.day
        mask = action_mask(obs)
        action = policy.act(obs) if policy else {"type": "WAIT"}
        if collect:
            counts = policy.last_counts[:]
            total = sum(counts)
            if total != args.max_search_sims or any(counts[i] and not mask[i] for i in range(len(mask))):
                raise ValueError("Invalid root visit distribution")
            decisions.append({"schema_version": VERSION, "observation": obs,
                              "action_order": list(ACTIONS), "action_mask": mask,
                              "root_visits": counts, "policy_target": [n / total for n in counts],
                              "decision_day": day, "scenario": scenario, "seed": seed,
                              "teacher": "oracle_search", "teacher_budget": args.max_search_sims,
                              "simulator_commit": args.base_sha})
        obs, _, done, capped, _ = env.step(action)
    report = env.sim.report()
    m = report["metrics"]
    result = {"scenario": scenario, "seed": seed, "policy": policy_name,
              "survival_days": m["survival_objective_days"], "capped": capped,
              "food_unmet": m["food_unmet_dwarf_days"],
              "hydration_unmet": m["hydration_unmet_dwarf_days"],
              "invalid_actions": m["actions_rejected"],
              "search_transitions": getattr(policy, "search_transitions", 0),
              "wall_seconds": time.perf_counter() - start,
              "cpu_seconds": time.process_time() - cpu_start}
    if collect:
        finish = m["survival_objective_days"]
        for row in decisions:
            remaining_horizon = cfg.horizon_days - row["decision_day"]
            row["value_target"] = max(0, finish - row["decision_day"]) / remaining_horizon
            row["right_censored"] = bool(capped)
            row["episode_survival_days"] = finish
            if not (0 <= row["value_target"] <= 1 and
                    abs(sum(row["policy_target"]) - 1) < 1e-8):
                raise ValueError("Invalid demonstration target")
    return result, decisions


def summarize(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["policy"], []).append(row)
    return {name: {"episodes": len(xs),
                   "mean_survival": statistics.mean(x["survival_days"] for x in xs),
                   "median_survival": statistics.median(x["survival_days"] for x in xs),
                   "capped_fraction": statistics.mean(x["capped"] for x in xs),
                   "food_unmet_mean": statistics.mean(x["food_unmet"] for x in xs),
                   "hydration_unmet_mean": statistics.mean(x["hydration_unmet"] for x in xs),
                   "invalid_actions": sum(x["invalid_actions"] for x in xs),
                   "search_transitions": sum(x["search_transitions"] for x in xs),
                   "wall_seconds": sum(x["wall_seconds"] for x in xs)}
            for name, xs in groups.items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("smoke", "train", "evaluate", "report"))
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--split", choices=("validation", "final"), default="validation")
    p.add_argument("--max-episodes", type=int, default=8)
    p.add_argument("--max-wall-seconds", type=float, default=120)
    p.add_argument("--max-search-sims", type=int, default=8)
    p.add_argument("--depth", type=int, default=8)
    p.add_argument("--years", type=float, default=0.25)
    p.add_argument("--decision-days", type=int, default=7)
    p.add_argument("--max-disk-mb", type=int, default=512)
    p.add_argument("--max-memory-mb", type=int, default=3072)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    if min(args.max_episodes, args.max_search_sims, args.depth, args.decision_days,
           args.max_disk_mb, args.max_memory_mb) < 1:
        p.error("all limits must be positive")
    args.base_sha = sha()
    out = args.artifacts.resolve() / ("demonstrations" if args.mode == "train" else "mcts")
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / (args.mode + "_manifest.json")
    if manifest.exists() and not args.resume and args.mode != "report":
        raise FileExistsError(f"Existing run manifest: {manifest}; use --resume")
    state = json.loads(manifest.read_text(encoding="utf-8")) if args.resume and manifest.exists() else {
        "status": "running", "mode": args.mode, "start_utc": time.time(),
        "git_sha": args.base_sha, "python": platform.python_version(),
        "os": platform.platform(), "action_version": ACTION_VERSION,
        "logical_cpus": os.cpu_count(), "physical_ram_bytes":
        psutil.virtual_memory().total if psutil else None,
        "observation_schema": 1, "teacher": "oracle_search",
        "limits": {k: getattr(args, k) for k in ("max_episodes", "max_wall_seconds",
                  "max_search_sims", "depth", "years", "decision_days",
                  "max_disk_mb", "max_memory_mb")},
        "completed": []}
    if args.resume and manifest.exists():
        old_limits = state.get("limits", {})
        for key in ("max_search_sims", "depth", "years", "decision_days"):
            if old_limits.get(key) != getattr(args, key):
                raise ValueError(f"Resume configuration changed: {key}")
    atomic_json(manifest, state)
    if args.mode == "report":
        evaluated = args.artifacts / "mcts/evaluate_manifest.json"
        keys = json.loads(evaluated.read_text(encoding="utf-8"))["completed"]
        rows = [json.loads((args.artifacts / "mcts" / f"episode_{key}.json").read_text(encoding="utf-8"))
                for key in keys]
        print(json.dumps(summarize(rows), indent=2))
        return
    seeds = TRAIN_SEEDS if args.mode == "train" else (FINAL_SEEDS if args.split == "final" else VALIDATION_SEEDS)
    policies = ("wait", "threshold", "mcts") if args.mode != "train" else ("mcts",)
    if args.mode == "smoke":
        seeds, scenarios = (42,), ("convenient", "scarce_food")
    else:
        scenarios = SCENARIOS
    start = time.monotonic()
    try:
        count = len(state["completed"])
        for seed in seeds:
            for scenario in scenarios:
                for policy in policies:
                    if count >= args.max_episodes or time.monotonic() - start >= args.max_wall_seconds:
                        state["status"] = "bounded_complete"
                        break
                    key = f"{scenario}_{seed}_{policy}"
                    file = out / f"episode_{key}.json"
                    demo_file = out / f"demo_{key}.jsonl"
                    if args.resume and file.exists() and (args.mode != "train" or demo_file.exists()):
                        saved = json.loads(file.read_text(encoding="utf-8"))
                        if (saved.get("scenario"), saved.get("seed"), saved.get("policy")) != (scenario, seed, policy):
                            raise ValueError(f"Episode identity mismatch: {file}")
                        if key not in state["completed"]:
                            state["completed"].append(key)
                            count += 1
                        continue
                    if file.exists() or demo_file.exists():
                        raise FileExistsError(f"Partial or existing episode requires inspection: {key}")
                    row, demos = episode(scenario, seed, policy, args, collect=args.mode == "train")
                    if demos:
                        path = out / f"demo_{key}.jsonl"
                        temp = path.with_name(path.name + ".tmp")
                        temp.write_text("".join(json.dumps(d, separators=(",", ":")) + "\n" for d in demos), encoding="utf-8")
                        os.replace(temp, path)
                    atomic_json(file, row)
                    state["completed"].append(key)
                    state["latest_checkpoint"] = str(file)
                    state["peak_rss_bytes"] = max(state.get("peak_rss_bytes", 0),
                        psutil.Process().memory_info().rss if psutil else 0)
                    atomic_json(manifest, state)
                    if psutil and state["peak_rss_bytes"] > args.max_memory_mb * 1048576:
                        raise MemoryError("Worker exceeded memory limit")
                    if sum(f.stat().st_size for f in out.glob("*")) > args.max_disk_mb * 1048576:
                        raise OSError("Artifact directory exceeded disk limit")
                    count += 1
                if state["status"] == "bounded_complete": break
            if state["status"] == "bounded_complete": break
        if state["status"] == "running": state["status"] = "complete"
    except BaseException:
        state["status"] = "failed"
        state["traceback"] = traceback.format_exc()
        raise
    finally:
        state["finish_utc"] = time.time()
        atomic_json(manifest, state)
    rows = [json.loads((out / f"episode_{key}.json").read_text(encoding="utf-8"))
            for key in state["completed"]]
    print(json.dumps(summarize(rows), indent=2))


if __name__ == "__main__":
    main()
