"""Evaluate a saved heuristic configuration on validation or untouched final seeds."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from strategies.heuristic.evaluation import EvaluationSpec, run_suite
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters
from strategies.heuristic.splits import (
    FINAL_TEST_SCENARIOS, FINAL_TEST_SEEDS,
    VALIDATION_SCENARIOS, VALIDATION_SEEDS,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parameters", type=Path, required=True)
    parser.add_argument("--split", choices=("validation", "final"), default="validation")
    parser.add_argument("--horizon-days", type=int, default=168)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    payload = json.loads(args.parameters.read_text(encoding="utf-8"))
    parameters = HeuristicParameters.from_dict(payload.get("parameters", payload))
    if args.split == "final":
        scenarios, seeds = FINAL_TEST_SCENARIOS, FINAL_TEST_SEEDS
    else:
        scenarios, seeds = VALIDATION_SCENARIOS, VALIDATION_SEEDS
    specs = [EvaluationSpec(scenario, args.horizon_days, tuple(seeds))
             for scenario in scenarios]
    result = run_suite(
        {"adaptive_score": lambda: AdaptiveScorePolicy(parameters)},
        specs,
        output=args.output,
    )
    print(json.dumps({"split": args.split,
                      "output": str(args.output / "results.json"),
                      "summary": result["summary"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
