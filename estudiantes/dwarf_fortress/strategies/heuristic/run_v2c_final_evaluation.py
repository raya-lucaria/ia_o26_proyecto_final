"""Run or resume the frozen 360-episode V2C final evaluation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from strategies.heuristic.v2c_final_evaluation import execute_final_evaluation


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--protocol", type=Path,
        default=Path("strategies/heuristic/V2C_FINAL_EVALUATION_PROTOCOL.json"),
    )
    parser.add_argument(
        "--output", type=Path,
        default=Path("strategies/heuristic/results/v2c_final_evaluation"),
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--smoke", action="store_true",
        help="run 3 short episodes with non-final seed 5501",
    )
    args = parser.parse_args(argv)
    if args.smoke and args.resume:
        parser.error("--smoke cannot be combined with --resume")
    checkpoint = execute_final_evaluation(
        output=args.output,
        protocol_path=args.protocol,
        resume=args.resume,
        smoke=args.smoke,
    )
    print(json.dumps({
        "output": str(args.output),
        "status": checkpoint["status"],
        "completed_episodes": checkpoint["completed_episode_count"],
        "elapsed_wall_seconds": checkpoint["elapsed_wall_seconds"],
    }, indent=2, ensure_ascii=False))
    return 130 if checkpoint["status"] == "interrupted_by_user" else 0


if __name__ == "__main__":
    raise SystemExit(main())
