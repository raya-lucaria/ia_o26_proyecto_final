"""Incremental offline comparison of V1, direct V2C, and strict adapted V2C."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

from real_game.v2c_calibration.adapter import assess_action, evaluate_adapted, estimate_needs
from real_game.v2c_calibration.cases import load_cases, portable_for_case
from strategies.heuristic.final_v2c import FinalHeuristicV2C
from strategies.heuristic.policy import AdaptiveScorePolicy
from strategies.heuristic.v2c_optimization import canonical_json, write_v2c_json_atomic


TEAM = Path(__file__).resolve().parents[2]
DEFAULT_PROTOCOL = Path(__file__).with_name("protocol.json")
DEFAULT_OUTPUT = TEAM / "real_game" / "results" / "v2c_calibration_offline"
POLICIES = ("v1_portable", "v2c_direct", "v2c_adapted")
SMOKE_CASES = {
    "real_alondra_region3_readonly",
    "synthetic_scarce_drinks",
    "synthetic_container_shortage",
}


def load_protocol(path: Path) -> dict:
    protocol = json.loads(path.read_text(encoding="utf-8"))
    if protocol.get("schema") != "v2c_real_calibration_protocol_v1":
        raise ValueError("unexpected calibration protocol schema")
    if protocol.get("policies") != list(POLICIES):
        raise ValueError("protocol policy set changed")
    if protocol.get("final_evaluation_seeds_used"):
        raise ValueError("offline calibration must not use final evaluation seeds")
    return protocol


def protocol_digest(protocol: dict) -> str:
    return hashlib.sha256(canonical_json(protocol).encode("utf-8")).hexdigest()


def _parameters_v1() -> dict:
    path = TEAM / "strategies" / "heuristic" / "selected_parameters_v1.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _run_v1(case: dict) -> dict:
    observation = portable_for_case(case)
    actions = []
    scores = None
    for _ in range(2):
        policy = AdaptiveScorePolicy(_parameters_v1())
        policy.reset(observation, {"decision_days": 1})
        scores = policy.score_actions(observation)
        actions.append(policy.act(observation))
    return {
        "status": "available",
        "action": actions[0],
        "scores": scores,
        "consistent": actions[0] == actions[1],
        "issues": [],
    }


def _run_direct(case: dict) -> dict:
    observation = case.get("direct_full_observation")
    config = case.get("policy_config")
    if observation is None or config is None:
        return {
            "status": "unavailable",
            "action": None,
            "scores": None,
            "consistent": True,
            "issues": [{"field": "full_v2c_observation", "reason": "real_record_does_not_satisfy_contract"}],
        }
    actions = []
    scores = None
    for _ in range(2):
        policy = FinalHeuristicV2C()
        policy.reset(observation, config)
        scores = policy.score_actions(observation)
        actions.append(policy.act(observation))
    return {
        "status": "available",
        "action": actions[0],
        "scores": scores,
        "consistent": actions[0] == actions[1],
        "issues": [],
    }


def _run_adapted(case: dict) -> dict:
    first = evaluate_adapted(case["measurement"])
    second = evaluate_adapted(case["measurement"])
    return {
        "status": "available" if first["adapter_status"] == "compatible" else "unavailable",
        "adapter_status": first["adapter_status"],
        "action": first["action"],
        "scores": first["scores"],
        "consistent": first["action"] == second["action"] and first["adapter_status"] == second["adapter_status"],
        "issues": first["issues"],
        "feasibility": first["feasibility"],
        "needs": first["needs"],
    }


def evaluate_task(case: dict, policy_name: str) -> dict:
    if policy_name == "v1_portable":
        result = _run_v1(case)
    elif policy_name == "v2c_direct":
        result = _run_direct(case)
    elif policy_name == "v2c_adapted":
        result = _run_adapted(case)
    else:
        raise ValueError(policy_name)
    result.setdefault("needs", estimate_needs(case["measurement"]))
    result.setdefault("feasibility", assess_action(result.get("action"), case["measurement"]))
    result.update({
        "task_id": f"{case['case_id']}|{policy_name}",
        "case_id": case["case_id"],
        "case_title": case["title"],
        "classification": case["classification"],
        "provenance": case["provenance"],
        "policy": policy_name,
        "survival_evidence": False,
    })
    return result


def build_plan(*, smoke: bool) -> list[tuple[dict, str]]:
    cases = load_cases()
    if smoke:
        cases = [case for case in cases if case["case_id"] in SMOKE_CASES]
    return [(case, policy) for case in cases for policy in POLICIES]


def execute(output: Path, protocol_path: Path, *, resume: bool, smoke: bool,
            max_seconds: float | None = None) -> dict:
    protocol = load_protocol(protocol_path)
    limit = float(max_seconds if max_seconds is not None else protocol["max_seconds"])
    if not 0 < limit <= 4 * 60 * 60:
        raise ValueError("max_seconds must be within (0, 14400]")
    output = Path(output)
    checkpoint_path = output / "checkpoint.json"
    if output.exists() and not resume:
        raise FileExistsError("output exists; use --resume or a new directory")
    if resume:
        if not checkpoint_path.is_file():
            raise FileNotFoundError("resume requires checkpoint.json")
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if checkpoint.get("protocol_sha256") != protocol_digest(protocol):
            raise ValueError("protocol changed since checkpoint creation")
        if bool(checkpoint.get("smoke")) != bool(smoke):
            raise ValueError("resume smoke mode mismatch")
    else:
        output.mkdir(parents=True, exist_ok=False)
        checkpoint = {
            "schema": "v2c_real_calibration_checkpoint_v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "protocol_sha256": protocol_digest(protocol),
            "protocol": protocol,
            "smoke": bool(smoke),
            "status": "running",
            "elapsed_seconds": 0.0,
            "results": {},
        }
        write_v2c_json_atomic(checkpoint_path, checkpoint)

    plan = build_plan(smoke=smoke)
    started = time.monotonic()
    prior_elapsed = float(checkpoint.get("elapsed_seconds", 0.0))
    try:
        for case, policy_name in plan:
            task_id = f"{case['case_id']}|{policy_name}"
            if task_id in checkpoint["results"]:
                continue
            if prior_elapsed + time.monotonic() - started >= limit:
                checkpoint["status"] = "time_limit"
                break
            checkpoint["results"][task_id] = evaluate_task(case, policy_name)
            checkpoint["elapsed_seconds"] = prior_elapsed + time.monotonic() - started
            checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
            write_v2c_json_atomic(checkpoint_path, checkpoint)
        else:
            checkpoint["status"] = "complete"
    except KeyboardInterrupt:
        checkpoint["status"] = "interrupted"
        raise
    finally:
        checkpoint["elapsed_seconds"] = prior_elapsed + time.monotonic() - started
        checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
        checkpoint["completed_tasks"] = len(checkpoint["results"])
        checkpoint["planned_tasks"] = len(plan)
        write_v2c_json_atomic(checkpoint_path, checkpoint)
    return checkpoint


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--max-seconds", type=float)
    args = parser.parse_args(argv)
    checkpoint = execute(args.output, args.protocol, resume=args.resume,
                         smoke=args.smoke, max_seconds=args.max_seconds)
    print(json.dumps({
        "output": str(args.output),
        "status": checkpoint["status"],
        "completed_tasks": checkpoint["completed_tasks"],
        "planned_tasks": checkpoint["planned_tasks"],
        "survival_evidence": False,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

