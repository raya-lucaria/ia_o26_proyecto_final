"""Checkpointed simulator survival comparison for the frozen transfer policies."""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
from statistics import mean
import sys
import time

from dwarf_sim import SurvivalSimulator, make_config
from dwarf_sim.config import DIFFICULTIES, SCENARIOS
from dwarf_sim.constants import DAYS_PER_YEAR
from dwarf_sim.portable import from_simulator

from real_game.v2c_calibration.analyze_offline import write_text_atomic
from real_game.v2c_calibration.capability_variant import (
    CapabilityAwareHybrid, SIMULATOR_EXACT_ACTIONS,
)
from real_game.v2c_calibration.variants import V2CHybridProtected, pending_order
from strategies.heuristic.final_v2c import FinalHeuristicV2C, FINAL_PARAMETER_SHA256
from strategies.heuristic.policy import AdaptiveScorePolicy
from strategies.heuristic.v2c_optimization import canonical_json, write_v2c_json_atomic
from strategies.heuristic.v2c_research import _episode_row, _action_counts


HERE = Path(__file__).resolve().parent
TEAM = HERE.parents[1]
DEFAULT_PROTOCOL = HERE / "survival_nightly_protocol.json"
DEFAULT_OUTPUT = TEAM / "real_game" / "results" / "v2c_hybrid_survival_nightly"
POLICIES = ("v1_selected_portable", "v2c_final", "v2c_hybrid_protected")
ACTION_SPACE_V1 = ("WAIT", "BREW", "MAKE_BARREL")
ACTION_SPACE_V2C = ("WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM", "GATHER_WOOD")


class SurvivalTimeLimit(RuntimeError):
    pass


def _sha256(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _v1_parameters() -> dict:
    path = TEAM / "strategies" / "heuristic" / "selected_parameters_v1.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_protocol(path: Path) -> dict:
    protocol = json.loads(Path(path).read_text(encoding="utf-8"))
    if protocol.get("schema") != "v2c_hybrid_survival_protocol_v1":
        raise ValueError("unexpected survival protocol schema")
    if protocol.get("status") != "frozen_before_execution":
        raise ValueError("protocol is not frozen")
    if tuple(protocol.get("policies", ())) != POLICIES:
        raise ValueError("policy set changed")
    if protocol.get("maximum_accumulated_seconds", 0) > 14400:
        raise ValueError("budget exceeds four hours")
    if tuple(protocol.get("horizons_days", ())) != (168, 336, 1680, 3360):
        raise ValueError("unexpected horizon set")
    if any(value not in DIFFICULTIES for value in protocol["difficulties"]):
        raise ValueError("unknown difficulty")
    if any(row["scenario"] not in SCENARIOS for row in protocol["conditions"]):
        raise ValueError("unknown base scenario")
    seeds = set(protocol["seeds"])
    historical = set()
    for low, high in protocol["seed_audit"]["known_executed_ranges"]:
        historical.update(range(int(low), int(high) + 1))
    historical.update(protocol["seed_audit"]["known_smoke_seeds"])
    if seeds & historical or protocol["pilot_seed"] in historical or protocol["pilot_seed"] in seeds:
        raise ValueError("survival seeds overlap historical or pilot seeds")
    physical = len(POLICIES) * len(protocol["conditions"]) * len(protocol["difficulties"]) * len(seeds)
    logical = physical * len(protocol["horizons_days"])
    if physical != protocol["expected_physical_trajectories"] or logical != protocol["expected_logical_records"]:
        raise ValueError("protocol counts are inconsistent")
    if protocol["partial_information_survival"]["status"] != "omitted_as_methodologically_invalid":
        raise ValueError("invalid information-loss claim")
    return protocol


def simulator_measurement(observation: dict, config: dict) -> dict:
    """Project exact simulator fields; this is not a DFHack equivalence map."""
    inventory = {
        kind: {
            "total": row.get("total"),
            "unflagged": row.get("available"),
            "accessible": row.get("available"),
        }
        for kind, row in observation.get("inventory", {}).items()
        if isinstance(row, dict)
    }
    storage = observation["storage"]
    infrastructure = observation["infrastructure"]
    completed = deepcopy(infrastructure["completed"])
    pending = deepcopy(infrastructure["pending"])
    existing = {
        "STILL": completed.get("STILL", 0) + pending.get("STILL", 0),
        "CARPENTER": completed.get("CARPENTER", 0) + pending.get("CARPENTER", 0),
        "FARM_TILES": completed.get("FARM_TILES", 0) + pending.get("FARM", 0),
    }
    production = observation["production"]
    return {
        "schema": "simulator_exact_projection_for_hybrid_v1",
        "source": "simulator_full_v0.2_not_dfhack",
        "population": {
            "alive": observation["population"]["alive"],
            "ids": [row["id"] for row in observation["population"]["all"] if row["alive"]],
        },
        "inventory": inventory,
        "storage": {
            "drink_units_total": storage["drink_units_total"],
            "drink_units_accessible": storage["drink_units_accessible"],
            "barrels_total": storage["total"],
            "empty_unflagged_barrels": storage["empty_available"],
            "empty_available": storage["empty_available"],
            "containers": deepcopy(storage["containers"]),
        },
        "infrastructure": {"existing": existing, "completed": completed, "pending": pending},
        "labor": deepcopy(observation["labor"]),
        "production": {
            "manager_orders": [],
            "queued": deepcopy(production["queued"]),
            "running": deepcopy(production["running"]),
            "jobs": deepcopy(production["jobs"]),
            "observation_complete": True,
        },
        "agriculture": deepcopy(observation["agriculture"]),
        "environment": deepcopy(observation["environment"]),
        "timing": {
            name: config[name] for name in (
                "brew_days", "harvest_days", "harvest_yield_min", "harvest_yield_max",
                "crop_growth_days", "build_days", "max_farm_tiles", "max_pending_jobs",
            )
        },
        "capabilities": {
            "WAIT": {"configured": True, "mode": "simulator_exact"},
            "BREW": {"configured": completed.get("STILL", 0) > 0, "mode": "simulator_exact"},
            "MAKE_BARREL": {"configured": completed.get("CARPENTER", 0) > 0, "mode": "simulator_exact"},
            "GATHER_FOOD": {"configured": True, "mode": "simulator_exact_but_real_adapter_approximate"},
            "GATHER_WOOD": {"configured": True, "mode": "simulator_exact_but_real_adapter_approximate"},
            "EXPAND_FARM": {"configured": True, "mode": "simulator_exact_but_real_adapter_approximate"},
        },
    }


class HybridSimulatorBridge:
    """Expose protected decisions and make simulator clock advancement explicit."""
    def reset(self, observation, config):
        self.config = config
        self.status_counts = Counter()
        self.source_counts = Counter()
        self.policy_actions = Counter()
        self.abstentions = 0
        self.transport_waits = 0
        self.incompatible_proposals = 0
        self.external_interventions = 0
        self.last_decision = None

    def act(self, observation):
        measurement = simulator_measurement(observation, self.config)
        decision = V2CHybridProtected().decide(measurement)
        self.last_decision = decision
        self.status_counts[decision["decision_status"]] += 1
        self.source_counts[str(decision.get("decision_source"))] += 1
        if decision["decision_status"] == "action_incompatible":
            self.incompatible_proposals += 1
        if decision["decision_status"] in {"external_intervention_required", "contradictory_observation"}:
            self.external_interventions += 1
        action = decision.get("action")
        if action is None:
            self.abstentions += 1
            self.transport_waits += 1
            return {"type": "WAIT"}
        self.policy_actions.update(_action_counts(action))
        return action

    def diagnostics(self) -> dict:
        return {
            "decision_status_counts": dict(sorted(self.status_counts.items())),
            "decision_source_counts": dict(sorted(self.source_counts.items())),
            "policy_actions": dict(sorted(self.policy_actions.items())),
            "abstentions": self.abstentions,
            "transport_waits": self.transport_waits,
            "incompatible_proposals": self.incompatible_proposals,
            "external_interventions": self.external_interventions,
        }


def _make_config(condition: dict, difficulty: str, seed: int, max_horizon: int):
    overrides = deepcopy(condition.get("overrides", {}))
    return make_config(
        condition["scenario"], years=max_horizon / DAYS_PER_YEAR, seed=int(seed),
        decision_days=1, difficulty=difficulty, enemies="off", randomized_start=False,
        record_events=False, record_daily=False, record_transitions=False, record_actions=True,
        **overrides,
    )


def _is_redundant(observation: dict, action: dict) -> bool:
    kind = action.get("type") if isinstance(action, dict) else None
    if kind not in ("BREW", "MAKE_BARREL"):
        return False
    production = observation.get("production", {})
    return bool((production.get("queued", {}).get(kind, 0) or 0)
                or (production.get("running", {}).get(kind, 0) or 0)
                or any(row.get("kind") == kind and row.get("status") in {
                    "queued", "running", "waiting_worker", "suspended", "blocked",
                } for row in production.get("jobs", [])))


def evaluate_trajectory(*, policy_id: str, condition: dict, seed: int,
                        difficulty: str, horizons: tuple[int, ...],
                        deadline: float | None = None) -> list[dict]:
    if tuple(sorted(set(horizons))) != horizons:
        raise ValueError("horizons must be ascending and unique")
    max_horizon = horizons[-1]
    config = _make_config(condition, difficulty, seed, max_horizon)
    simulator = SurvivalSimulator(config)
    full_observation, _ = simulator.reset(seed=int(seed))
    if policy_id == "v1_selected_portable":
        policy = AdaptiveScorePolicy(_v1_parameters())
        observation = from_simulator(simulator)
        action_space = ACTION_SPACE_V1
        observation_mode = "portable_v1"
    elif policy_id == "v2c_final":
        policy = FinalHeuristicV2C()
        observation = full_observation
        action_space = ACTION_SPACE_V2C
        observation_mode = "simulator_full_v0.2"
    elif policy_id == "v2c_hybrid_protected":
        policy = HybridSimulatorBridge()
        observation = full_observation
        action_space = ACTION_SPACE_V2C
        observation_mode = "exact_simulator_projection_for_real_guard_not_df_equivalence"
    elif policy_id == "v2c_capability_aware":
        policy = CapabilityAwareHybrid("simulator_complete")
        observation = full_observation
        action_space = SIMULATOR_EXACT_ACTIONS
        observation_mode = "simulator_complete_capabilities_explicit"
    else:
        raise ValueError(policy_id)
    policy.reset(observation, config.as_dict())
    submitted = Counter()
    redundant = 0
    decisions = 0
    snapshots = {}
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    while not simulator.terminated and not simulator.truncated:
        if deadline is not None and time.perf_counter() >= deadline:
            raise SurvivalTimeLimit
        full_before = simulator.observe()
        action = policy.act(observation)
        redundant += int(_is_redundant(full_before, action))
        submitted.update(_action_counts(action))
        next_full, reward, terminated, truncated, info = simulator.step(action)
        callback = getattr(policy, "observe_transition", None)
        if callable(callback):
            next_policy_observation = (from_simulator(simulator)
                                       if policy_id == "v1_selected_portable" else next_full)
            callback(observation, action, reward, next_policy_observation,
                     terminated, truncated, info)
        observation = (from_simulator(simulator)
                       if policy_id == "v1_selected_portable" else next_full)
        decisions += 1
        current_day = int(simulator.day)
        if current_day in horizons:
            diagnostics = policy.diagnostics() if isinstance(policy, HybridSimulatorBridge) else {}
            snapshots[current_day] = (
                simulator.report(), submitted.copy(), redundant, decisions,
                deepcopy(diagnostics), time.perf_counter() - wall_start,
                time.process_time() - cpu_start,
            )
    diagnostics = policy.diagnostics() if isinstance(policy, HybridSimulatorBridge) else {}
    terminal = (simulator.report(), submitted.copy(), redundant, decisions, deepcopy(diagnostics),
                time.perf_counter() - wall_start, time.process_time() - cpu_start)
    rows = []
    for horizon in horizons:
        report, counts, repeated, at_decisions, diag, wall, cpu = snapshots.get(horizon, terminal)
        row = _episode_row(
            phase="SURVIVAL_NIGHTLY", policy_id=policy_id, candidate_id=policy_id,
            scenario=condition["id"], seed=seed, difficulty=difficulty,
            horizon=horizon, max_horizon=max_horizon, report=report,
            submitted=counts, decisions=at_decisions, wall_seconds=wall,
            cpu_seconds=cpu, observation_mode=observation_mode,
            action_space=action_space, ablation=None,
        )
        row.update({
            "base_scenario": condition["scenario"],
            "condition_overrides": deepcopy(condition.get("overrides", {})),
            "redundant_orders": repeated,
            "abstentions": int(diag.get("abstentions", 0)),
            "transport_waits": int(diag.get("transport_waits", 0)),
            "incompatible_proposals": int(diag.get("incompatible_proposals", 0)),
            "external_interventions": int(diag.get("external_interventions", 0)),
            "hybrid_diagnostics": diag,
            "partial_information_loss": False,
            "real_df_survival_evidence": False,
        })
        row["episode_id"] = (
            f"SURVIVAL_NIGHTLY|{policy_id}|{condition['id']}|{seed}|{difficulty}|{horizon}"
        )
        row["source_trajectory_id"] = (
            f"SURVIVAL_NIGHTLY|{policy_id}|{condition['id']}|{seed}|{difficulty}|{max_horizon}"
        )
        rows.append(row)
    return rows


def build_tasks(protocol: dict, pilot: bool) -> list[dict]:
    if pilot:
        wanted = {"reg_combined_scarcity", "no_workshops_no_farm"}
        conditions = [row for row in protocol["conditions"] if row["id"] in wanted]
        difficulties = ("normal", "brutal")
        seeds = (protocol["pilot_seed"],)
    else:
        conditions = protocol["conditions"]
        difficulties = protocol["difficulties"]
        seeds = protocol["seeds"]
    tasks = []
    for condition in conditions:
        for seed in seeds:
            for difficulty in difficulties:
                for policy in POLICIES:
                    trajectory_id = (
                        f"SURVIVAL_NIGHTLY|{policy}|{condition['id']}|{seed}|{difficulty}|3360"
                    )
                    tasks.append({"trajectory_id": trajectory_id, "policy_id": policy,
                                  "condition": condition, "seed": int(seed),
                                  "difficulty": difficulty})
    return tasks


def _progress(checkpoint: dict, expected_physical: int, expected_logical: int) -> dict:
    return {
        "status": checkpoint["status"],
        "completed_physical_trajectories": len(checkpoint["completed_trajectories"]),
        "expected_physical_trajectories": expected_physical,
        "completed_logical_records": len(checkpoint["episodes"]),
        "expected_logical_records": expected_logical,
        "elapsed_wall_seconds": checkpoint["elapsed_wall_seconds"],
        "checkpoint_is_authoritative": True,
        "updated_at": checkpoint.get("updated_at"),
    }


def execute(output: Path, protocol_path: Path, *, resume=False, pilot=False,
            max_seconds: float | None = None, trajectory_limit: int | None = None) -> dict:
    protocol = load_protocol(protocol_path)
    limit = float(max_seconds or protocol["maximum_accumulated_seconds"])
    if not 0 < limit <= 14400:
        raise ValueError("max_seconds must be in (0, 14400]")
    tasks = build_tasks(protocol, pilot)
    expected_physical = len(tasks)
    expected_logical = expected_physical * len(protocol["horizons_days"])
    manifest = {
        "schema": "v2c_hybrid_survival_manifest_v1", "protocol": protocol,
        "protocol_sha256": _sha256(protocol), "pilot": bool(pilot),
        "expected_physical_trajectories": expected_physical,
        "expected_logical_records": expected_logical,
        "final_parameter_sha256": FINAL_PARAMETER_SHA256,
        "v1_parameters": _v1_parameters(), "checkpoint_is_authoritative": True,
    }
    output = Path(output)
    manifest_path = output / "manifest.json"
    checkpoint_path = output / "checkpoint.json"
    progress_path = output / "progress.json"
    output.mkdir(parents=True, exist_ok=True)
    runtime_path = output / "run_metadata.json"
    write_v2c_json_atomic(runtime_path, {
        "pid": os.getpid(), "status": "running",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "command": sys.argv, "resume": bool(resume), "pilot": bool(pilot),
        "stdout_log": os.environ.get("V2C_SURVIVAL_STDOUT_LOG", str(output / "stdout.log")),
        "stderr_log": os.environ.get("V2C_SURVIVAL_STDERR_LOG", str(output / "stderr.log")),
    })
    if resume:
        if not manifest_path.is_file() or not checkpoint_path.is_file():
            raise FileNotFoundError("resume requires manifest.json and checkpoint.json")
        stored = json.loads(manifest_path.read_text(encoding="utf-8"))
        if canonical_json(stored) != canonical_json(manifest):
            raise ValueError("resume manifest differs from frozen experiment")
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    else:
        if manifest_path.exists() or checkpoint_path.exists():
            raise FileExistsError("output already exists; use --resume")
        checkpoint = {
            "schema": "v2c_hybrid_survival_checkpoint_v1", "status": "ready",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "elapsed_wall_seconds": 0.0, "episodes": {},
            "completed_trajectories": {}, "checkpoint_is_authoritative": True,
        }
        write_v2c_json_atomic(manifest_path, manifest)
        write_v2c_json_atomic(checkpoint_path, checkpoint)
    prior_elapsed = float(checkpoint.get("elapsed_wall_seconds", 0.0))
    started = time.perf_counter()
    deadline = started + max(0.0, limit - prior_elapsed)
    evaluated = 0
    checkpoint["status"] = "running"
    write_v2c_json_atomic(checkpoint_path, checkpoint)
    try:
        for task in tasks:
            if task["trajectory_id"] in checkpoint["completed_trajectories"]:
                continue
            if trajectory_limit is not None and evaluated >= trajectory_limit:
                checkpoint["status"] = "interrupted_for_test"
                break
            if time.perf_counter() >= deadline:
                checkpoint["status"] = "time_limit"
                break
            rows = evaluate_trajectory(
                policy_id=task["policy_id"], condition=task["condition"],
                seed=task["seed"], difficulty=task["difficulty"],
                horizons=tuple(protocol["horizons_days"]), deadline=deadline,
            )
            ids = {row["episode_id"] for row in rows}
            if len(rows) != len(protocol["horizons_days"]) or ids & checkpoint["episodes"].keys():
                raise ValueError("trajectory produced duplicate or incomplete records")
            checkpoint["episodes"].update({row["episode_id"]: row for row in rows})
            checkpoint["completed_trajectories"][task["trajectory_id"]] = {
                "record_ids": sorted(ids), "completed_at": datetime.now(timezone.utc).isoformat()
            }
            checkpoint["elapsed_wall_seconds"] = prior_elapsed + time.perf_counter() - started
            checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
            evaluated += 1
            write_v2c_json_atomic(checkpoint_path, checkpoint)
            write_v2c_json_atomic(progress_path, _progress(
                checkpoint, expected_physical, expected_logical))
            print(json.dumps(_progress(checkpoint, expected_physical, expected_logical),
                             ensure_ascii=False), flush=True)
        else:
            checkpoint["status"] = "complete"
    except SurvivalTimeLimit:
        checkpoint["status"] = "time_limit"
    except KeyboardInterrupt:
        checkpoint["status"] = "interrupted_by_user"
    finally:
        checkpoint["elapsed_wall_seconds"] = prior_elapsed + time.perf_counter() - started
        checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
        write_v2c_json_atomic(checkpoint_path, checkpoint)
        write_v2c_json_atomic(progress_path, _progress(
            checkpoint, expected_physical, expected_logical))
    return checkpoint


def _csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), extrasaction="ignore", lineterminator="\n")
    writer.writeheader(); writer.writerows(rows)
    return buffer.getvalue()


def _summary_rows(episodes: list[dict]) -> list[dict]:
    groups = {}
    for row in episodes:
        key = (row["policy_id"], row["scenario"], row["difficulty"], row["horizon_days"])
        groups.setdefault(key, []).append(row)
    result = []
    for (policy, condition, difficulty, horizon), rows in sorted(groups.items()):
        result.append({
            "policy": policy, "condition": condition, "difficulty": difficulty,
            "horizon_days": horizon, "records": len(rows),
            "survival_days_mean": mean(row["survival_days"] for row in rows),
            "horizon_fraction": mean(row["censored"] for row in rows),
            "food_unmet_rate_mean": mean(row["food_unmet_rate"] for row in rows),
            "hydration_unmet_rate_mean": mean(row["hydration_unmet_rate"] for row in rows),
            "actions_rejected_total": sum(row["actions_rejected"] for row in rows),
            "redundant_orders_total": sum(row["redundant_orders"] for row in rows),
            "abstentions_total": sum(row["abstentions"] for row in rows),
            "incompatible_proposals_total": sum(row["incompatible_proposals"] for row in rows),
            "investments_total": sum(sum(row["investments_completed"].values()) for row in rows),
            "wall_seconds_total": sum(row["wall_seconds"] for row in rows),
        })
    return result


def _flatten_episode(row: dict) -> dict:
    return {
        "episode_id": row["episode_id"], "source_trajectory_id": row["source_trajectory_id"],
        "policy": row["policy_id"], "condition": row["scenario"],
        "base_scenario": row["base_scenario"], "seed": row["seed"],
        "difficulty": row["difficulty"], "horizon_days": row["horizon_days"],
        "derived_from_max_horizon": row["derived_from_max_horizon"],
        "survival_days": row["survival_days"], "censored": row["censored"],
        "first_death_cause": row["first_death_cause"],
        "food_unmet_dwarf_days": row["food_unmet_dwarf_days"],
        "hydration_unmet_dwarf_days": row["hydration_unmet_dwarf_days"],
        "food_unmet_rate": row["food_unmet_rate"],
        "hydration_unmet_rate": row["hydration_unmet_rate"],
        "actions_rejected": row["actions_rejected"],
        "redundant_orders": row["redundant_orders"], "abstentions": row["abstentions"],
        "transport_waits": row["transport_waits"],
        "incompatible_proposals": row["incompatible_proposals"],
        "external_interventions": row["external_interventions"],
        "investments_completed": sum(row["investments_completed"].values()),
        "food_produced": row["food_produced"], "drinks_produced": row["drinks_produced"],
        "wood_gathered": row["wood_gathered"], "barrels_made": row["barrels_made"],
        "wall_seconds": row["wall_seconds"], "real_df_survival_evidence": False,
    }


def _svg(summaries: list[dict]) -> str:
    rows = [row for row in summaries if row["condition"] == "reg_combined_scarcity"
            and row["difficulty"] == "normal"]
    colors = {"v1_selected_portable": "#777", "v2c_final": "#3973ac",
              "v2c_hybrid_protected": "#2b8c6b"}
    points = []
    for policy in POLICIES:
        group = sorted((row for row in rows if row["policy"] == policy),
                       key=lambda row: row["horizon_days"])
        coords = " ".join(f"{80 + index*180},{300 - 240*row['survival_days_mean']/3360}"
                          for index, row in enumerate(group))
        if coords:
            points.append(f'<polyline points="{coords}" fill="none" stroke="{colors[policy]}" stroke-width="3"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="780" height="350">'
            '<rect width="100%" height="100%" fill="white"/>'
            '<text x="20" y="25" font-size="16">Supervivencia media: escasez combinada normal</text>'
            '<line x1="60" y1="300" x2="750" y2="300" stroke="#333"/>' + ''.join(points) + '</svg>')


def analyze(output: Path) -> dict:
    output = Path(output)
    checkpoint = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
    episodes = sorted(checkpoint["episodes"].values(), key=lambda row: row["episode_id"])
    summaries = _summary_rows(episodes)
    analysis_dir = output / "analysis"
    write_text_atomic(analysis_dir / "episodes.csv", _csv([_flatten_episode(row) for row in episodes]))
    write_text_atomic(analysis_dir / "summary.csv", _csv(summaries))
    paired = []
    index = {(row["policy_id"], row["scenario"], row["seed"], row["difficulty"], row["horizon_days"]): row
             for row in episodes}
    for key, hybrid in sorted(index.items()):
        policy, condition, seed, difficulty, horizon = key
        if policy != "v2c_hybrid_protected":
            continue
        for control in ("v1_selected_portable", "v2c_final"):
            left = index.get((control, condition, seed, difficulty, horizon))
            if left:
                paired.append({"control": control, "treatment": policy, "condition": condition,
                               "seed": seed, "difficulty": difficulty, "horizon_days": horizon,
                               "control_survival": left["survival_days"],
                               "treatment_survival": hybrid["survival_days"],
                               "difference_days": hybrid["survival_days"] - left["survival_days"]})
    write_text_atomic(analysis_dir / "paired.csv", _csv(paired))
    write_text_atomic(analysis_dir / "survival.svg", _svg(summaries))
    analysis = {"schema": "v2c_hybrid_survival_analysis_v1", "status": checkpoint["status"],
                "physical_trajectories": len(checkpoint["completed_trajectories"]),
                "logical_records": len(episodes), "summaries": summaries,
                "partial_information_survival_omitted": True,
                "real_df_survival_evidence": False}
    write_v2c_json_atomic(analysis_dir / "analysis.json", analysis)
    report = ["# Supervivencia simulada de V2C híbrida protegida", "",
              "> Resultados exclusivos del simulador; no demuestran supervivencia en Dwarf Fortress.", "",
              f"Estado: `{checkpoint['status']}`. Trayectorias físicas: {analysis['physical_trajectories']}; "
              f"registros lógicos: {analysis['logical_records']}.", "",
              "La pérdida parcial de información se omitió de supervivencia porque V2C definitiva exige el contrato completo; "
              "la evidencia válida es la evaluación offline de 169 tareas.", "",
              "| Política | Condición | Dificultad | Horizonte | Supervivencia media | Censura | Déficit comida | Déficit hidratación | Rechazos | Redundantes | Abstenciones |", 
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in summaries:
        report.append(f"| {row['policy']} | {row['condition']} | {row['difficulty']} | {row['horizon_days']} | "
                      f"{row['survival_days_mean']:.2f} | {row['horizon_fraction']:.3f} | "
                      f"{row['food_unmet_rate_mean']:.6f} | {row['hydration_unmet_rate_mean']:.6f} | "
                      f"{row['actions_rejected_total']} | {row['redundant_orders_total']} | {row['abstentions_total']} |")
    report.extend(["", "## Interpretación", "",
                   "- V1 usa observaciones y acciones portables más pequeñas; las diferencias no son solo de puntuación.",
                   "- En la híbrida, una abstención se convierte en WAIT únicamente para transportar el reloj del simulador y se cuenta por separado.",
                   "- El arranque sin talleres prueba una limitación del espacio de acciones: ninguna política puede construir talleres.",
                   "- Los prefijos 168/336/1680 se derivan de la misma trayectoria física de 3360 días.", ""])
    write_text_atomic(analysis_dir / "REPORT.md", "\n".join(report))
    return analysis


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--max-seconds", type=float)
    parser.add_argument("--trajectory-limit", type=int)
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.analyze_only:
            result = analyze(args.output)
        else:
            checkpoint = execute(args.output, args.protocol, resume=args.resume,
                                 pilot=args.pilot, max_seconds=args.max_seconds,
                                 trajectory_limit=args.trajectory_limit)
            result = analyze(args.output)
            result["status"] = checkpoint["status"]
            write_v2c_json_atomic(args.output / "run_metadata.json", {
                "pid": os.getpid(), "status": checkpoint["status"],
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "command": sys.argv, "resume": bool(args.resume), "pilot": bool(args.pilot),
                "stdout_log": os.environ.get("V2C_SURVIVAL_STDOUT_LOG", str(args.output / "stdout.log")),
                "stderr_log": os.environ.get("V2C_SURVIVAL_STDERR_LOG", str(args.output / "stderr.log")),
            })
    except BaseException as error:
        if args.output.exists():
            write_v2c_json_atomic(args.output / "run_metadata.json", {
                "pid": os.getpid(), "status": "failed",
                "failed_at": datetime.now(timezone.utc).isoformat(),
                "error": repr(error), "command": sys.argv,
                "stdout_log": os.environ.get("V2C_SURVIVAL_STDOUT_LOG", str(args.output / "stdout.log")),
                "stderr_log": os.environ.get("V2C_SURVIVAL_STDERR_LOG", str(args.output / "stderr.log")),
            })
        raise
    print(json.dumps({key: result[key] for key in (
        "status", "physical_trajectories", "logical_records", "real_df_survival_evidence")},
        ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
