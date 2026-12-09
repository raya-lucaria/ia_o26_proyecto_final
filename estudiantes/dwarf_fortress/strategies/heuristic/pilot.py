"""Run the preregistered portable-action feasibility pilot."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from dwarf_sim.portable import PortableThresholdPolicy
from dwarf_sim.policies import WaitPolicy

from strategies.heuristic.evaluation import (
    EvaluationSpec,
    paired_comparison,
    run_suite,
    write_json_atomic,
)


PILOT_SEEDS = (101, 103, 107, 109, 113, 127, 131, 137, 139, 149, 151, 157)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("strategies/heuristic/results/pilot"))
    args = parser.parse_args(argv)
    spec = EvaluationSpec("scarce_drinks", 84, PILOT_SEEDS, decision_days=1)
    result = run_suite(
        {"wait": WaitPolicy, "portable_threshold": PortableThresholdPolicy},
        [spec], output=args.output,
    )
    comparison = paired_comparison(result["episodes"], "wait", "portable_threshold")
    comparison["development_feasibility_criterion"] = {
        "median_gain_at_least_7_days": comparison["median_difference_days"] >= 7,
        "improved_at_least_10_of_12": comparison["improved_pairs"] >= 10,
        "passes": (comparison["median_difference_days"] >= 7
                   and comparison["improved_pairs"] >= 10),
        "interpretation": "Preliminary development gate, not a universal statistical claim.",
    }
    result["paired_comparison"] = comparison
    write_json_atomic(args.output / "results.json", result)
    print(json.dumps({"output": str(args.output / "results.json"),
                      "summary": result["summary"],
                      "paired_comparison": comparison}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
