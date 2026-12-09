"""Bounded, resumable parameter search support for the simulator-only V2C.

The module is standard-library only.  It never changes simulator mechanics:
verified recipe constants and work durations remain fixed.  Search axes cover
only policy thresholds, safety reserves, queue bounds, and score trade-offs.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import random
from statistics import mean, median
import sys
import time
import uuid

from dwarf_sim import SurvivalSimulator, make_config
from dwarf_sim.constants import DAYS_PER_YEAR

from strategies.heuristic.extended_policy import ExtendedHeuristicParameters
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.v2c_policy import HeuristicV2C, V2CHydrationParameters


SEARCH_SEED = 260607
DEFAULT_MAX_CONFIGS = 200
DEFAULT_MAX_SECONDS = 3 * 60 * 60
DEFAULT_TOP_K = 20
HARD_MAX_CONFIGS = 200
SCENARIOS = (
    "scarce_food",
    "scarce_drinks",
    "container_shortage",
    "combined_scarcity",
)


# Every range contains the original V2C value.  Recipe yield, maximum recipe
# input, and simulator work durations are mechanics and intentionally absent.
SEARCH_AXES = {
    "base.target_reserve_days": (28.0, 42.0, 56.0, 84.0),
    "base.critical_reserve_days": (7.0, 14.0, 21.0),
    "base.overproduction_factor": (1.10, 1.30, 1.50),
    "extended.food_target_reserve_days": (28.0, 42.0, 56.0),
    "extended.food_critical_reserve_days": (7.0, 14.0, 21.0),
    "extended.food_overproduction_factor": (1.10, 1.30, 1.50),
    "extended.max_pending_gather_food": (1, 2),
    "extended.max_pending_expand_farm": (1, 2),
    "extended.farm_capacity_margin": (1.00, 1.15, 1.30),
    "extended.wood_safety_stock": (0, 1, 2),
    "extended.queue_pressure_scale": (1.0, 2.0, 4.0),
    "hydration.food_safety_reserve_days": (7.0, 14.0, 21.0, 28.0),
    "hydration.prequeue_max_resource_wait_days": (1.0, 2.0, 4.0),
    "hydration.urgency_critical_share": (0.30, 0.45, 0.60),
}


RANGE_JUSTIFICATIONS = {
    "base.target_reserve_days": "one month through one 84-day season",
    "base.critical_reserve_days": "near the 8-day thirst threshold through early warning",
    "base.overproduction_factor": "10%, 30%, or 50% buffer above drink target",
    "extended.food_target_reserve_days": "one to two months of food coverage",
    "extended.food_critical_reserve_days": "brackets the 16-day starvation threshold",
    "extended.food_overproduction_factor": "bounded food-production buffer",
    "extended.max_pending_gather_food": "one or two jobs; V2B never needs a larger burst",
    "extended.max_pending_expand_farm": "one or two construction jobs to bound labor competition",
    "extended.farm_capacity_margin": "no margin, original 15%, or conservative 30%",
    "extended.wood_safety_stock": "zero to two logs for the observed barrel dependency",
    "extended.queue_pressure_scale": "strong, original, or relaxed queue-cost normalization",
    "hydration.food_safety_reserve_days": "below through above the 16-day hunger threshold",
    "hydration.prequeue_max_resource_wait_days": "1-4 days around harvest/brew work times",
    "hydration.urgency_critical_share": "30-60% emphasis on projected critical hydration",
}


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


_ACCESS_WINERRORS = {5, 32, 33}
_ACCESS_ERRNOS = {errno.EACCES, errno.EPERM, errno.EBUSY}


def _is_access_error(error: OSError) -> bool:
    return (isinstance(error, PermissionError)
            or getattr(error, "winerror", None) in _ACCESS_WINERRORS
            or getattr(error, "errno", None) in _ACCESS_ERRNOS)


def write_v2c_json_atomic(
    path: Path,
    value,
    *,
    max_attempts: int = 6,
    initial_delay_seconds: float = 0.05,
) -> None:
    """V2C-local atomic JSON write resilient to transient Windows locks."""
    if max_attempts < 1 or initial_delay_seconds < 0:
        raise ValueError("invalid atomic-write retry settings")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    temporary = path.with_name(
        f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    )
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        for attempt in range(max_attempts):
            try:
                os.replace(temporary, path)
                return
            except OSError as error:
                if not _is_access_error(error) or attempt + 1 >= max_attempts:
                    raise
                time.sleep(initial_delay_seconds * (2 ** attempt))
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass


def _write_leaderboard_nonfatal(
    leaderboard_path: Path,
    leaderboard: dict,
    checkpoint_path: Path,
    checkpoint: dict,
) -> bool:
    """Record access failures and continue only after a strict checkpoint save."""
    try:
        write_v2c_json_atomic(leaderboard_path, leaderboard)
        return True
    except OSError as error:
        if not _is_access_error(error):
            raise
        checkpoint["leaderboard_write_failures"] = (
            int(checkpoint.get("leaderboard_write_failures", 0)) + 1
        )
        checkpoint["last_leaderboard_write_error"] = {
            "type": type(error).__name__,
            "winerror": getattr(error, "winerror", None),
            "errno": getattr(error, "errno", None),
            "message": str(error),
        }
        print(
            "WARNING: leaderboard update failed after retries; continuing from "
            f"authoritative checkpoint: {error}",
            file=sys.stderr,
            flush=True,
        )
        # This write is intentionally strict.  A checkpoint failure must stop
        # the run rather than be hidden behind leaderboard recovery.
        write_v2c_json_atomic(checkpoint_path, checkpoint)
        return False


def candidate_hash(parameters: dict) -> str:
    return hashlib.sha256(canonical_json(parameters).encode("utf-8")).hexdigest()[:12]


def original_parameters(base: HeuristicParameters,
                        extended: ExtendedHeuristicParameters,
                        hydration: V2CHydrationParameters) -> dict:
    return {
        "base": base.as_dict(),
        "extended": extended.as_dict(),
        "hydration": hydration.as_dict(),
    }


def _set_path(parameters: dict, path: str, value) -> None:
    group, name = path.split(".", 1)
    parameters[group][name] = value
    if path == "hydration.urgency_critical_share":
        parameters["hydration"]["urgency_shortage_share"] = 1.0 - value


def validate_parameters(parameters: dict) -> tuple[
    HeuristicParameters, ExtendedHeuristicParameters, V2CHydrationParameters
]:
    return (
        HeuristicParameters.from_dict(parameters["base"]),
        ExtendedHeuristicParameters.from_dict(parameters["extended"]),
        V2CHydrationParameters.from_dict(parameters["hydration"]),
    )


def generate_candidate_plan(
    base: HeuristicParameters,
    extended: ExtendedHeuristicParameters,
    hydration: V2CHydrationParameters,
    *,
    max_configs: int,
    search_seed: int = SEARCH_SEED,
) -> list[dict]:
    """Return baseline first, followed by reproducible valid random candidates."""
    if max_configs < 1:
        raise ValueError("max_configs must be positive")
    baseline = original_parameters(base, extended, hydration)
    validate_parameters(baseline)
    result = [{
        "candidate_id": "v2c_original",
        "is_original_reference": True,
        "parameters": baseline,
    }]
    seen = {canonical_json(baseline)}
    rng = random.Random(search_seed)
    attempts = 0
    max_attempts = max(1000, max_configs * 200)
    while len(result) < max_configs and attempts < max_attempts:
        attempts += 1
        parameters = deepcopy(baseline)
        for path, values in SEARCH_AXES.items():
            _set_path(parameters, path, rng.choice(values))
        try:
            validate_parameters(parameters)
        except ValueError:
            continue
        key = canonical_json(parameters)
        if key in seen:
            continue
        seen.add(key)
        result.append({
            "candidate_id": "cfg_" + candidate_hash(parameters),
            "is_original_reference": False,
            "parameters": parameters,
        })
    if len(result) != max_configs:
        raise RuntimeError("could not generate requested number of unique valid candidates")
    return result


def _action_counts(action) -> Counter:
    actions = action if isinstance(action, list) else [action]
    return Counter(str(row.get("type", "UNKNOWN")) for row in actions
                   if isinstance(row, dict))


def evaluate_candidate_episode(candidate: dict, scenario: str, seed: int,
                               horizon_days: int) -> dict:
    """Run one episode and retain raw and exposure-normalized measurements."""
    base, extended, hydration = validate_parameters(candidate["parameters"])
    config = make_config(
        scenario,
        years=horizon_days / DAYS_PER_YEAR,
        seed=int(seed),
        decision_days=1,
        difficulty="normal",
        enemies="off",
        randomized_start=False,
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=True,
    )
    simulator = SurvivalSimulator(config)
    observation, _ = simulator.reset(seed=int(seed))
    policy = HeuristicV2C(base, extended, hydration)
    policy.reset(observation, config.as_dict())
    submitted = Counter()
    decisions = 0
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    while not simulator.terminated and not simulator.truncated:
        action = policy.act(observation)
        submitted.update(_action_counts(action))
        next_observation, reward, terminated, truncated, info = simulator.step(action)
        policy.observe_transition(
            observation, action, reward, next_observation,
            terminated, truncated, info,
        )
        observation = next_observation
        decisions += 1
    wall_seconds = time.perf_counter() - wall_start
    cpu_seconds = time.process_time() - cpu_start
    report = simulator.report()
    metrics = report["metrics"]
    final_jobs = report["final_state"]["production"]["jobs"]
    blocked = Counter(
        row["kind"] for row in final_jobs
        if row.get("status") in {"queued", "running", "waiting_worker"}
    )
    dwarf_days = max(1, int(metrics["dwarf_days_alive"]))
    material = dict(metrics["material_spent"])
    return {
        "episode_id": f"{candidate['candidate_id']}|{scenario}|{int(seed)}",
        "candidate_id": candidate["candidate_id"],
        "scenario": scenario,
        "seed": int(seed),
        "horizon_days": int(horizon_days),
        "survival_days": metrics["survival_objective_days"],
        "censored": bool(metrics["all_original_alive_at_horizon"]),
        "first_death_cause": report["outcome"]["first_death_cause"],
        "dwarf_days_alive": dwarf_days,
        "food_unmet_dwarf_days": metrics["food_unmet_dwarf_days"],
        "hydration_unmet_dwarf_days": metrics["hydration_unmet_dwarf_days"],
        "food_unmet_rate": metrics["food_unmet_dwarf_days"] / dwarf_days,
        "hydration_unmet_rate": metrics["hydration_unmet_dwarf_days"] / dwarf_days,
        "food_produced": metrics["food_produced"],
        "drinks_produced": metrics["drinks_produced"],
        "plants_harvested": metrics["plants_harvested"],
        "plants_brewed": metrics["plants_brewed"],
        "wood_gathered": metrics["wood_gathered"],
        "barrels_made": metrics["barrels_made"],
        "material_spent": material,
        "investments_completed": dict(metrics["investments_completed"]),
        "jobs_completed": dict(metrics["jobs_completed"]),
        "actions_submitted": dict(sorted(submitted.items())),
        "actions_rejected": metrics["actions_rejected"],
        "blocked_orders_end": dict(sorted(blocked.items())),
        "blocked_orders_end_total": sum(blocked.values()),
        "decisions": decisions,
        "wall_seconds": wall_seconds,
        "cpu_seconds": cpu_seconds,
    }


def summarize_candidate(episodes: list[dict]) -> dict:
    if not episodes:
        raise ValueError("cannot summarize an empty candidate")
    exposure = max(1, sum(row["dwarf_days_alive"] for row in episodes))
    investments = sum(sum(row["investments_completed"].values()) for row in episodes)
    material_totals = {
        kind: sum(row["material_spent"].get(kind, 0) for row in episodes)
        for kind in ("PLANT", "WOOD", "STONE", "SEEDS")
    }
    return {
        "episodes": len(episodes),
        "survival_days_mean": mean(row["survival_days"] for row in episodes),
        "survival_days_median": median(row["survival_days"] for row in episodes),
        "horizon_count": sum(row["censored"] for row in episodes),
        "horizon_fraction": mean(row["censored"] for row in episodes),
        "dwarf_days_exposure": exposure,
        "hydration_unmet_total": sum(row["hydration_unmet_dwarf_days"] for row in episodes),
        "hydration_unmet_rate": (
            sum(row["hydration_unmet_dwarf_days"] for row in episodes) / exposure
        ),
        "food_unmet_total": sum(row["food_unmet_dwarf_days"] for row in episodes),
        "food_unmet_rate": (
            sum(row["food_unmet_dwarf_days"] for row in episodes) / exposure
        ),
        "actions_rejected_total": sum(row["actions_rejected"] for row in episodes),
        "blocked_orders_end_total": sum(row["blocked_orders_end_total"] for row in episodes),
        "plants_spent_total": material_totals["PLANT"],
        "plants_spent_per_dwarf_day": material_totals["PLANT"] / exposure,
        "wood_spent_total": material_totals["WOOD"],
        "wood_spent_per_dwarf_day": material_totals["WOOD"] / exposure,
        "stone_spent_total": material_totals["STONE"],
        "stone_spent_per_dwarf_day": material_totals["STONE"] / exposure,
        "seeds_spent_total": material_totals["SEEDS"],
        "investments_completed_total": investments,
        "investments_per_episode": investments / len(episodes),
        "food_produced_total": sum(row["food_produced"] for row in episodes),
        "drinks_produced_total": sum(row["drinks_produced"] for row in episodes),
        "wall_seconds_total": sum(row["wall_seconds"] for row in episodes),
        "cpu_seconds_total": sum(row["cpu_seconds"] for row in episodes),
    }


def lexicographic_rank_key(summary: dict) -> tuple:
    """Ascending key matching the preregistered scientific priorities."""
    return (
        -summary["survival_days_mean"],
        -summary["horizon_fraction"],
        summary["hydration_unmet_rate"],
        summary["food_unmet_rate"],
        summary["actions_rejected_total"],
        summary["blocked_orders_end_total"],
        summary["plants_spent_per_dwarf_day"],
        summary["wood_spent_per_dwarf_day"],
        summary["stone_spent_per_dwarf_day"],
        summary["investments_per_episode"],
        summary["cpu_seconds_total"],
    )


def _write_jsonl(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(canonical_json(row) + "\n")


def build_leaderboard(checkpoint: dict, *, top_k: int = DEFAULT_TOP_K) -> dict:
    complete = []
    for candidate_id, record in checkpoint["configurations"].items():
        if not record.get("complete"):
            continue
        complete.append({
            "candidate_id": candidate_id,
            "is_original_reference": record["is_original_reference"],
            "parameters": record["parameters"],
            "summary": record["summary"],
            "rank_vector": list(lexicographic_rank_key(record["summary"])),
        })
    complete.sort(key=lambda row: (tuple(row["rank_vector"]), row["candidate_id"]))
    return {
        "schema_version": 1,
        "ranking": "lexicographic_v2c_v1",
        "completed_configurations": len(complete),
        "top_k": min(top_k, len(complete)),
        "top": complete[:top_k],
    }


def make_manifest(*, phase: str, candidates: list[dict], scenarios: tuple[str, ...],
                  seeds: tuple[int, ...], horizon_days: int, search_seed: int,
                  max_seconds: float, top_k: int, seed_audit: dict) -> dict:
    if len(candidates) > HARD_MAX_CONFIGS:
        raise ValueError(f"at most {HARD_MAX_CONFIGS} configurations are allowed")
    if max_seconds > DEFAULT_MAX_SECONDS:
        raise ValueError("time limit cannot exceed three hours")
    if top_k > DEFAULT_TOP_K:
        raise ValueError(f"at most the best {DEFAULT_TOP_K} configurations are kept")
    return {
        "schema_version": 1,
        "experiment": "v2c_bounded_parameter_search",
        "phase": phase,
        "search_seed": search_seed,
        "time_limit_seconds": max_seconds,
        "top_k": top_k,
        "scenarios": list(scenarios),
        "seeds": list(seeds),
        "horizon_days": horizon_days,
        "decision_days": 1,
        "difficulty": "normal",
        "enemies": "off",
        "randomized_start": False,
        "seed_audit": seed_audit,
        "search_axes": {key: list(value) for key, value in SEARCH_AXES.items()},
        "range_justifications": RANGE_JUSTIFICATIONS,
        "candidate_plan": candidates,
    }


def initialize_checkpoint(manifest: dict) -> dict:
    return {
        "schema_version": 1,
        "status": "ready",
        "elapsed_wall_seconds": 0.0,
        "completed_episode_count": 0,
        "configurations": {
            row["candidate_id"]: {
                "is_original_reference": row["is_original_reference"],
                "parameters": row["parameters"],
                "episodes": {},
                "complete": False,
                "summary": None,
            }
            for row in manifest["candidate_plan"]
        },
    }


def execute_plan(
    output: Path,
    manifest: dict,
    *,
    resume: bool,
    evaluator=evaluate_candidate_episode,
    episode_limit: int | None = None,
) -> dict:
    """Execute incrementally; completed episode keys are never rerun on resume."""
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    checkpoint_path = output / "checkpoint.json"
    leaderboard_path = output / "leaderboard.json"
    episodes_path = output / "episodes.jsonl"
    if resume:
        if not manifest_path.exists() or not checkpoint_path.exists():
            raise FileNotFoundError("resume requires manifest.json and checkpoint.json")
        stored_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if canonical_json(stored_manifest) != canonical_json(manifest):
            raise ValueError("resume manifest does not match the original experiment")
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    else:
        if manifest_path.exists() or checkpoint_path.exists():
            raise FileExistsError("output already contains a search; use --resume")
        checkpoint = initialize_checkpoint(manifest)
        write_v2c_json_atomic(manifest_path, manifest)
        write_v2c_json_atomic(checkpoint_path, checkpoint)

    required_per_candidate = len(manifest["scenarios"]) * len(manifest["seeds"])
    time_limit = float(manifest["time_limit_seconds"])
    session_start = time.perf_counter()
    prior_elapsed = float(checkpoint.get("elapsed_wall_seconds", 0.0))
    evaluated_this_call = 0
    incremental_leaderboard_enabled = True
    checkpoint["status"] = "running"
    write_v2c_json_atomic(checkpoint_path, checkpoint)
    try:
        stop = False
        for planned in manifest["candidate_plan"]:
            record = checkpoint["configurations"][planned["candidate_id"]]
            for scenario in manifest["scenarios"]:
                for seed in manifest["seeds"]:
                    episode_id = f"{planned['candidate_id']}|{scenario}|{int(seed)}"
                    if episode_id in record["episodes"]:
                        continue
                    elapsed = prior_elapsed + (time.perf_counter() - session_start)
                    if elapsed >= time_limit:
                        checkpoint["status"] = "time_limit"
                        stop = True
                        break
                    if episode_limit is not None and evaluated_this_call >= episode_limit:
                        checkpoint["status"] = "interrupted_for_test"
                        stop = True
                        break
                    row = evaluator(planned, scenario, int(seed), manifest["horizon_days"])
                    if row["episode_id"] != episode_id:
                        raise ValueError("evaluator returned an unexpected episode_id")
                    record["episodes"][episode_id] = row
                    evaluated_this_call += 1
                    checkpoint["completed_episode_count"] = sum(
                        len(item["episodes"])
                        for item in checkpoint["configurations"].values()
                    )
                    checkpoint["elapsed_wall_seconds"] = (
                        prior_elapsed + time.perf_counter() - session_start
                    )
                    if len(record["episodes"]) == required_per_candidate:
                        record["complete"] = True
                        record["summary"] = summarize_candidate(
                            list(record["episodes"].values())
                        )
                    write_v2c_json_atomic(checkpoint_path, checkpoint)
                    _write_jsonl(episodes_path, row)
                    if incremental_leaderboard_enabled:
                        incremental_leaderboard_enabled = _write_leaderboard_nonfatal(
                            leaderboard_path,
                            build_leaderboard(checkpoint, top_k=manifest["top_k"]),
                            checkpoint_path,
                            checkpoint,
                        )
                if stop:
                    break
            if stop:
                break
        if not stop:
            checkpoint["status"] = "complete"
    except KeyboardInterrupt:
        checkpoint["status"] = "interrupted_by_user"
    finally:
        checkpoint["elapsed_wall_seconds"] = (
            prior_elapsed + time.perf_counter() - session_start
        )
        write_v2c_json_atomic(checkpoint_path, checkpoint)
        leaderboard = build_leaderboard(checkpoint, top_k=manifest["top_k"])
        leaderboard_saved = _write_leaderboard_nonfatal(
            leaderboard_path, leaderboard, checkpoint_path, checkpoint
        )
        write_v2c_json_atomic(output / "summary.json", {
            "schema_version": 1,
            "status": checkpoint["status"],
            "completed_episode_count": checkpoint["completed_episode_count"],
            "completed_configurations": leaderboard["completed_configurations"],
            "planned_configurations": len(manifest["candidate_plan"]),
            "elapsed_wall_seconds": checkpoint["elapsed_wall_seconds"],
            "leaderboard": str(leaderboard_path),
            "leaderboard_write_succeeded": leaderboard_saved,
            "leaderboard_write_failures": checkpoint.get(
                "leaderboard_write_failures", 0
            ),
            "checkpoint": str(checkpoint_path),
        })
    return checkpoint
