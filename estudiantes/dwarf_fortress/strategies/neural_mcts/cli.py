"""Checkpointed CPU comparison and PUCT trajectory generation."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import statistics
import subprocess
import sys
import time
import traceback
import psutil

SIMULATOR = Path(__file__).resolve().parents[2] / "simulator"
STRATEGIES = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SIMULATOR), str(STRATEGIES)]
from dwarf_sim.config import make_config
from dwarf_sim.portable import PortableSimulator, PortableThresholdPolicy
from mcts.policy import ACTIONS, PureMCTSPolicy, action_mask
from policy_value.policy import PolicyValuePolicy
from policy import NeuralGuidedMCTSPolicy

SCENARIOS = ("scarce_food", "scarce_drinks", "container_shortage", "combined_scarcity")


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with temp.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2, default=str) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    for n in range(20):
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if n == 19: raise
            time.sleep((n + 1) * 0.1)


def episode(scenario, seed, name, args, collect=False):
    cfg = make_config(scenario, seed=seed, years=args.years,
                      decision_days=args.decision_days, randomized_start=True,
                      record_events=False, record_daily=False,
                      record_actions=False, record_transitions=False)
    env = PortableSimulator(cfg)
    obs, _ = env.reset(seed=seed)
    if name == "uct":
        agent = PureMCTSPolicy(env.sim, simulations=args.max_search_sims,
                               depth=args.depth, seed=seed + 777)
    elif name == "puct":
        agent = NeuralGuidedMCTSPolicy(args.checkpoint, env.sim,
                                      simulations=args.max_search_sims,
                                      depth=args.depth, seed=seed + 777)
    elif name == "network": agent = PolicyValuePolicy(args.checkpoint)
    elif name == "threshold": agent = PortableThresholdPolicy()
    else: agent = None
    if agent: agent.reset(obs, cfg.as_dict())
    started = time.perf_counter()
    cpu_start = time.process_time()
    demos = []
    done = capped = False
    while not (done or capped):
        day = env.sim.day
        action = agent.act(obs) if agent else {"type": "WAIT"}
        if collect:
            visits = agent.last_counts[:]
            total = sum(visits)
            legal = action_mask(obs)
            if total != args.max_search_sims or any(visits[i] and not legal[i] for i in range(5)):
                raise ValueError("Invalid PUCT root visits")
            demos.append({"schema_version": "puct-demo-v2", "observation": obs,
                          "action_order": list(ACTIONS), "action_mask": legal,
                          "root_visits": visits, "policy_target": [n / total for n in visits],
                          "decision_day": day, "scenario": scenario, "seed": seed,
                          "simulator_source_sha": args.source_sha,
                          "teacher": "oracle_search_puct", "teacher_budget": args.max_search_sims,
                          "source_checkpoint_sha256": args.checkpoint_sha256})
        obs, _, done, capped, _ = env.step(action)
    m = env.sim.report()["metrics"]
    survival = m["survival_objective_days"]
    for row in demos:
        row["value_target"] = max(0, survival - row["decision_day"]) / (cfg.horizon_days - row["decision_day"])
        row["right_censored"] = bool(capped)
        row["episode_survival_days"] = survival
    return {"scenario": scenario, "seed": seed, "policy": name,
            "survival_days": survival, "capped": capped,
            "food_unmet": m["food_unmet_dwarf_days"],
            "hydration_unmet": m["hydration_unmet_dwarf_days"],
            "invalid_actions": m["actions_rejected"],
            "search_transitions": getattr(agent, "search_transitions", 0),
            "wall_seconds": time.perf_counter() - started,
            "cpu_seconds": time.process_time() - cpu_start,
            "peak_rss_bytes": psutil.Process().memory_info().rss}, demos


def summarize(rows):
    return {name: {"episodes": len(xs),
                   "mean_survival": statistics.mean(x["survival_days"] for x in xs),
                   "median_survival": statistics.median(x["survival_days"] for x in xs),
                   "capped_fraction": statistics.mean(x["capped"] for x in xs),
                   "food_unmet_mean": statistics.mean(x["food_unmet"] for x in xs),
                   "hydration_unmet_mean": statistics.mean(x["hydration_unmet"] for x in xs),
                   "invalid_actions": sum(x["invalid_actions"] for x in xs),
                   "search_transitions": sum(x["search_transitions"] for x in xs),
                   "wall_seconds": sum(x["wall_seconds"] for x in xs),
                   "cpu_seconds": sum(x["cpu_seconds"] for x in xs),
                   "peak_rss_bytes": max(x["peak_rss_bytes"] for x in xs)}
            for name in sorted({r["policy"] for r in rows})
            if (xs := [r for r in rows if r["policy"] == name])}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("smoke", "generate", "evaluate", "report"))
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path)
    p.add_argument("--split", choices=("validation", "final"), default="validation")
    p.add_argument("--max-episodes", type=int, default=40)
    p.add_argument("--max-wall-seconds", type=float, default=300)
    p.add_argument("--max-search-sims", type=int, default=24)
    p.add_argument("--depth", type=int, default=12)
    p.add_argument("--years", type=float, default=0.25)
    p.add_argument("--decision-days", type=int, default=7)
    p.add_argument("--eval-seeds", type=int, default=2)
    p.add_argument("--seed-start", type=int)
    p.add_argument("--max-memory-mb", type=int, default=3072)
    p.add_argument("--max-disk-mb", type=int, default=512)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    args.artifacts = args.artifacts.resolve()
    args.checkpoint = (args.checkpoint or args.artifacts / "policy_value/model.pt").resolve()
    args.checkpoint_sha256 = hashlib.sha256(args.checkpoint.read_bytes()).hexdigest()
    args.source_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[4],
        text=True).strip()
    out = args.artifacts / "neural_mcts"
    out.mkdir(parents=True, exist_ok=True)
    if args.mode == "report":
        report_start = args.seed_start if args.seed_start is not None else (3000 if args.split == "final" else 2000)
        suffix = "" if report_start in (2000, 3000) else f"_{report_start}"
        print((out / f"evaluate_{args.split}{suffix}_summary.json").read_text(encoding="utf-8"))
        return
    expected_start = (42 if args.mode == "smoke" else
                      args.seed_start if args.seed_start is not None else
                      1300 if args.mode == "generate" else
                      3000 if args.split == "final" else 2000)
    # A seed range is an experiment identity. Keep the legacy 3000 manifest
    # readable, but never let a new 3100 run replace it.
    suffix = "" if expected_start in (42, 1300, 2000, 3000) else f"_{expected_start}"
    manifest = out / f"{args.mode}_{args.split}{suffix}_manifest.json"
    prior = json.loads(manifest.read_text(encoding="utf-8")) if args.resume and manifest.exists() else None
    prior_start = (prior.get("seed_start") if prior else None)
    if prior and prior_start is None and prior.get("completed"):
        prior_start = int(prior["completed"][0].rsplit("_", 2)[1])
    if prior and (prior_start != expected_start or
                  prior.get("limits", {}).get("max_search_sims") != args.max_search_sims or
                  prior.get("limits", {}).get("depth") != args.depth or
                  ("years" in prior.get("limits", {}) and prior["limits"]["years"] != args.years) or
                  ("decision_days" in prior.get("limits", {}) and
                   prior["limits"]["decision_days"] != args.decision_days)):
        raise ValueError("Resume configuration differs from the saved run")
    if manifest.exists() and not args.resume:
        raise FileExistsError(f"Existing run manifest: {manifest}; use --resume")
    state = prior if prior else {
        "status": "running", "completed": [], "checkpoint_sha256": args.checkpoint_sha256,
        "mode": args.mode, "split": args.split, "seed_start": expected_start,
        "git_sha": args.source_sha, "python": platform.python_version(),
        "os": platform.platform(), "action_order": list(ACTIONS),
        "start_utc": time.time(),
        "limits": {k: getattr(args, k) for k in ("max_episodes", "max_wall_seconds",
                    "max_search_sims", "depth", "years", "decision_days",
                    "max_memory_mb", "max_disk_mb")}}
    if state["checkpoint_sha256"] != args.checkpoint_sha256:
        raise ValueError("Checkpoint changed since resumed run")
    atomic_json(manifest, state)
    if args.mode == "smoke":
        pairs = [("scarce_food", 42)]
        policies = ("wait", "threshold", "network", "uct", "puct")
    elif args.mode == "generate":
        first = args.seed_start if args.seed_start is not None else 1300
        pairs = [(scenario, seed) for seed in range(first, first + 100) for scenario in SCENARIOS]
        policies = ("puct",)
    else:
        first = args.seed_start if args.seed_start is not None else (3000 if args.split == "final" else 2000)
        pairs = [(scenario, seed) for seed in range(first, first + args.eval_seeds)
                 for scenario in SCENARIOS]
        policies = ("wait", "threshold", "network", "uct", "puct")
    began = time.monotonic()
    count = len(state["completed"])
    try:
        stop = False
        for scenario, seed in pairs:
            for name in policies:
                if count >= args.max_episodes or time.monotonic() - began >= args.max_wall_seconds:
                    stop = True
                    break
                key = f"{scenario}_{seed}_{name}"
                file = out / f"{args.mode}_{args.split}_{key}.json"
                demo_file = out / f"demo_{key}.jsonl"
                if args.resume and file.exists() and (args.mode != "generate" or demo_file.exists()):
                    saved = json.loads(file.read_text(encoding="utf-8"))
                    if (saved.get("scenario"), saved.get("seed"), saved.get("policy")) != (scenario, seed, name):
                        raise ValueError(f"Episode identity mismatch: {file}")
                    if key not in state["completed"]:
                        state["completed"].append(key)
                        count += 1
                    continue
                if file.exists() or demo_file.exists():
                    raise FileExistsError(f"Partial or existing episode requires inspection: {key}")
                row, demos = episode(scenario, seed, name, args, collect=args.mode == "generate")
                if demos:
                    demo_path = out / f"demo_{key}.jsonl"
                    temp = demo_path.with_name(demo_path.name + f".{os.getpid()}.tmp")
                    temp.write_text("".join(json.dumps(d, separators=(",", ":")) + "\n" for d in demos), encoding="utf-8")
                    os.replace(temp, demo_path)
                atomic_json(file, row)
                state["completed"].append(key)
                state["latest_checkpoint"] = str(file)
                state["peak_rss_bytes"] = max(state.get("peak_rss_bytes", 0), row["peak_rss_bytes"])
                atomic_json(manifest, state)
                count += 1
                if state["peak_rss_bytes"] > args.max_memory_mb * 1048576:
                    raise MemoryError("Worker exceeded RSS cap")
                if sum(f.stat().st_size for f in out.glob("*")) > args.max_disk_mb * 1048576:
                    raise OSError("Artifact directory exceeded disk cap")
            if stop: break
        state["status"] = "bounded_complete" if stop else "complete"
    except BaseException:
        state["status"] = "failed"
        state["traceback"] = traceback.format_exc()
        raise
    finally:
        state["finish_utc"] = time.time()
        atomic_json(manifest, state)
    rows = [json.loads((out / f"{args.mode}_{args.split}_{key}.json").read_text(encoding="utf-8"))
            for key in state["completed"]]
    summary = summarize(rows)
    atomic_json(out / f"{args.mode}_{args.split}{suffix}_summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__": main()
