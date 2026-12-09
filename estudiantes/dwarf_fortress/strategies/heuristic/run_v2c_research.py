"""Run the frozen V2C A-D research protocol incrementally."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from strategies.heuristic.v2c_research import execute_research


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--protocol", type=Path,
        default=Path("strategies/heuristic/V2C_RESEARCH_PROTOCOL.json"),
    )
    parser.add_argument(
        "--optimization-dir", type=Path,
        default=Path("strategies/heuristic/results/v2c_optimization_nightly"),
    )
    parser.add_argument(
        "--output", type=Path,
        default=Path("strategies/heuristic/results/v2c_research"),
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--smoke", action="store_true",
        help="run a disposable small coverage test with short horizons",
    )
    args = parser.parse_args(argv)
    if args.smoke and args.resume:
        parser.error("--smoke is only valid when creating a new disposable run")
    checkpoint = execute_research(
        output=args.output,
        protocol_path=args.protocol,
        optimization_directory=args.optimization_dir,
        resume=args.resume,
        smoke=args.smoke,
    )
    print(json.dumps({
        "output": str(args.output),
        "status": checkpoint["status"],
        "physical_trajectories": checkpoint["completed_trajectory_count"],
        "logical_episodes": checkpoint["completed_logical_episode_count"],
        "completed_phases": checkpoint["completed_phases"],
        "selections": checkpoint["selections"],
        "elapsed_wall_seconds": checkpoint["elapsed_wall_seconds"],
    }, indent=2, ensure_ascii=False))
    return 130 if checkpoint["status"] == "interrupted_by_user" else 0


if __name__ == "__main__":
    raise SystemExit(main())
