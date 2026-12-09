"""Independent, checkpointed final evaluation for the frozen V2C policy."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time

from dwarf_sim.config import DIFFICULTIES, SCENARIOS

from strategies.heuristic.extended_policy import ExtendedHeuristicParameters
from strategies.heuristic.final_v2c import (
    FINAL_CANDIDATE_ID,
    FINAL_PARAMETER_SHA256,
    load_final_parameters,
)
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.v2c_optimization import (
    _is_access_error,
    canonical_json,
    write_v2c_json_atomic,
)
from strategies.heuristic.v2c_policy import V2CHydrationParameters
from strategies.heuristic.v2c_research import evaluate_trajectory, sha256_file


POLICY_IDS = ("v2c_optimized_final", "v2c_original", "v1_selected_portable")


def load_final_protocol(path: Path) -> dict:
    protocol = json.loads(path.read_text(encoding="utf-8"))
    if protocol.get("status") != "frozen_before_execution":
        raise ValueError("final protocol must be frozen before execution")
    if protocol.get("purpose") != "independent_final_evaluation_not_for_parameter_selection":
        raise ValueError("final protocol purpose is invalid")
    spec = protocol["experiment"]
    if tuple(spec["policies"]) != POLICY_IDS:
        raise ValueError("unexpected final policy set")
    expected = (len(spec["policies"]) * len(spec["scenarios"])
                * len(spec["seeds"]) * len(spec["difficulties"]))
    if expected != spec["expected_episodes"] or expected != 360:
        raise ValueError("final protocol must contain exactly 360 episodes")
    if any(scenario not in SCENARIOS for scenario in spec["scenarios"]):
        raise ValueError("unknown final scenario")
    if any(difficulty not in DIFFICULTIES for difficulty in spec["difficulties"]):
        raise ValueError("unknown final difficulty")
    reserved = set(protocol["seed_audit"]["reserved_final_seeds"])
    if reserved != set(spec["seeds"]) or len(reserved) != 10:
        raise ValueError("final seed reservation differs from experiment seeds")
    used = set()
    for low, high in protocol["seed_audit"]["known_executed_ranges"]:
        used.update(range(int(low), int(high) + 1))
    if not reserved.isdisjoint(used):
        raise ValueError("final seeds overlap a previously executed range")
    if int(protocol["seed_audit"]["smoke_seed"]) in reserved:
        raise ValueError("smoke seed overlaps final seeds")
    if protocol.get("selected_candidate_id") != FINAL_CANDIDATE_ID:
        raise ValueError("selected final candidate changed")
    if protocol.get("selected_parameter_sha256") != FINAL_PARAMETER_SHA256:
        raise ValueError("selected final parameter hash changed")
    heuristic_dir = Path(__file__).resolve().parent
    for name, expected_hash in protocol["parameter_artifacts"].items():
        if sha256_file(heuristic_dir / name) != expected_hash:
            raise ValueError(f"versioned parameter artifact changed: {name}")
    return protocol


def load_policy_parameters() -> tuple[dict[str, dict], dict]:
    heuristic_dir = Path(__file__).resolve().parent
    v1 = json.loads((heuristic_dir / "selected_parameters_v1.json").read_text(
        encoding="utf-8"
    ))
    extended_document = json.loads((heuristic_dir / "v2_pilot_parameters.json").read_text(
        encoding="utf-8"
    ))
    hydration_document = json.loads((
        heuristic_dir / "v2c_pilot_parameters.json"
    ).read_text(encoding="utf-8"))
    HeuristicParameters.from_dict(v1)
    original = {
        "base": v1,
        "extended": extended_document["extended_parameters"],
        "hydration": hydration_document["hydration_parameters"],
    }
    ExtendedHeuristicParameters.from_dict(original["extended"])
    V2CHydrationParameters.from_dict(original["hydration"])
    optimized = load_final_parameters()
    return {
        "v2c_optimized_final": optimized,
        "v2c_original": original,
    }, v1


def build_tasks(protocol: dict, *, smoke: bool) -> list[dict]:
    spec = protocol["experiment"]
    scenarios = spec["scenarios"][:1] if smoke else spec["scenarios"]
    seeds = [protocol["seed_audit"]["smoke_seed"]] if smoke else spec["seeds"]
    difficulties = ["normal"] if smoke else spec["difficulties"]
    horizon = 14 if smoke else int(spec["horizon_days"])
    tasks = []
    for policy_id in spec["policies"]:
        candidate_id = {
            "v2c_optimized_final": FINAL_CANDIDATE_ID,
            "v2c_original": "v2c_original",
            "v1_selected_portable": "v1_selected_portable",
        }[policy_id]
        for scenario in scenarios:
            for seed in seeds:
                for difficulty in difficulties:
                    episode_id = (
                        f"FINAL|{policy_id}|{scenario}|{seed}|{difficulty}|{horizon}"
                    )
                    tasks.append({
                        "episode_id": episode_id,
                        "policy_id": policy_id,
                        "candidate_id": candidate_id,
                        "scenario": scenario,
                        "seed": int(seed),
                        "difficulty": difficulty,
                        "horizon": horizon,
                    })
    return tasks


def _initialize_checkpoint() -> dict:
    return {
        "schema_version": 1,
        "status": "ready",
        "completed_episode_count": 0,
        "elapsed_wall_seconds": 0.0,
        "episodes": {},
        "derived_view_write_failures": 0,
    }


def _progress(checkpoint: dict, expected: int) -> dict:
    return {
        "status": checkpoint["status"],
        "completed_episode_count": checkpoint["completed_episode_count"],
        "expected_episode_count": expected,
        "elapsed_wall_seconds": checkpoint["elapsed_wall_seconds"],
        "checkpoint_is_authoritative": True,
    }


def _write_progress_nonfatal(
    progress_path: Path, checkpoint_path: Path, checkpoint: dict, expected: int,
) -> None:
    try:
        write_v2c_json_atomic(progress_path, _progress(checkpoint, expected))
    except OSError as error:
        if not _is_access_error(error):
            raise
        checkpoint["derived_view_write_failures"] += 1
        checkpoint["last_derived_view_write_error"] = str(error)
        print(
            f"WARNING: final progress update failed; checkpoint is authoritative: {error}",
            file=sys.stderr,
            flush=True,
        )
        write_v2c_json_atomic(checkpoint_path, checkpoint)


def execute_final_evaluation(
    *, output: Path, protocol_path: Path, resume: bool, smoke: bool = False,
    episode_limit: int | None = None, evaluator=evaluate_trajectory,
) -> dict:
    protocol = load_final_protocol(protocol_path)
    v2c_parameters, v1_parameters = load_policy_parameters()
    tasks = build_tasks(protocol, smoke=smoke)
    expected = len(tasks)
    if not smoke and expected != 360:
        raise ValueError("full final evaluation must contain 360 tasks")
    manifest = {
        "schema_version": 1,
        "experiment": "v2c_independent_final_evaluation",
        "protocol": protocol,
        "protocol_sha256": sha256_file(protocol_path),
        "smoke_test": bool(smoke),
        "expected_episode_count": expected,
        "frozen_v2c_parameters": v2c_parameters,
        "v1_selected_parameters": v1_parameters,
        "checkpoint_is_authoritative": True,
    }
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    checkpoint_path = output / "checkpoint.json"
    progress_path = output / "progress.json"
    if resume:
        if not manifest_path.exists() or not checkpoint_path.exists():
            raise FileNotFoundError("resume requires manifest.json and checkpoint.json")
        stored = json.loads(manifest_path.read_text(encoding="utf-8"))
        if canonical_json(stored) != canonical_json(manifest):
            raise ValueError("resume manifest differs from frozen final evaluation")
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    else:
        if manifest_path.exists() or checkpoint_path.exists():
            raise FileExistsError("output exists; use --resume")
        checkpoint = _initialize_checkpoint()
        write_v2c_json_atomic(manifest_path, manifest)
        write_v2c_json_atomic(checkpoint_path, checkpoint)

    prior_elapsed = float(checkpoint.get("elapsed_wall_seconds", 0.0))
    session_start = time.perf_counter()
    evaluated = 0
    checkpoint["status"] = "running"
    write_v2c_json_atomic(checkpoint_path, checkpoint)
    try:
        for task in tasks:
            if task["episode_id"] in checkpoint["episodes"]:
                continue
            if episode_limit is not None and evaluated >= episode_limit:
                checkpoint["status"] = "interrupted_for_test"
                break
            parameters = v2c_parameters.get(task["policy_id"])
            rows = evaluator(
                phase="FINAL",
                policy_id=task["policy_id"],
                candidate_id=task["candidate_id"],
                parameters=parameters,
                v1_parameters=v1_parameters,
                scenario=task["scenario"],
                seed=task["seed"],
                difficulty=task["difficulty"],
                horizons=(task["horizon"],),
                ablation=None,
            )
            if len(rows) != 1 or rows[0]["episode_id"] != task["episode_id"]:
                raise ValueError("final evaluator returned an unexpected episode")
            checkpoint["episodes"][task["episode_id"]] = rows[0]
            checkpoint["completed_episode_count"] = len(checkpoint["episodes"])
            checkpoint["elapsed_wall_seconds"] = prior_elapsed + (
                time.perf_counter() - session_start
            )
            evaluated += 1
            write_v2c_json_atomic(checkpoint_path, checkpoint)
            _write_progress_nonfatal(
                progress_path, checkpoint_path, checkpoint, expected
            )
        else:
            checkpoint["status"] = "complete"
    except KeyboardInterrupt:
        checkpoint["status"] = "interrupted_by_user"
    finally:
        checkpoint["elapsed_wall_seconds"] = prior_elapsed + (
            time.perf_counter() - session_start
        )
        write_v2c_json_atomic(checkpoint_path, checkpoint)
        _write_progress_nonfatal(progress_path, checkpoint_path, checkpoint, expected)
    return checkpoint
