"""Preliminary portable benchmark for WAIT, threshold, and adaptive heuristic."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from dwarf_sim.policies import WaitPolicy
from dwarf_sim.portable import PortableThresholdPolicy

from strategies.heuristic.evaluation import (
    EvaluationSpec, paired_comparison, run_suite, write_json_atomic,
)
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters


BENCHMARK_SEEDS = (211, 223, 227, 229, 233, 239)
BENCHMARK_SCENARIOS = ("scarce_drinks", "container_shortage", "combined_scarcity")


def load_parameters(path: Path | None) -> HeuristicParameters:
    if path is None:
        return HeuristicParameters()
    data = json.loads(path.read_text(encoding="utf-8"))
    values = data.get("parameters", data)
    return HeuristicParameters.from_dict(values)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parameters", type=Path)
    parser.add_argument("--output", type=Path,
                        default=Path("strategies/heuristic/results/benchmark"))
    parser.add_argument("--horizon-days", type=int, default=168)
    parser.add_argument("--scenarios", nargs="+", default=list(BENCHMARK_SCENARIOS))
    parser.add_argument("--seeds", nargs="+", type=int, default=list(BENCHMARK_SEEDS))
    args = parser.parse_args(argv)
    parameters = load_parameters(args.parameters)
    specs = [EvaluationSpec(name, args.horizon_days, tuple(args.seeds))
             for name in args.scenarios]
    result = run_suite(
        {
            "wait": WaitPolicy,
            "portable_threshold": PortableThresholdPolicy,
            "adaptive_score": lambda: AdaptiveScorePolicy(parameters),
        },
        specs,
        output=args.output,
    )
    result["heuristic_parameters"] = parameters.as_dict()
    result["comparisons"] = {
        "adaptive_vs_wait": paired_comparison(result["episodes"], "wait", "adaptive_score"),
        "adaptive_vs_threshold": paired_comparison(
            result["episodes"], "portable_threshold", "adaptive_score"
        ),
    }
    write_json_atomic(args.output / "results.json", result)
    print(json.dumps({"output": str(args.output / "results.json"),
                      "summary": result["summary"],
                      "comparisons": result["comparisons"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
