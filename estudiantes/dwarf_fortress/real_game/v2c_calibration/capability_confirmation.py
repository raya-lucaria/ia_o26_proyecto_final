"""Targeted, resumable confirmation of the capability-aware V2C variant."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import mean
import time

from real_game.v2c_calibration.analyze_offline import write_text_atomic
from real_game.v2c_calibration.survival_nightly import (
    SurvivalTimeLimit, _csv, _flatten_episode, evaluate_trajectory,
)
from strategies.heuristic.v2c_optimization import canonical_json, write_v2c_json_atomic


HERE = Path(__file__).resolve().parent
TEAM = HERE.parents[1]
DEFAULT_PROTOCOL = HERE / "capability_confirmation_protocol.json"
DEFAULT_OUTPUT = TEAM / "real_game" / "results" / "v2c_capability_confirmation"
POLICIES = ("v1_selected_portable", "v2c_final", "v2c_hybrid_protected", "v2c_capability_aware")


def load_protocol(path: Path) -> dict:
    protocol = json.loads(Path(path).read_text(encoding="utf-8"))
    if protocol.get("schema") != "v2c_capability_confirmation_v1" or protocol.get("status") != "frozen_before_execution":
        raise ValueError("invalid confirmation protocol")
    if tuple(protocol["policies"]) != POLICIES:
        raise ValueError("confirmation policy set changed")
    if protocol["maximum_accumulated_seconds"] > 2700:
        raise ValueError("confirmation budget exceeds 45 minutes")
    excluded = set()
    for low, high in protocol["seed_audit"]["excluded_ranges"]:
        excluded.update(range(low, high + 1))
    if set(protocol["seeds"]) & excluded:
        raise ValueError("confirmation seed collision")
    physical = len(POLICIES) * len(protocol["conditions"]) * len(protocol["difficulties"]) * len(protocol["seeds"])
    if physical != protocol["expected_physical_trajectories"]:
        raise ValueError("confirmation physical count mismatch")
    if physical * len(protocol["horizons_days"]) != protocol["expected_logical_records"]:
        raise ValueError("confirmation logical count mismatch")
    return protocol


def build_tasks(protocol: dict, pilot: bool) -> list[dict]:
    if pilot:
        conditions = protocol["conditions"]
        difficulties = ("normal", "brutal")
        seeds = (protocol["pilot_seed"],)
        horizons = (168,)
    else:
        conditions = protocol["conditions"]
        difficulties = protocol["difficulties"]
        seeds = protocol["seeds"]
        horizons = tuple(protocol["horizons_days"])
    return [{"id": f"CONFIRM|{policy}|{condition['id']}|{seed}|{difficulty}|{horizons[-1]}",
             "policy": policy, "condition": condition, "seed": int(seed),
             "difficulty": difficulty, "horizons": horizons}
            for condition in conditions for seed in seeds for difficulty in difficulties
            for policy in POLICIES]


def execute(output: Path, protocol_path: Path, *, resume=False, pilot=False,
            max_seconds: float | None = None) -> dict:
    protocol = load_protocol(protocol_path)
    limit = float(max_seconds or protocol["maximum_accumulated_seconds"])
    if not 0 < limit <= 2700:
        raise ValueError("max_seconds must be within 45 minutes")
    tasks = build_tasks(protocol, pilot)
    manifest = {"schema": "v2c_capability_confirmation_manifest_v1",
                "protocol": protocol, "pilot": bool(pilot), "task_count": len(tasks)}
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"; checkpoint_path = output / "checkpoint.json"
    if resume:
        if not manifest_path.is_file() or not checkpoint_path.is_file():
            raise FileNotFoundError("resume requires manifest and checkpoint")
        if canonical_json(json.loads(manifest_path.read_text(encoding="utf-8"))) != canonical_json(manifest):
            raise ValueError("confirmation manifest changed")
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    else:
        if manifest_path.exists() or checkpoint_path.exists():
            raise FileExistsError("output exists; use --resume")
        checkpoint = {"schema": "v2c_capability_confirmation_checkpoint_v1",
                      "status": "running", "elapsed_seconds": 0.0,
                      "trajectories": {}, "episodes": {}}
        write_v2c_json_atomic(manifest_path, manifest)
        write_v2c_json_atomic(checkpoint_path, checkpoint)
    prior = float(checkpoint.get("elapsed_seconds", 0.0)); started = time.perf_counter()
    deadline = started + max(0.0, limit - prior); checkpoint["status"] = "running"
    try:
        for task in tasks:
            if task["id"] in checkpoint["trajectories"]:
                continue
            if time.perf_counter() >= deadline:
                checkpoint["status"] = "time_limit"; break
            rows = evaluate_trajectory(policy_id=task["policy"], condition=task["condition"],
                                       seed=task["seed"], difficulty=task["difficulty"],
                                       horizons=task["horizons"], deadline=deadline)
            ids = [row["episode_id"] for row in rows]
            if set(ids) & checkpoint["episodes"].keys():
                raise ValueError("duplicate confirmation record")
            checkpoint["episodes"].update({row["episode_id"]: row for row in rows})
            checkpoint["trajectories"][task["id"]] = ids
            checkpoint["elapsed_seconds"] = prior + time.perf_counter() - started
            write_v2c_json_atomic(checkpoint_path, checkpoint)
        else:
            checkpoint["status"] = "complete"
    except SurvivalTimeLimit:
        checkpoint["status"] = "time_limit"
    except KeyboardInterrupt:
        checkpoint["status"] = "interrupted"
    finally:
        checkpoint["elapsed_seconds"] = prior + time.perf_counter() - started
        checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
        write_v2c_json_atomic(checkpoint_path, checkpoint)
    return checkpoint


def analyze(output: Path) -> dict:
    output = Path(output)
    checkpoint = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
    episodes = sorted(checkpoint["episodes"].values(), key=lambda row: row["episode_id"])
    groups = {}
    for row in episodes:
        groups.setdefault((row["policy_id"], row["scenario"], row["difficulty"], row["horizon_days"]), []).append(row)
    summaries = []
    for (policy, condition, difficulty, horizon), rows in sorted(groups.items()):
        summaries.append({"policy": policy, "condition": condition, "difficulty": difficulty,
                          "horizon_days": horizon, "records": len(rows),
                          "survival_mean": mean(row["survival_days"] for row in rows),
                          "horizon_fraction": mean(row["censored"] for row in rows),
                          "food_unmet_rate": mean(row["food_unmet_rate"] for row in rows),
                          "hydration_unmet_rate": mean(row["hydration_unmet_rate"] for row in rows),
                          "rejections": sum(row["actions_rejected"] for row in rows),
                          "abstentions": sum(row["abstentions"] for row in rows),
                          "investments": sum(sum(row["investments_completed"].values()) for row in rows)})
    analysis_dir = output / "analysis"
    write_text_atomic(analysis_dir / "episodes.csv", _csv([_flatten_episode(row) for row in episodes]))
    write_text_atomic(analysis_dir / "summary.csv", _csv(summaries))
    report = ["# Confirmación de V2C consciente de capacidades", "",
              "> Evidencia del simulador; no autoriza acciones en DFHack.", "",
              f"Estado: `{checkpoint['status']}`. Trayectorias: {len(checkpoint['trajectories'])}; registros: {len(episodes)}.", "",
              "| Política | Condición | Dificultad | Horizonte | Supervivencia | Censura | Rechazos | Abstenciones | Inversiones |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in summaries:
        report.append(f"| {row['policy']} | {row['condition']} | {row['difficulty']} | {row['horizon_days']} | "
                      f"{row['survival_mean']:.2f} | {row['horizon_fraction']:.3f} | {row['rejections']} | "
                      f"{row['abstentions']} | {row['investments']} |")
    write_text_atomic(analysis_dir / "REPORT.md", "\n".join(report) + "\n")
    result = {"status": checkpoint["status"], "trajectories": len(checkpoint["trajectories"]),
              "records": len(episodes), "summaries": summaries}
    write_v2c_json_atomic(analysis_dir / "analysis.json", result)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--max-seconds", type=float)
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args(argv)
    if args.analyze_only:
        result = analyze(args.output)
    else:
        execute(args.output, args.protocol, resume=args.resume, pilot=args.pilot,
                max_seconds=args.max_seconds)
        result = analyze(args.output)
    print(json.dumps({key: result[key] for key in ("status", "trajectories", "records")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
