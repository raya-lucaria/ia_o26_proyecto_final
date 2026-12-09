"""Run the fixed 24-episode paired V2B/V2C development pilot."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import time

from strategies.heuristic.evaluation import paired_comparison, write_json_atomic
from strategies.heuristic.extended_evaluation import (
    PilotSpec,
    PolicyCase,
    evaluate_case,
    summarize,
    write_csv,
)
from strategies.heuristic.extended_policy import (
    ExtendedHeuristicParameters,
    HeuristicV2B,
)
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.splits import (
    DEVELOPMENT_SEEDS,
    FINAL_TEST_SEEDS,
    VALIDATION_SEEDS,
)
from strategies.heuristic.v2c_policy import HeuristicV2C, V2CHydrationParameters


PILOT_SCENARIOS = (
    "scarce_food",
    "scarce_drinks",
    "container_shortage",
    "combined_scarcity",
)
PILOT_SEEDS = DEVELOPMENT_SEEDS[:3]
EXPECTED_EPISODES = 24


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_parameters(directory: Path):
    base_path = directory / "selected_parameters_v1.json"
    v2b_path = directory / "v2_pilot_parameters.json"
    v2c_path = directory / "v2c_pilot_parameters.json"
    base_raw = json.loads(base_path.read_text(encoding="utf-8"))
    v2b_raw = json.loads(v2b_path.read_text(encoding="utf-8"))
    v2c_raw = json.loads(v2c_path.read_text(encoding="utf-8"))
    return (
        (base_path, v2b_path, v2c_path),
        (base_raw, v2b_raw, v2c_raw),
        HeuristicParameters.from_dict(base_raw),
        ExtendedHeuristicParameters.from_dict(v2b_raw["extended_parameters"]),
        V2CHydrationParameters.from_dict(v2c_raw["hydration_parameters"]),
    )


def audit_design(base_raw: dict, base: HeuristicParameters) -> dict:
    seeds = set(PILOT_SEEDS)
    audit = {
        "seed_source": "strategies.heuristic.splits.DEVELOPMENT_SEEDS[:3]",
        "pilot_seeds": list(PILOT_SEEDS),
        "development_seeds_declared": list(DEVELOPMENT_SEEDS),
        "validation_seeds_declared": list(VALIDATION_SEEDS),
        "final_test_seeds_declared": list(FINAL_TEST_SEEDS),
        "pilot_is_development_subset": seeds.issubset(DEVELOPMENT_SEEDS),
        "pilot_disjoint_from_validation": seeds.isdisjoint(VALIDATION_SEEDS),
        "pilot_disjoint_from_final_test": seeds.isdisjoint(FINAL_TEST_SEEDS),
        "v1_parameters_exact_round_trip": base.as_dict() == base_raw,
        "horizon_days": 168,
        "decision_days": 1,
        "difficulty": "normal",
        "enemies": "off",
        "fixed_start": True,
    }
    required = (
        "pilot_is_development_subset", "pilot_disjoint_from_validation",
        "pilot_disjoint_from_final_test", "v1_parameters_exact_round_trip",
    )
    if not all(audit[name] for name in required):
        raise RuntimeError(f"pilot integrity audit failed: {audit}")
    return audit


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("strategies/heuristic/results/v2c_initial_pilot"),
    )
    args = parser.parse_args(argv)
    directory = Path(__file__).resolve().parent
    paths, raw, base, extended, hydration = load_parameters(directory)
    base_raw, v2b_raw, v2c_raw = raw
    audit = audit_design(base_raw, base)
    cases = {
        "v2b": PolicyCase(
            "v2b", lambda: HeuristicV2B(base, extended),
            "simulator_full_v0.2",
            ("WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD",
             "EXPAND_FARM", "GATHER_WOOD"),
        ),
        "v2c": PolicyCase(
            "v2c", lambda: HeuristicV2C(base, extended, hydration),
            "simulator_full_v0.2",
            ("WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD",
             "EXPAND_FARM", "GATHER_WOOD"),
        ),
    }
    specs = tuple(PilotSpec(scenario, 168, tuple(PILOT_SEEDS))
                  for scenario in PILOT_SCENARIOS)
    planned = len(cases) * sum(len(spec.seeds) for spec in specs)
    if planned != EXPECTED_EPISODES:
        raise RuntimeError(f"expected {EXPECTED_EPISODES} episodes, got {planned}")

    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    episodes = []
    for spec in specs:
        for seed in spec.seeds:
            for case in cases.values():
                episodes.append(evaluate_case(case, spec, seed))
    metadata = {
        "pilot_status": "development_only_not_final_evaluation",
        "episode_count": planned,
        "seed_audit": audit,
        "python_version": platform.python_version(),
        "base_v1_parameters": base_raw,
        "v2b_extended_parameters": extended.as_dict(),
        "v2c_hydration_parameters": hydration.as_dict(),
        "parameter_files": {
            path.name: {"path": str(path), "sha256": _sha256(path)}
            for path in paths
        },
        "same_action_space": True,
        "observation_mode": "simulator_full_v0.2",
        "interpretation_warning": (
            "V2B and V2C share observations and action types; V2C changes BREW "
            "feasibility and scoring to use audited partial-batch mechanics."
        ),
        "dfhack_compatibility": "not confirmed for either extended policy",
    }
    result = {
        "schema_version": 1,
        "experiment": "heuristic_v2c_initial_paired_development_pilot",
        "metadata": metadata,
        "specs": [asdict(spec) for spec in specs],
        "episodes": episodes,
        "global_summary": summarize(episodes, ("policy",)),
        "scenario_summary": summarize(episodes, ("policy", "scenario")),
        "paired_comparison": paired_comparison(episodes, "v2b", "v2c"),
        "suite_wall_seconds": time.perf_counter() - wall_start,
        "suite_cpu_seconds": time.process_time() - cpu_start,
    }
    if len(episodes) != EXPECTED_EPISODES:
        raise RuntimeError("pilot did not produce exactly 24 episode records")
    args.output.mkdir(parents=True, exist_ok=True)
    write_json_atomic(args.output / "results.json", result)
    write_csv(args.output / "episodes.csv", episodes)
    print(json.dumps({
        "output": str(args.output / "results.json"),
        "episodes": len(episodes),
        "global_summary": result["global_summary"],
        "scenario_summary": result["scenario_summary"],
        "paired_comparison": result["paired_comparison"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
