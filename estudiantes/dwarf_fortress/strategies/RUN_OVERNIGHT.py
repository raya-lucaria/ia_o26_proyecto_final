"""Single-process offline A -> B -> C -> frozen final controller on Windows.

No Codex calls. Python subprocesses continue while the host and console remain on.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with temp.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2, default=str) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    for attempt in range(20):
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if attempt == 19: raise
            time.sleep(0.1 * (attempt + 1))


def git(worktree, *args):
    return subprocess.check_output(["git", "-C", str(worktree), *args], text=True).strip()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--artifacts", type=Path)
    p.add_argument("--max-wall-seconds", type=float, default=900)
    p.add_argument("--a-search-sims", type=int, default=24)
    p.add_argument("--search-sims", type=int, default=96)
    p.add_argument("--max-memory-mb", type=int, default=1024)
    p.add_argument("--final-seeds", type=int, default=4)
    p.add_argument("--final-seed-start", type=int, default=3100)
    p.add_argument("--only", choices=("a", "b", "c_generate", "c_train", "final"))
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    here = Path(__file__).resolve()
    c_root = here.parents[3]
    workspace_parent = c_root.parent.parent if c_root.name == "neural_mcts" else c_root.parent
    worktrees = workspace_parent / "dwarf_research_worktrees"
    roots = {"a": worktrees / "mcts", "b": worktrees / "policy_value",
             "c_generate": worktrees / "neural_mcts",
             "c_train": worktrees / "neural_mcts", "final": worktrees / "neural_mcts"}
    expected = {"a": "research/mcts-pure", "b": "research/policy-value-net",
                "c_generate": "research/neural-guided-mcts",
                "c_train": "research/neural-guided-mcts",
                "final": "research/neural-guided-mcts"}
    for name, root in roots.items():
        found = git(root, "branch", "--show-current")
        if found != expected[name]:
            raise RuntimeError(f"{name} expected {expected[name]}, found {found}")
    artifacts = (args.artifacts or workspace_parent / "dwarf_research_artifacts").resolve()
    reports = artifacts / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    a_python = sys.executable
    b_python = Path.home() / "az_venvs/policy_value/Scripts/python.exe"
    c_python = Path.home() / "az_venvs/neural_mcts/Scripts/python.exe"
    base = artifacts / "policy_value/model.pt"
    commands = {
        "a": [str(a_python), str(roots["a"] / "estudiantes/dwarf_fortress/strategies/mcts/cli.py"),
              "train", "--artifacts", str(artifacts), "--max-episodes", "32",
              "--max-search-sims", str(args.a_search_sims), "--depth", "12", "--years", "0.25",
              "--max-memory-mb", str(args.max_memory_mb)],
        "b": [str(b_python), str(roots["b"] / "estudiantes/dwarf_fortress/strategies/policy_value/cli.py"),
              "train", "--artifacts", str(artifacts), "--max-epochs", "60",
              "--max-memory-mb", str(args.max_memory_mb)],
        "c_generate": [str(c_python), str(roots["c_generate"] / "estudiantes/dwarf_fortress/strategies/neural_mcts/cli.py"),
                       "generate", "--artifacts", str(artifacts), "--max-episodes", "32",
                       "--seed-start", "1300", "--max-search-sims", str(args.search_sims),
                       "--depth", "12", "--years", "0.25",
                       "--max-memory-mb", str(args.max_memory_mb)],
        "c_train": [str(c_python), str(roots["c_train"] / "estudiantes/dwarf_fortress/strategies/neural_mcts/train.py"),
                    "--artifacts", str(artifacts), "--seed-start", "1300",
                    "--output", "improved_v2.pt", "--max-epochs", "40",
                    "--max-memory-mb", str(args.max_memory_mb)],
        "final": [str(c_python), str(roots["final"] / "estudiantes/dwarf_fortress/strategies/neural_mcts/cli.py"),
                  "evaluate", "--artifacts", str(artifacts), "--checkpoint", str(base),
                  "--split", "final", "--seed-start", str(args.final_seed_start),
                  "--eval-seeds", str(args.final_seeds),
                  "--max-episodes", str(args.final_seeds * 4 * 5),
                  "--max-search-sims", str(args.search_sims), "--depth", "12", "--years", "0.25",
                  "--max-memory-mb", str(args.max_memory_mb)]}
    if args.resume:
        for command in commands.values():
            command.append("--resume")
    fractions = {"a": .20, "b": .20, "c_generate": .35, "c_train": .10, "final": .15}
    state_path = reports / "overnight_controller.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if args.resume and state_path.exists() else {
        "status": "running", "start_utc": time.time(), "jobs": {},
        "max_wall_seconds": args.max_wall_seconds,
        "host": {"os": platform.platform(), "python": platform.python_version(),
                 "logical_cpus": os.cpu_count()},
        "branches": {k: {"name": expected[k], "sha": git(v, "rev-parse", "HEAD")}
                     for k, v in roots.items()},
        "artifact_hashes": {"base_model": file_hash(base),
                            "improved_model": file_hash(artifacts / "neural_mcts/improved.pt")}}
    state["branch_heads_current"] = {k: git(v, "rev-parse", "HEAD") for k, v in roots.items()}
    selected = [args.only] if args.only else list(commands)
    started = time.monotonic()
    for name in selected:
        previous = state["jobs"].get(name, {})
        same_final = name != "final" or ("--seed-start" in previous.get("command", []) and
                     previous["command"][previous["command"].index("--seed-start") + 1] == str(args.final_seed_start))
        if args.resume and previous.get("status") == "complete" and same_final:
            continue
        remaining = args.max_wall_seconds - (time.monotonic() - started)
        limit = min(remaining, args.max_wall_seconds if args.only else args.max_wall_seconds * fractions[name])
        if limit <= 0:
            state["status"] = "budget_exhausted"
            break
        command = commands[name] + ["--max-wall-seconds", str(int(limit))]
        job = {"status": "not_started" if args.dry_run else "running",
               "command": command, "cwd": str(roots[name]),
               "source_sha": git(roots[name], "rev-parse", "HEAD"),
               "wall_limit_seconds": limit, "start_utc": time.time()}
        state["jobs"][name] = job
        atomic_json(state_path, state)
        if args.dry_run: continue
        log = reports / f"{name}.log"
        job["log"] = str(log)
        try:
            with log.open("a", encoding="utf-8") as stream:
                stream.write("\nCOMMAND " + json.dumps(command) + "\n")
                stream.flush()
                completed = subprocess.run(command, cwd=roots[name], stdout=stream,
                                           stderr=subprocess.STDOUT, timeout=limit + 30)
            job["exit_code"] = completed.returncode
            job["status"] = "complete" if completed.returncode == 0 else "failed"
            if completed.returncode == 0:
                if name in ("a", "c_generate", "final"):
                    if name == "a":
                        check = artifacts / "demonstrations/train_manifest.json"
                        target = 32
                    elif name == "c_generate":
                        check = artifacts / "neural_mcts/generate_validation_manifest.json"
                        target = 32
                    else:
                        suffix = "" if args.final_seed_start == 3000 else f"_{args.final_seed_start}"
                        check = artifacts / f"neural_mcts/evaluate_final{suffix}_manifest.json"
                        target = args.final_seeds * 4 * 5
                    saved = json.loads(check.read_text(encoding="utf-8")) if check.exists() else {}
                    if len(set(saved.get("completed", []))) < target:
                        job["status"] = "partial"
                elif name in ("b", "c_train"):
                    import torch
                    check = base if name == "b" else artifacts / "neural_mcts/improved_v2.pt"
                    target = 60 if name == "b" else 40
                    saved = torch.load(check, map_location="cpu", weights_only=False) if check.exists() else {}
                    if saved.get("epoch", -1) + 1 < target:
                        job["status"] = "partial"
        except subprocess.TimeoutExpired:
            job["status"] = "timed_out"
        except BaseException:
            job["status"] = "failed"
            job["traceback"] = traceback.format_exc()
        finally:
            job["finish_utc"] = time.time()
            atomic_json(state_path, state)
        if job["status"] != "complete":
            state["status"] = job["status"]
            break
    else:
        state["status"] = "dry_run" if args.dry_run else "complete"
    state["finish_utc"] = time.time()
    atomic_json(state_path, state)
    print(json.dumps({"status": state["status"],
                      "jobs": {k: v["status"] for k, v in state["jobs"].items()}}, indent=2))
    if state["status"] not in ("complete", "dry_run"):
        sys.exit(1)


if __name__ == "__main__": main()
