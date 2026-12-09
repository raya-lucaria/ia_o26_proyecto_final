"""CLI for the bounded, resumable V2C parameter search."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from strategies.heuristic.extended_policy import ExtendedHeuristicParameters
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.splits import (
    DEVELOPMENT_SEEDS,
    FINAL_TEST_SEEDS,
    VALIDATION_SEEDS,
)
from strategies.heuristic.v2c_optimization import (
    DEFAULT_MAX_CONFIGS,
    DEFAULT_MAX_SECONDS,
    DEFAULT_TOP_K,
    HARD_MAX_CONFIGS,
    SCENARIOS,
    SEARCH_SEED,
    execute_plan,
    generate_candidate_plan,
    make_manifest,
)
from strategies.heuristic.v2c_policy import V2CHydrationParameters


def load_originals(directory: Path):
    base = HeuristicParameters.from_dict(json.loads(
        (directory / "selected_parameters_v1.json").read_text(encoding="utf-8")
    ))
    extended_raw = json.loads(
        (directory / "v2_pilot_parameters.json").read_text(encoding="utf-8")
    )
    hydration_raw = json.loads(
        (directory / "v2c_pilot_parameters.json").read_text(encoding="utf-8")
    )
    return (
        base,
        ExtendedHeuristicParameters.from_dict(extended_raw["extended_parameters"]),
        V2CHydrationParameters.from_dict(hydration_raw["hydration_parameters"]),
    )


def seed_audit(phase: str, seeds: tuple[int, ...]) -> dict:
    chosen = set(seeds)
    audit = {
        "phase": phase,
        "development_seeds": list(DEVELOPMENT_SEEDS),
        "validation_seeds": list(VALIDATION_SEEDS),
        "final_test_seeds": list(FINAL_TEST_SEEDS),
        "chosen_seeds": list(seeds),
        "disjoint_from_final_test": chosen.isdisjoint(FINAL_TEST_SEEDS),
        "development_validation_disjoint": set(DEVELOPMENT_SEEDS).isdisjoint(
            VALIDATION_SEEDS
        ),
    }
    expected = DEVELOPMENT_SEEDS if phase == "development" else VALIDATION_SEEDS
    audit["chosen_from_declared_phase"] = chosen.issubset(expected)
    if not all((audit["disjoint_from_final_test"],
                audit["development_validation_disjoint"],
                audit["chosen_from_declared_phase"])):
        raise RuntimeError(f"seed audit failed: {audit}")
    return audit


def candidates_from_leaderboard(path: Path, max_configs: int) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    top = data.get("top", [])
    if not top:
        raise ValueError("candidate leaderboard has no completed configurations")
    return [{
        "candidate_id": row["candidate_id"],
        "is_original_reference": row.get("is_original_reference", False),
        "parameters": row["parameters"],
    } for row in top[:max_configs]]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("strategies/heuristic/results/v2c_optimization"))
    parser.add_argument("--phase", choices=("development", "validation"),
                        default="development")
    parser.add_argument("--candidate-file", type=Path,
                        help="development leaderboard required for validation")
    parser.add_argument("--max-configs", type=int, default=DEFAULT_MAX_CONFIGS)
    parser.add_argument("--max-seconds", type=float, default=DEFAULT_MAX_SECONDS)
    parser.add_argument("--search-seed", type=int, default=SEARCH_SEED)
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--smoke", action="store_true",
                        help="2 configs, 1 seed, 14 days, all four scenarios")
    args = parser.parse_args(argv)
    if args.max_configs < 1 or args.max_seconds <= 0 or args.top_k < 1:
        parser.error("limits must be positive")
    if args.max_configs > HARD_MAX_CONFIGS:
        parser.error(f"--max-configs cannot exceed {HARD_MAX_CONFIGS}")
    if args.max_seconds > DEFAULT_MAX_SECONDS:
        parser.error("--max-seconds cannot exceed 10800 (three hours)")
    if args.top_k > DEFAULT_TOP_K:
        parser.error(f"--top-k cannot exceed {DEFAULT_TOP_K}")
    if args.phase == "validation" and args.candidate_file is None and not args.resume:
        parser.error("--candidate-file is required for a new validation run")
    if args.smoke and (args.phase != "development" or args.resume):
        parser.error("--smoke is only for a new development run")

    if args.resume:
        manifest_path = args.output / "manifest.json"
        if not manifest_path.exists():
            parser.error("--resume requires an existing manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        directory = Path(__file__).resolve().parent
        base, extended, hydration = load_originals(directory)
        if args.phase == "development":
            max_configs = min(args.max_configs, 2) if args.smoke else args.max_configs
            candidates = generate_candidate_plan(
                base, extended, hydration,
                max_configs=max_configs,
                search_seed=args.search_seed,
            )
            seeds = (DEVELOPMENT_SEEDS[0],) if args.smoke else tuple(DEVELOPMENT_SEEDS)
        else:
            candidates = candidates_from_leaderboard(
                args.candidate_file, args.max_configs
            )
            seeds = tuple(VALIDATION_SEEDS)
        horizon = 14 if args.smoke else 168
        max_seconds = min(args.max_seconds, 120.0) if args.smoke else args.max_seconds
        manifest = make_manifest(
            phase=args.phase,
            candidates=candidates,
            scenarios=SCENARIOS,
            seeds=seeds,
            horizon_days=horizon,
            search_seed=args.search_seed,
            max_seconds=max_seconds,
            top_k=args.top_k,
            seed_audit=seed_audit(args.phase, seeds),
        )
        manifest["smoke_test"] = bool(args.smoke)

    checkpoint = execute_plan(args.output, manifest, resume=args.resume)
    summary = json.loads((args.output / "summary.json").read_text(encoding="utf-8"))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 130 if checkpoint["status"] == "interrupted_by_user" else 0


if __name__ == "__main__":
    raise SystemExit(main())
