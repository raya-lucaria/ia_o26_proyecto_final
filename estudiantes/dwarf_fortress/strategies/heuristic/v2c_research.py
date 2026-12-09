"""Frozen, resumable V2C selection experiments over the unchanged simulator.

The optimization checkpoint and this module's checkpoint are authoritative.
Derived views may be regenerated and are never allowed to hide a failed
authoritative checkpoint write.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys
import time

from dwarf_sim import SurvivalSimulator, make_config
from dwarf_sim.config import DIFFICULTIES
from dwarf_sim.constants import DAYS_PER_YEAR
from dwarf_sim.portable import PortableSimulator

from strategies.heuristic.policy import AdaptiveScorePolicy, HeuristicParameters
from strategies.heuristic.v2c_optimization import (
    _is_access_error,
    build_leaderboard,
    canonical_json,
    lexicographic_rank_key,
    summarize_candidate,
    validate_parameters,
    write_v2c_json_atomic,
)
from strategies.heuristic.v2c_policy import HeuristicV2C


PHASES = ("A", "B", "C", "D")
ABLATIONS = (
    "urgency",
    "future_benefit",
    "resource_cost",
    "overproduction",
)
V2C_ACTION_SPACE = (
    "WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM",
    "GATHER_WOOD",
)
V1_ACTION_SPACE = ("WAIT", "BREW", "MAKE_BARREL")


class ResearchTimeLimit(RuntimeError):
    """Internal signal used to stop before exceeding the accumulated budget."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parameter_sha256(parameters: dict) -> str:
    return hashlib.sha256(canonical_json(parameters).encode("utf-8")).hexdigest()


def load_protocol(path: Path) -> dict:
    protocol = json.loads(path.read_text(encoding="utf-8"))
    if protocol.get("status") != "frozen_before_execution":
        raise ValueError("research protocol must be frozen before execution")
    if protocol.get("common", {}).get("time_limit_seconds_accumulated") > 10800:
        raise ValueError("research budget cannot exceed three accumulated hours")
    experiments = protocol.get("experiments", {})
    if tuple(experiments) != PHASES:
        raise ValueError("protocol must declare phases A, B, C, D in order")
    seed_groups = {
        phase: set(experiments[phase]["seeds"]) for phase in PHASES
    }
    seed_groups["final"] = set(protocol["reserved_final_test"]["seeds"])
    names = tuple(seed_groups)
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            if not seed_groups[left].isdisjoint(seed_groups[right]):
                raise ValueError(f"seed collision between {left} and {right}")
    historical = protocol["historical_seed_audit"]
    used = set(historical.get("used_exact_outside_ranges", []))
    for low, high in historical.get("used_ranges", []):
        used.update(range(int(low), int(high) + 1))
    for name, chosen in seed_groups.items():
        if not chosen.isdisjoint(used):
            raise ValueError(f"{name} seeds overlap historical seeds")
    for difficulty in experiments["D"]["difficulties"]:
        if difficulty not in DIFFICULTIES or difficulty == "normal":
            raise ValueError(f"invalid additional difficulty: {difficulty}")
    if protocol["reserved_final_test"].get("status") != (
        "reserved_not_to_execute_or_use_for_selection"
    ):
        raise ValueError("final seeds are not explicitly reserved")
    return protocol


def audit_optimization(directory: Path, protocol: dict) -> dict:
    """Verify the completed optimizer without changing any source artifact."""
    source = protocol["optimization_source"]
    for name, expected_hash in source["sha256"].items():
        path = directory / name
        actual = sha256_file(path)
        if actual.lower() != expected_hash.lower():
            raise ValueError(f"optimization artifact changed: {name}")

    checkpoint = json.loads((directory / "checkpoint.json").read_text(
        encoding="utf-8"
    ))
    manifest = json.loads((directory / "manifest.json").read_text(
        encoding="utf-8"
    ))
    stored_leaderboard = json.loads((directory / "leaderboard.json").read_text(
        encoding="utf-8"
    ))
    configurations = checkpoint["configurations"]
    complete = {
        candidate_id: row for candidate_id, row in configurations.items()
        if row.get("complete")
    }
    episodes = [
        episode
        for record in configurations.values()
        for episode in record.get("episodes", {}).values()
    ]
    episode_ids = [row["episode_id"] for row in episodes]
    episode_keys = [
        (row["candidate_id"], row["scenario"], int(row["seed"]))
        for row in episodes
    ]
    parameter_keys = [
        canonical_json(record["parameters"]) for record in configurations.values()
    ]
    rebuilt = build_leaderboard(checkpoint, top_k=20)
    if canonical_json(rebuilt) != canonical_json(stored_leaderboard):
        raise ValueError("stored leaderboard does not match authoritative checkpoint")

    with (directory / "ranking.csv").open(encoding="utf-8", newline="") as handle:
        ranking_ids = [row["candidate_id"] for row in csv.DictReader(handle)]
    rebuilt_ids = [row["candidate_id"] for row in rebuilt["top"]]
    if ranking_ids != rebuilt_ids:
        raise ValueError("ranking.csv does not match rebuilt top-20 ranking")

    jsonl_ids = []
    with (directory / "episodes.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                jsonl_ids.append(json.loads(line)["episode_id"])
    if len(jsonl_ids) != len(set(jsonl_ids)):
        raise ValueError("episodes.jsonl contains duplicate episode IDs")
    if set(jsonl_ids) != set(episode_ids):
        raise ValueError("episodes.jsonl and checkpoint episode sets differ")

    all_ranked = []
    for candidate_id, record in complete.items():
        all_ranked.append((lexicographic_rank_key(record["summary"]),
                           candidate_id, record))
    all_ranked.sort(key=lambda row: (row[0], row[1]))
    original_rank = next(
        index for index, (_, candidate_id, _) in enumerate(all_ranked, 1)
        if candidate_id == "v2c_original"
    )
    original = configurations["v2c_original"]
    result = {
        "checkpoint_status": checkpoint.get("status"),
        "checkpoint_completed_episode_count": checkpoint.get(
            "completed_episode_count"
        ),
        "manifest_candidate_count": len(manifest.get("candidate_plan", [])),
        "configuration_count": len(configurations),
        "complete_configurations": len(complete),
        "checkpoint_episode_count": len(episodes),
        "jsonl_episode_count": len(jsonl_ids),
        "duplicate_episode_ids": len(episode_ids) - len(set(episode_ids)),
        "duplicate_episode_keys": len(episode_keys) - len(set(episode_keys)),
        "logical_parameter_duplicates": len(parameter_keys) - len(set(parameter_keys)),
        "episodes_per_complete_configuration": sorted({
            len(row["episodes"]) for row in complete.values()
        }),
        "ranking_coherent": True,
        "ranking_top_five": rebuilt_ids[:5],
        "all_horizon_configurations": sum(
            record["summary"]["horizon_count"] == record["summary"]["episodes"]
            for record in complete.values()
        ),
        "original_rank": original_rank,
        "original_summary": original["summary"],
    }
    expected = source["expected"]
    checks = {
        "checkpoint_status": result["checkpoint_status"],
        "episodes": result["checkpoint_episode_count"],
        "configurations": result["configuration_count"],
        "complete_configurations": result["complete_configurations"],
        "logical_parameter_duplicates": result["logical_parameter_duplicates"],
        "all_horizon_configurations": result["all_horizon_configurations"],
        "original_rank": result["original_rank"],
    }
    if checks != expected:
        raise ValueError(f"optimization integrity expectations failed: {checks}")
    if any((result["duplicate_episode_ids"], result["duplicate_episode_keys"])):
        raise ValueError("authoritative checkpoint contains duplicate episodes")
    return result


def load_frozen_candidates(directory: Path, protocol: dict) -> dict[str, dict]:
    checkpoint = json.loads((directory / "checkpoint.json").read_text(
        encoding="utf-8"
    ))
    result = {}
    for candidate_id, expected_hash in protocol[
        "candidate_parameter_sha256"
    ].items():
        record = checkpoint["configurations"].get(candidate_id)
        if not record or not record.get("complete"):
            raise ValueError(f"missing complete frozen candidate: {candidate_id}")
        parameters = deepcopy(record["parameters"])
        if parameter_sha256(parameters) != expected_hash:
            raise ValueError(f"frozen candidate parameters changed: {candidate_id}")
        validate_parameters(parameters)
        result[candidate_id] = {
            "candidate_id": candidate_id,
            "parameters": parameters,
            "optimization_summary": deepcopy(record["summary"]),
            "parameter_sha256": expected_hash,
        }
    return result


class AblatedHeuristicV2C(HeuristicV2C):
    """Remove one global score term while retaining all features and rules."""

    def __init__(self, *args, ablated_component: str, **kwargs):
        if ablated_component not in ABLATIONS:
            raise ValueError(f"unknown ablation: {ablated_component}")
        self.ablated_component = ablated_component
        super().__init__(*args, **kwargs)

    def score_actions(self, observation: dict) -> dict[str, dict]:
        scores = super().score_actions(observation)
        p = self.parameters
        signed_term = {
            "urgency": lambda row: p.urgency_weight * row["urgency"],
            "future_benefit": (
                lambda row: p.future_benefit_weight * row["future_benefit"]
            ),
            "resource_cost": lambda row: -p.resource_cost_weight * row["resource_cost"],
            "overproduction": (
                lambda row: -p.overproduction_weight * row["overproduction"]
            ),
        }[self.ablated_component]
        result = {}
        for action, row in scores.items():
            updated = dict(row)
            if action != "WAIT":
                updated["score"] = row["score"] - signed_term(row)
            result[action] = updated
        return result


def _action_counts(action) -> Counter:
    actions = action if isinstance(action, list) else [action]
    return Counter(
        str(row.get("type", "UNKNOWN")) for row in actions
        if isinstance(row, dict)
    )


def _pending(final: dict) -> dict:
    jobs = final.get("production", {}).get("jobs", [])
    counts = Counter(
        row.get("kind", "UNKNOWN") for row in jobs
        if row.get("status") in {"queued", "running", "waiting_worker"}
    )
    return dict(sorted(counts.items()))


def _resource_snapshot(final: dict) -> dict:
    inventory = final.get("inventory", {})
    available = {
        kind: inventory.get(kind, {}).get("available", 0)
        for kind in ("FOOD", "PLANT", "SEEDS", "WOOD", "STONE")
    }
    storage = final.get("storage", {})
    infrastructure = final.get("infrastructure", {}).get("completed", {})
    natural = final.get("environment", {}).get("natural_reserves", {})
    return {
        "inventory_available": available,
        "drinks_accessible": storage.get("drink_units_accessible", 0),
        "empty_barrels_available": storage.get("empty_available", 0),
        "barrels_total": storage.get("total", 0),
        "natural_reserves": {
            name: natural.get(name, 0) for name in ("wild_food", "trees", "stone")
        },
        "infrastructure": {
            name: infrastructure.get(name, 0)
            for name in ("STILL", "CARPENTER", "FARM_TILES")
        },
    }


def _episode_row(
    *, phase: str, policy_id: str, candidate_id: str, scenario: str, seed: int,
    difficulty: str, horizon: int, max_horizon: int, report: dict,
    submitted: Counter, decisions: int, wall_seconds: float, cpu_seconds: float,
    observation_mode: str, action_space: tuple[str, ...], ablation: str | None,
) -> dict:
    metrics = report["metrics"]
    final = report["final_state"]
    first_death = metrics.get("first_death_day")
    completed_days = int(report["outcome"]["completed_days"])
    exposure = max(1, int(metrics["dwarf_days_alive"]))
    pending = _pending(final)
    material = dict(metrics["material_spent"])
    return {
        "episode_id": (
            f"{phase}|{policy_id}|{scenario}|{seed}|{difficulty}|{horizon}"
        ),
        "source_trajectory_id": (
            f"{phase}|{policy_id}|{scenario}|{seed}|{difficulty}|{max_horizon}"
        ),
        "phase": phase,
        "policy_id": policy_id,
        "candidate_id": candidate_id,
        "ablation": ablation,
        "scenario": scenario,
        "seed": int(seed),
        "difficulty": difficulty,
        "horizon_days": int(horizon),
        "source_max_horizon_days": int(max_horizon),
        "derived_from_max_horizon": max_horizon != horizon,
        "observation_mode": observation_mode,
        "action_space": list(action_space),
        "survival_days": int(first_death or min(completed_days, horizon)),
        "censored": bool(first_death is None and completed_days >= horizon),
        "outcome": "first_death" if first_death is not None else "horizon",
        "first_death_cause": report["outcome"]["first_death_cause"],
        "dwarf_days_alive": exposure,
        "food_unmet_dwarf_days": metrics["food_unmet_dwarf_days"],
        "hydration_unmet_dwarf_days": metrics["hydration_unmet_dwarf_days"],
        "food_unmet_rate": metrics["food_unmet_dwarf_days"] / exposure,
        "hydration_unmet_rate": metrics["hydration_unmet_dwarf_days"] / exposure,
        "food_produced": metrics["food_produced"],
        "drinks_produced": metrics["drinks_produced"],
        "plants_harvested": metrics["plants_harvested"],
        "plants_brewed": metrics["plants_brewed"],
        "wood_gathered": metrics["wood_gathered"],
        "stone_mined": metrics["stone_mined"],
        "barrels_made": metrics["barrels_made"],
        "material_spent": material,
        "investments_completed": dict(metrics["investments_completed"]),
        "jobs_completed": dict(metrics["jobs_completed"]),
        "actions_submitted": dict(sorted(submitted.items())),
        "actions_rejected": metrics["actions_rejected"],
        "blocked_orders_end": pending,
        "blocked_orders_end_total": sum(pending.values()),
        "resources": _resource_snapshot(final),
        "decisions": decisions,
        "wall_seconds": wall_seconds,
        "cpu_seconds": cpu_seconds,
    }


def evaluate_trajectory(
    *, phase: str, policy_id: str, candidate_id: str, parameters: dict | None,
    v1_parameters: dict | None, scenario: str, seed: int, difficulty: str,
    horizons: tuple[int, ...], ablation: str | None = None,
    deadline_monotonic: float | None = None,
) -> list[dict]:
    """Run one max-horizon trajectory and return exact milestone records."""
    if not horizons or tuple(sorted(set(horizons))) != horizons:
        raise ValueError("horizons must be unique and ascending")
    max_horizon = horizons[-1]
    config = make_config(
        scenario,
        years=max_horizon / DAYS_PER_YEAR,
        seed=int(seed),
        decision_days=1,
        difficulty=difficulty,
        enemies="off",
        randomized_start=False,
        record_events=False,
        record_daily=False,
        record_transitions=False,
        record_actions=True,
    )
    if policy_id == "v1_selected_portable":
        if len(horizons) != 1 or v1_parameters is None:
            raise ValueError("V1 is supported only for single-horizon robustness runs")
        environment = PortableSimulator(config)
        simulator = environment.sim
        policy = AdaptiveScorePolicy(HeuristicParameters.from_dict(v1_parameters))
        observation_mode = "portable_v1"
        action_space = V1_ACTION_SPACE
    else:
        if parameters is None:
            raise ValueError("V2C trajectory requires frozen parameters")
        base, extended, hydration = validate_parameters(parameters)
        environment = SurvivalSimulator(config)
        simulator = environment
        if ablation is None:
            policy = HeuristicV2C(base, extended, hydration)
        else:
            policy = AblatedHeuristicV2C(
                base, extended, hydration, ablated_component=ablation
            )
        observation_mode = "simulator_full_v0.2"
        action_space = V2C_ACTION_SPACE

    observation, _ = environment.reset(seed=int(seed))
    policy.reset(observation, config.as_dict())
    submitted = Counter()
    decisions = 0
    snapshots: dict[int, tuple[dict, Counter, int, float, float]] = {}
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    while not simulator.terminated and not simulator.truncated:
        if deadline_monotonic is not None and time.perf_counter() >= deadline_monotonic:
            raise ResearchTimeLimit
        action = policy.act(observation)
        submitted.update(_action_counts(action))
        next_observation, reward, terminated, truncated, info = environment.step(action)
        policy.observe_transition(
            observation, action, reward, next_observation,
            terminated, truncated, info,
        )
        observation = next_observation
        decisions += 1
        current_day = int(simulator.day)
        if current_day in horizons:
            snapshots[current_day] = (
                simulator.report(), submitted.copy(), decisions,
                time.perf_counter() - wall_start,
                time.process_time() - cpu_start,
            )

    terminal = (
        simulator.report(), submitted.copy(), decisions,
        time.perf_counter() - wall_start,
        time.process_time() - cpu_start,
    )
    rows = []
    for horizon in horizons:
        report, counts, at_decisions, wall, cpu = snapshots.get(horizon, terminal)
        rows.append(_episode_row(
            phase=phase,
            policy_id=policy_id,
            candidate_id=candidate_id,
            scenario=scenario,
            seed=seed,
            difficulty=difficulty,
            horizon=horizon,
            max_horizon=max_horizon,
            report=report,
            submitted=counts,
            decisions=at_decisions,
            wall_seconds=wall,
            cpu_seconds=cpu,
            observation_mode=observation_mode,
            action_space=action_space,
            ablation=ablation,
        ))
    return rows


def phase_ranking(episodes: dict[str, dict], phase: str) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for row in episodes.values():
        if row["phase"] == phase:
            groups.setdefault(row["policy_id"], []).append(row)
    ranking = [
        {
            "policy_id": policy_id,
            "candidate_id": rows[0]["candidate_id"],
            "summary": summarize_candidate(rows),
        }
        for policy_id, rows in groups.items()
    ]
    ranking.sort(key=lambda row: (
        lexicographic_rank_key(row["summary"]), row["policy_id"]
    ))
    for rank, row in enumerate(ranking, 1):
        row["rank"] = rank
        row["rank_vector"] = list(lexicographic_rank_key(row["summary"]))
    return ranking


def _phase_plan(
    phase: str, protocol: dict, checkpoint: dict, manifest: dict,
    smoke: bool,
) -> list[dict]:
    common = protocol["common"]
    spec = protocol["experiments"][phase]
    scenarios = common["scenarios"]
    seeds = spec["seeds"]
    if smoke:
        seeds = seeds[:1]
    tasks = []
    if phase == "A":
        policies = spec["candidate_ids"][:2] if smoke else spec["candidate_ids"]
        horizons = (14,) if smoke else tuple(spec["horizons_days"])
        difficulties = (spec["difficulty"],)
    elif phase == "B":
        selected = checkpoint["selections"].get("A_top_three")
        if not selected:
            return []
        policies = selected[:1] if smoke else selected
        horizons = (7, 14, 21) if smoke else tuple(spec["horizons_days"])
        difficulties = (spec["difficulty"],)
    elif phase == "C":
        best = checkpoint["selections"].get("B_best")
        if not best:
            return []
        policies = [best] + [f"{best}::ablate_{name}" for name in ABLATIONS]
        horizons = (14,) if smoke else tuple(spec["horizons_days"])
        difficulties = (spec["difficulty"],)
        if smoke:
            scenarios = scenarios[:1]
    else:
        best = checkpoint["selections"].get("B_best")
        if not best:
            return []
        # If the provisional best is the original itself, do not execute the
        # identical policy twice; D is explicitly capped at 240 episodes.
        policies = list(dict.fromkeys(
            [best, "v2c_original", "v1_selected_portable"]
        ))
        horizons = (14,) if smoke else tuple(spec["horizons_days"])
        difficulties = tuple(spec["difficulties"])
        if smoke:
            scenarios = scenarios[:1]

    for policy_id in policies:
        if "::ablate_" in policy_id:
            candidate_id, ablation = policy_id.split("::ablate_", 1)
        else:
            candidate_id, ablation = policy_id, None
        for scenario in scenarios:
            for seed in seeds:
                for difficulty in difficulties:
                    trajectory_id = (
                        f"{phase}|{policy_id}|{scenario}|{seed}|{difficulty}|"
                        f"{horizons[-1]}"
                    )
                    tasks.append({
                        "trajectory_id": trajectory_id,
                        "phase": phase,
                        "policy_id": policy_id,
                        "candidate_id": candidate_id,
                        "ablation": ablation,
                        "scenario": scenario,
                        "seed": int(seed),
                        "difficulty": difficulty,
                        "horizons": horizons,
                    })
    return tasks


def _initialize_checkpoint() -> dict:
    return {
        "schema_version": 1,
        "status": "ready",
        "elapsed_wall_seconds": 0.0,
        "completed_trajectory_count": 0,
        "completed_logical_episode_count": 0,
        "completed_trajectories": {},
        "episodes": {},
        "selections": {},
        "completed_phases": [],
        "derived_view_write_failures": 0,
    }


def _progress(checkpoint: dict) -> dict:
    by_phase = Counter(row["phase"] for row in checkpoint["episodes"].values())
    return {
        "status": checkpoint["status"],
        "elapsed_wall_seconds": checkpoint["elapsed_wall_seconds"],
        "completed_trajectory_count": checkpoint["completed_trajectory_count"],
        "completed_logical_episode_count": checkpoint[
            "completed_logical_episode_count"
        ],
        "logical_episodes_by_phase": dict(sorted(by_phase.items())),
        "completed_phases": checkpoint["completed_phases"],
        "selections": checkpoint["selections"],
    }


def _write_progress_nonfatal(
    path: Path, checkpoint_path: Path, checkpoint: dict,
) -> None:
    try:
        write_v2c_json_atomic(path, _progress(checkpoint))
    except OSError as error:
        if not _is_access_error(error):
            raise
        checkpoint["derived_view_write_failures"] += 1
        checkpoint["last_derived_view_write_error"] = str(error)
        print(
            f"WARNING: progress view update failed; checkpoint is authoritative: {error}",
            file=sys.stderr,
            flush=True,
        )
        write_v2c_json_atomic(checkpoint_path, checkpoint)


def _mark_selection_if_complete(
    phase: str, tasks: list[dict], checkpoint: dict,
) -> None:
    if not tasks or any(
        task["trajectory_id"] not in checkpoint["completed_trajectories"]
        for task in tasks
    ):
        return
    if phase not in checkpoint["completed_phases"]:
        checkpoint["completed_phases"].append(phase)
    ranking = phase_ranking(checkpoint["episodes"], phase)
    if phase == "A":
        count = min(3, len(ranking))
        checkpoint["selections"]["A_top_three"] = [
            row["candidate_id"] for row in ranking[:count]
        ]
    elif phase == "B":
        checkpoint["selections"]["B_best"] = ranking[0]["candidate_id"]


def execute_research(
    *, output: Path, protocol_path: Path, optimization_directory: Path,
    resume: bool, smoke: bool = False, trajectory_limit: int | None = None,
    evaluator=evaluate_trajectory,
) -> dict:
    """Execute A-D incrementally, preserving completed physical trajectories."""
    protocol = load_protocol(protocol_path)
    integrity = audit_optimization(optimization_directory, protocol)
    candidates = load_frozen_candidates(optimization_directory, protocol)
    heuristic_dir = Path(__file__).resolve().parent
    v1_path = heuristic_dir / "selected_parameters_v1.json"
    v1_parameters = json.loads(v1_path.read_text(encoding="utf-8"))
    HeuristicParameters.from_dict(v1_parameters)
    manifest = {
        "schema_version": 1,
        "experiment": "v2c_definitive_selection_research",
        "protocol": protocol,
        "protocol_sha256": sha256_file(protocol_path),
        "optimization_integrity": integrity,
        "frozen_candidates": candidates,
        "v1_selected_parameters": v1_parameters,
        "v1_selected_parameters_sha256": sha256_file(v1_path),
        "smoke_test": bool(smoke),
        "checkpoint_is_authoritative": True,
    }
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    checkpoint_path = output / "checkpoint.json"
    progress_path = output / "progress.json"
    if resume:
        if not manifest_path.exists() or not checkpoint_path.exists():
            raise FileNotFoundError("resume requires manifest.json and checkpoint.json")
        stored_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if canonical_json(stored_manifest) != canonical_json(manifest):
            raise ValueError("resume manifest differs from the frozen experiment")
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    else:
        if manifest_path.exists() or checkpoint_path.exists():
            raise FileExistsError("output already exists; use --resume")
        checkpoint = _initialize_checkpoint()
        write_v2c_json_atomic(manifest_path, manifest)
        write_v2c_json_atomic(checkpoint_path, checkpoint)

    budget = float(protocol["common"]["time_limit_seconds_accumulated"])
    if smoke:
        budget = min(budget, 120.0)
    prior_elapsed = float(checkpoint.get("elapsed_wall_seconds", 0.0))
    session_start = time.perf_counter()
    deadline = session_start + max(0.0, budget - prior_elapsed)
    completed_this_call = 0
    checkpoint["status"] = "running"
    write_v2c_json_atomic(checkpoint_path, checkpoint)
    try:
        for phase in PHASES:
            tasks = _phase_plan(phase, protocol, checkpoint, manifest, smoke)
            if not tasks:
                break
            for task in tasks:
                if task["trajectory_id"] in checkpoint["completed_trajectories"]:
                    continue
                elapsed = prior_elapsed + (time.perf_counter() - session_start)
                if elapsed >= budget:
                    checkpoint["status"] = "time_limit"
                    break
                if trajectory_limit is not None and completed_this_call >= trajectory_limit:
                    checkpoint["status"] = "interrupted_for_test"
                    break
                candidate = candidates.get(task["candidate_id"])
                rows = evaluator(
                    phase=task["phase"],
                    policy_id=task["policy_id"],
                    candidate_id=task["candidate_id"],
                    parameters=candidate["parameters"] if candidate else None,
                    v1_parameters=v1_parameters,
                    scenario=task["scenario"],
                    seed=task["seed"],
                    difficulty=task["difficulty"],
                    horizons=task["horizons"],
                    ablation=task["ablation"],
                    deadline_monotonic=deadline,
                )
                expected_ids = {
                    f"{phase}|{task['policy_id']}|{task['scenario']}|"
                    f"{task['seed']}|{task['difficulty']}|{horizon}"
                    for horizon in task["horizons"]
                }
                actual_ids = {row["episode_id"] for row in rows}
                if actual_ids != expected_ids or actual_ids & checkpoint["episodes"].keys():
                    raise ValueError("evaluator returned invalid or duplicate episode IDs")
                checkpoint["episodes"].update({row["episode_id"]: row for row in rows})
                checkpoint["completed_trajectories"][task["trajectory_id"]] = {
                    "episode_ids": sorted(actual_ids),
                    "logical_episode_count": len(rows),
                }
                checkpoint["completed_trajectory_count"] = len(
                    checkpoint["completed_trajectories"]
                )
                checkpoint["completed_logical_episode_count"] = len(
                    checkpoint["episodes"]
                )
                checkpoint["elapsed_wall_seconds"] = prior_elapsed + (
                    time.perf_counter() - session_start
                )
                completed_this_call += 1
                write_v2c_json_atomic(checkpoint_path, checkpoint)
                _write_progress_nonfatal(progress_path, checkpoint_path, checkpoint)
            _mark_selection_if_complete(phase, tasks, checkpoint)
            write_v2c_json_atomic(checkpoint_path, checkpoint)
            if checkpoint["status"] in {"time_limit", "interrupted_for_test"}:
                break
        else:
            checkpoint["status"] = "complete"
    except ResearchTimeLimit:
        checkpoint["status"] = "time_limit"
    except KeyboardInterrupt:
        checkpoint["status"] = "interrupted_by_user"
    finally:
        checkpoint["elapsed_wall_seconds"] = prior_elapsed + (
            time.perf_counter() - session_start
        )
        write_v2c_json_atomic(checkpoint_path, checkpoint)
        _write_progress_nonfatal(progress_path, checkpoint_path, checkpoint)
    return checkpoint
