"""Evaluate the frozen MLP on the official validation split only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from dwarf_sim.policies import WaitPolicy
from dwarf_sim.portable import PortableThresholdPolicy

from strategies.heuristic.evaluation import (
    EvaluationSpec,
    paired_comparison,
    run_suite,
    write_json_atomic,
)
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters

from .config import HORIZON_DAYS, OFFICIAL_VALIDATION_SEEDS, SCENARIOS
from .policy import NeuralNetworkPolicy


def _load_heuristic(path: Path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    return HeuristicParameters.from_dict(payload.get("parameters", payload))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", type=Path,
        default=Path("modelos/neural_network/mlp_v1.pt"),
    )
    parser.add_argument(
        "--normalization", type=Path,
        default=Path("modelos/neural_network/normalization_v1.json"),
    )
    parser.add_argument(
        "--heuristic-parameters", type=Path,
        default=Path("strategies/heuristic/selected_parameters_v1.json"),
    )
    parser.add_argument(
        "--output", type=Path,
        default=Path("datos/neural_network/evaluation_v1"),
    )
    args = parser.parse_args(argv)
    heuristic_parameters = _load_heuristic(args.heuristic_parameters)
    specs = [
        EvaluationSpec(scenario, HORIZON_DAYS, OFFICIAL_VALIDATION_SEEDS)
        for scenario in SCENARIOS
    ]
    result = run_suite(
        {
            "wait": WaitPolicy,
            "portable_threshold": PortableThresholdPolicy,
            "heuristic_v1": lambda: AdaptiveScorePolicy(heuristic_parameters),
            "neural_mlp": lambda: NeuralNetworkPolicy(args.model, args.normalization),
        },
        specs,
        output=args.output,
    )
    result.update({
        "split": "official_validation",
        "validation_seeds": list(OFFICIAL_VALIDATION_SEEDS),
        "final_test_used": False,
        "model": str(args.model),
        "normalization": str(args.normalization),
        "comparisons": {
            control: paired_comparison(result["episodes"], control, "neural_mlp")
            for control in ("wait", "portable_threshold", "heuristic_v1")
        },
    })
    write_json_atomic(args.output / "results.json", result)
    print(json.dumps({
        "output": str(args.output / "results.json"),
        "summary": result["summary"],
        "comparisons": result["comparisons"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
