"""Recover and summarize a V2C optimization from its atomic checkpoint."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean

from strategies.heuristic.evaluation import write_json_atomic
from strategies.heuristic.v2c_optimization import (
    build_leaderboard,
    lexicographic_rank_key,
)


def scenario_summary(episodes: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in episodes:
        groups.setdefault((row["candidate_id"], row["scenario"]), []).append(row)
    result = []
    for (candidate_id, scenario), rows in sorted(groups.items()):
        exposure = max(1, sum(row["dwarf_days_alive"] for row in rows))
        result.append({
            "candidate_id": candidate_id,
            "scenario": scenario,
            "episodes": len(rows),
            "survival_days_mean": mean(row["survival_days"] for row in rows),
            "horizon_fraction": mean(row["censored"] for row in rows),
            "hydration_unmet_total": sum(
                row["hydration_unmet_dwarf_days"] for row in rows
            ),
            "hydration_unmet_rate": sum(
                row["hydration_unmet_dwarf_days"] for row in rows
            ) / exposure,
            "food_unmet_total": sum(row["food_unmet_dwarf_days"] for row in rows),
            "food_unmet_rate": sum(
                row["food_unmet_dwarf_days"] for row in rows
            ) / exposure,
            "rejected_total": sum(row["actions_rejected"] for row in rows),
            "blocked_end_total": sum(row["blocked_orders_end_total"] for row in rows),
        })
    return result


def write_ranking_csv(path: Path, rows: list[dict]) -> None:
    fields = [
        "rank", "candidate_id", "is_original_reference",
        "survival_days_mean", "horizon_fraction", "hydration_unmet_rate",
        "food_unmet_rate", "actions_rejected_total",
        "blocked_orders_end_total", "plants_spent_per_dwarf_day",
        "wood_spent_per_dwarf_day", "investments_per_episode",
        "wall_seconds_total", "cpu_seconds_total", "parameters_json",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for rank, row in enumerate(rows, 1):
            writer.writerow({
                "rank": rank,
                "candidate_id": row["candidate_id"],
                "is_original_reference": row["is_original_reference"],
                **{name: row["summary"][name] for name in fields
                   if name in row["summary"]},
                "parameters_json": json.dumps(
                    row["parameters"], sort_keys=True, separators=(",", ":")
                ),
            })


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("strategies/heuristic/results/v2c_optimization"))
    parser.add_argument("--top", type=int, default=20)
    args = parser.parse_args(argv)
    if not 1 <= args.top <= 20:
        parser.error("--top must be in 1..20")
    checkpoint_path = args.output / "checkpoint.json"
    manifest_path = args.output / "manifest.json"
    if not checkpoint_path.exists() or not manifest_path.exists():
        parser.error("output must contain checkpoint.json and manifest.json")
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    leaderboard = build_leaderboard(checkpoint, top_k=args.top)
    top_ids = {row["candidate_id"] for row in leaderboard["top"]}
    original = None
    for candidate_id, record in checkpoint["configurations"].items():
        if record.get("is_original_reference") and record.get("complete"):
            original = {
                "candidate_id": candidate_id,
                "is_original_reference": True,
                "parameters": record["parameters"],
                "summary": record["summary"],
                "rank_vector": list(lexicographic_rank_key(record["summary"])),
            }
            top_ids.add(candidate_id)
            break
    episodes = [
        row
        for candidate_id, record in checkpoint["configurations"].items()
        if candidate_id in top_ids
        for row in record["episodes"].values()
    ]
    analysis = {
        "schema_version": 1,
        "checkpoint_status": checkpoint["status"],
        "phase": manifest["phase"],
        "completed_configurations": leaderboard["completed_configurations"],
        "top": leaderboard["top"],
        "original_reference_in_top": bool(
            original and any(row["candidate_id"] == original["candidate_id"]
                             for row in leaderboard["top"])
        ),
        "original_reference": original,
        "scenario_summary_for_top": scenario_summary(episodes),
        "recovery_note": (
            "checkpoint.json is authoritative; episodes.jsonl is an append-only audit log"
        ),
    }
    write_json_atomic(args.output / "analysis.json", analysis)
    write_ranking_csv(args.output / "ranking.csv", leaderboard["top"])
    print(json.dumps({
        "analysis": str(args.output / "analysis.json"),
        "ranking": str(args.output / "ranking.csv"),
        "status": checkpoint["status"],
        "completed_configurations": leaderboard["completed_configurations"],
        "top_candidate": leaderboard["top"][0]["candidate_id"]
                         if leaderboard["top"] else None,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
