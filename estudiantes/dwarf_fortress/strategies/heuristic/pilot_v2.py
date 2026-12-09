"""Run the fixed 60-episode paired development pilot for V2A and V2B."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform

from dwarf_sim.policies import WaitPolicy
from dwarf_sim.portable import PortableThresholdPolicy

from strategies.heuristic.extended_evaluation import PilotSpec, PolicyCase, run_pilot
from strategies.heuristic.extended_policy import (
    ExtendedHeuristicParameters,
    HeuristicV2A,
    HeuristicV2B,
)
from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters
from strategies.heuristic.splits import (
    DEVELOPMENT_SEEDS,
    FINAL_TEST_SEEDS,
    VALIDATION_SEEDS,
)


PILOT_SCENARIOS = (
    "scarce_food",
    "scarce_drinks",
    "container_shortage",
    "combined_scarcity",
)
PILOT_SEEDS = DEVELOPMENT_SEEDS[:3]
EXPECTED_EPISODES = 60


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_fixed_parameters(directory: Path):
    base_path = directory / "selected_parameters_v1.json"
    extension_path = directory / "v2_pilot_parameters.json"
    base_raw = json.loads(base_path.read_text(encoding="utf-8"))
    extension_raw = json.loads(extension_path.read_text(encoding="utf-8"))
    base = HeuristicParameters.from_dict(base_raw)
    extension = ExtendedHeuristicParameters.from_dict(
        extension_raw["extended_parameters"]
    )
    return base_path, extension_path, base_raw, extension_raw, base, extension


def audit_design(base_raw: dict, base: HeuristicParameters) -> dict:
    seeds = set(PILOT_SEEDS)
    audit = {
        "seed_source": "strategies.heuristic.splits.DEVELOPMENT_SEEDS[:3]",
        "development_seeds_declared": list(DEVELOPMENT_SEEDS),
        "pilot_seeds": list(PILOT_SEEDS),
        "validation_seeds_declared": list(VALIDATION_SEEDS),
        "final_test_seeds_declared": list(FINAL_TEST_SEEDS),
        "pilot_is_development_subset": seeds.issubset(DEVELOPMENT_SEEDS),
        "pilot_disjoint_from_validation": seeds.isdisjoint(VALIDATION_SEEDS),
        "pilot_disjoint_from_final_test": seeds.isdisjoint(FINAL_TEST_SEEDS),
        "v1_parameters_exact_round_trip": base.as_dict() == base_raw,
        "v1_observation_mode": "portable_v1",
        "v1_action_space": ["WAIT", "BREW", "MAKE_BARREL"],
        "daily_decision_cadence": True,
        "fixed_start": True,
        "difficulty": "normal",
        "enemies": "off",
        "horizon_days": 168,
    }
    if not all((audit["pilot_is_development_subset"],
                audit["pilot_disjoint_from_validation"],
                audit["pilot_disjoint_from_final_test"],
                audit["v1_parameters_exact_round_trip"])):
        raise RuntimeError(f"pilot integrity audit failed: {audit}")
    return audit


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("strategies/heuristic/results/v2_initial_pilot"),
    )
    args = parser.parse_args(argv)
    directory = Path(__file__).resolve().parent
    (base_path, extension_path, base_raw, extension_raw,
     base, extension) = load_fixed_parameters(directory)
    audit = audit_design(base_raw, base)
    cases = {
        "wait": PolicyCase(
            "wait", WaitPolicy, "portable_v1", ("WAIT",),
        ),
        "portable_threshold": PolicyCase(
            "portable_threshold", PortableThresholdPolicy, "portable_v1",
            ("WAIT", "BREW", "MAKE_BARREL"),
        ),
        "v1": PolicyCase(
            "v1", lambda: AdaptiveScorePolicy(base), "portable_v1",
            ("WAIT", "BREW", "MAKE_BARREL"),
        ),
        "v2a": PolicyCase(
            "v2a", lambda: HeuristicV2A(base, extension),
            "simulator_full_v0.2",
            ("WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD"),
        ),
        "v2b": PolicyCase(
            "v2b", lambda: HeuristicV2B(base, extension),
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
    metadata = {
        "pilot_status": "development_only_not_final_evaluation",
        "episode_count": planned,
        "seed_audit": audit,
        "python_version": platform.python_version(),
        "base_v1_parameters": base_raw,
        "extended_parameters": extension.as_dict(),
        "parameter_files": {
            "selected_parameters_v1": str(base_path),
            "selected_parameters_v1_sha256": _sha256(base_path),
            "v2_pilot_parameters": str(extension_path),
            "v2_pilot_parameters_sha256": _sha256(extension_path),
        },
        "interfaces": {
            name: {
                "observation_mode": case.observation_mode,
                "action_space": list(case.action_space),
            }
            for name, case in cases.items()
        },
        "interpretation_warning": (
            "Action spaces and observation contracts differ. Survival changes "
            "cannot be attributed automatically to the score formula alone."
        ),
        "dfhack_compatibility": {
            "v1": "portable schema only; action execution remains unimplemented",
            "v2a": "not confirmed; requires extended simulator observations/actions",
            "v2b": "not confirmed; requires extended simulator observations/actions",
        },
    }
    result = run_pilot(cases, specs, metadata=metadata, output=args.output)
    if len(result["episodes"]) != EXPECTED_EPISODES:
        raise RuntimeError("pilot did not produce exactly 60 episode records")
    print(json.dumps({
        "output": str(args.output / "results.json"),
        "episodes": len(result["episodes"]),
        "global_summary": result["global_summary"],
        "paired_comparisons": result["paired_comparisons"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
