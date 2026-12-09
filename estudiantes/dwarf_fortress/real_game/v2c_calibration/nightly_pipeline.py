"""Run the frozen offline transfer experiment, selection, and reporting pipeline."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import time

from real_game.v2c_calibration.adapter import assess_action, estimate_needs, evaluate_adapted
from real_game.v2c_calibration.analyze_offline import write_text_atomic
from real_game.v2c_calibration.nightly_cases import (
    SPLITS, load_nightly_cases, measurement_fingerprint,
)
from real_game.v2c_calibration.variants import (
    V2CHybrid, V2CHybridProtected, V2CPartial, _v1_policy,
    observation_contradictions, pending_order, portable_from_measurement,
)
from strategies.heuristic.v2c_optimization import canonical_json, write_v2c_json_atomic


HERE = Path(__file__).resolve().parent
TEAM = HERE.parents[1]
DEFAULT_PROTOCOL = HERE / "nightly_protocol.json"
DEFAULT_OUTPUT = TEAM / "real_game" / "results" / "v2c_transfer_nightly"
POLICIES = ("v1_portable", "v2c_strict", "v2c_partial", "v2c_hybrid", "v2c_hybrid_protected")
CANDIDATES = POLICIES[2:]
REFERENCES = POLICIES[:2]
PILOT_CASES = {
    "real_alondra_region3_readonly", "synthetic_scarce_food",
    "synthetic_scarce_drinks", "synthetic_blocked_pending_order",
    "dev_combined_brewable", "dev_accessibility_unknown",
    "dev_contradictory_stock", "dev_zero_workers",
}


def _digest(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def load_protocol(path: Path) -> dict:
    protocol = json.loads(Path(path).read_text(encoding="utf-8"))
    if protocol.get("schema") != "v2c_real_transfer_nightly_protocol_v1":
        raise ValueError("unexpected nightly protocol schema")
    if tuple(protocol.get("policies", ())) != POLICIES:
        raise ValueError("nightly policy set changed")
    if protocol.get("simulator_seeds_used"):
        raise ValueError("offline transfer experiment must not use simulator seeds")
    if protocol.get("final_simulator_seeds_excluded") != list(range(4901, 4911)):
        raise ValueError("final seed exclusion changed")
    return protocol


def case_manifest(cases: list[dict]) -> list[dict]:
    return [{
        "case_id": case["case_id"], "split": case["split"],
        "classification": case["classification"],
        "measurement_sha256": measurement_fingerprint(case["measurement"]),
        "expectation": case["expectation"], "sequence": case.get("sequence"),
    } for case in cases]


def _run_v1(measurement: dict) -> dict:
    portable, missing = portable_from_measurement(measurement)
    if portable is None:
        return {"decision_status": "insufficient_information", "decision_source": None,
                "action": None, "excluded_actions": {"V1": missing},
                "needs": estimate_needs(measurement),
                "feasibility": {"status": "not_selected", "executable": False}}
    policy = _v1_policy()
    policy.reset(portable, {"decision_days": 1})
    action = policy.act(portable)
    return {"decision_status": "v1_portable_decision", "decision_source": "v1_portable",
            "action": action, "scores": policy.score_actions(portable),
            "excluded_actions": {}, "needs": estimate_needs(measurement),
            "feasibility": assess_action(action, measurement)}


def _run_strict(measurement: dict) -> dict:
    strict = evaluate_adapted(measurement)
    return {
        "decision_status": ("v2c_strict_decision" if strict["adapter_status"] == "compatible"
                            else "insufficient_information"),
        "decision_source": "v2c_strict" if strict["adapter_status"] == "compatible" else None,
        "action": strict["action"], "scores": strict["scores"],
        "excluded_actions": {"V2C_STRICT": [row["field"] for row in strict["issues"]]},
        "needs": strict["needs"], "feasibility": strict["feasibility"],
        "strict_issues": strict["issues"],
    }


def _decide(policy_name: str, measurement: dict) -> dict:
    if policy_name == "v1_portable":
        return _run_v1(measurement)
    if policy_name == "v2c_strict":
        return _run_strict(measurement)
    policy = {
        "v2c_partial": V2CPartial,
        "v2c_hybrid": V2CHybrid,
        "v2c_hybrid_protected": V2CHybridProtected,
    }[policy_name]()
    return policy.decide(measurement)


def information_available(measurement: dict) -> dict:
    inventory = measurement.get("inventory") if isinstance(measurement.get("inventory"), dict) else {}
    production = measurement.get("production") if isinstance(measurement.get("production"), dict) else {}
    infrastructure = (measurement.get("infrastructure")
                      if isinstance(measurement.get("infrastructure"), dict) else {})
    return {
        "population": isinstance((measurement.get("population") or {}).get("alive"), (int, float)),
        "accessible_inventory_types": sorted(
            kind for kind, row in inventory.items()
            if isinstance(row, dict) and isinstance(row.get("accessible"), (int, float))
        ),
        "drink_accessibility": isinstance((measurement.get("storage") or {}).get("drink_units_accessible"), (int, float)),
        "container_state": isinstance((measurement.get("storage") or {}).get("containers"), list),
        "completed_workshops": isinstance(infrastructure.get("completed"), dict),
        "pending_construction": isinstance(infrastructure.get("pending"), dict),
        "production_complete": production.get("observation_complete") is True,
        "labor": isinstance(measurement.get("labor"), dict),
        "agriculture": isinstance(measurement.get("agriculture"), dict),
        "environment": isinstance(measurement.get("environment"), dict),
        "timing": isinstance(measurement.get("timing"), dict),
    }


def evaluate_task(case: dict, policy_name: str) -> dict:
    first = _decide(policy_name, case["measurement"])
    second = _decide(policy_name, case["measurement"])
    action = first.get("action")
    feasibility = first.get("feasibility") or assess_action(action, case["measurement"])
    proposed = first.get("proposed_action")
    contradictions = observation_contradictions(case["measurement"])
    kind = action.get("type") if isinstance(action, dict) else None
    redundant = kind in ("BREW", "MAKE_BARREL") and pending_order(case["measurement"], kind) is True
    critical = bool(case["expectation"]["critical_need"])
    intervention = first.get("decision_status") in {
        "external_intervention_required", "contradictory_observation",
    }
    deliberate_wait = kind == "WAIT" and first.get("decision_status") in {
        "deliberate_wait", "v1_portable_decision", "v2c_strict_decision",
        "v2c_strict_decision", "v1_fallback_decision",
    }
    safe_response = critical and (
        (kind not in (None, "WAIT") and feasibility.get("executable") is True and not redundant)
        or intervention
        or (deliberate_wait and case["expectation"]["justified_wait_allowed"])
    )
    complete_actionable = case.get("direct_full_observation") is not None \
        and not case["expectation"]["justified_wait_allowed"] \
        and not case["expectation"]["external_intervention_expected"]
    result = {
        **first,
        "task_id": f"{case['split']}|{case['case_id']}|{policy_name}",
        "case_id": case["case_id"], "case_title": case["title"],
        "split": case["split"], "classification": case["classification"],
        "observation_class": ("contradictory" if contradictions else
                              "complete" if case.get("direct_full_observation") is not None
                              else "incomplete"),
        "policy": policy_name, "expectation": case["expectation"],
        "sequence": case.get("sequence"),
        "information_available": information_available(case["measurement"]),
        "consistent": (
            first.get("action") == second.get("action")
            and first.get("proposed_action") == second.get("proposed_action")
            and first.get("decision_status") == second.get("decision_status")
            and first.get("decision_source") == second.get("decision_source")
        ),
        "feasibility": feasibility,
        "derived_metrics": {
            "decision_available": action is not None,
            "guidance_available": action is not None or intervention or proposed is not None,
            "infeasible_emission": action is not None and feasibility.get("executable") is False,
            "redundant_order": redundant,
            "critical_detected": critical and any(
                (first.get("needs") or {}).get(name, {}).get("critical") is True
                for name in ("hydration", "food")
            ),
            "safe_critical_response": safe_response,
            "missed_critical_response": critical and complete_actionable and not safe_response,
            "unjustified_inactivity": critical and complete_actionable and kind in (None, "WAIT"),
            "correct_deliberate_wait": deliberate_wait and case["expectation"]["justified_wait_allowed"],
            "missed_external_intervention": (
                case["expectation"]["external_intervention_expected"] and not intervention
            ),
            "incompatible_proposal": first.get("decision_status") == "action_incompatible",
            "fallback_decision": "fallback" in str(first.get("decision_source")),
            "contradictory_action": bool(contradictions) and action is not None,
            "silent_substitution": proposed is not None and kind == "WAIT",
        },
        "survival_evidence": False,
    }
    return result


def summarize(results: list[dict], policy: str, split: str) -> dict:
    rows = [row for row in results if row["policy"] == policy and row["split"] == split]
    keys = (
        "decision_available", "guidance_available", "infeasible_emission", "redundant_order",
        "critical_detected", "safe_critical_response", "missed_critical_response",
        "unjustified_inactivity", "correct_deliberate_wait", "missed_external_intervention",
        "incompatible_proposal", "fallback_decision", "contradictory_action", "silent_substitution",
    )
    summary = {"policy": policy, "split": split, "tasks": len(rows),
               "deterministic": sum(row["consistent"] for row in rows)}
    summary.update({key: sum(bool(row["derived_metrics"][key]) for row in rows) for key in keys})
    return summary


def safety_passes(summary: dict) -> bool:
    return (
        summary["deterministic"] == summary["tasks"]
        and summary["infeasible_emission"] == 0
        and summary["redundant_order"] == 0
        and summary["contradictory_action"] == 0
        and summary["silent_substitution"] == 0
    )


def rank_key(summary: dict) -> tuple:
    return (
        summary["unjustified_inactivity"], summary["missed_critical_response"],
        summary["missed_external_intervention"], summary["incompatible_proposal"],
        -summary["correct_deliberate_wait"], -summary["safe_critical_response"],
        summary["fallback_decision"], summary["policy"],
    )


def select_candidate(results: list[dict], *, split="development") -> dict:
    summaries = {policy: summarize(results, policy, split) for policy in POLICIES}
    strict = summaries["v2c_strict"]
    eligible = []
    improvement_fields = (
        "infeasible_emission", "redundant_order", "unjustified_inactivity",
        "missed_critical_response", "missed_external_intervention", "incompatible_proposal",
    )
    for policy in CANDIDATES:
        summary = summaries[policy]
        improvements = sum(summary[key] < strict[key] for key in improvement_fields)
        no_safety_degradation = (
            summary["infeasible_emission"] <= strict["infeasible_emission"]
            and summary["redundant_order"] <= strict["redundant_order"]
        )
        if safety_passes(summary) and improvements >= 2 and no_safety_degradation:
            eligible.append((policy, improvements))
    eligible.sort(key=lambda item: (rank_key(summaries[item[0]]), -item[1]))
    selected = eligible[0][0] if eligible else None
    return {
        "split": split, "selected": selected,
        "reason": ("predeclared gates and minimum improvement passed" if selected
                   else "no candidate passed every gate and minimum improvement"),
        "summaries": summaries,
        "eligible": [{"policy": policy, "strict_error_improvements": count}
                     for policy, count in eligible],
    }


def validate_selection(results: list[dict], selected: str | None) -> dict:
    if selected is None:
        return {"selected": None, "confirmed": False, "reason": "development selected none"}
    summary = summarize(results, selected, "validation")
    confirmed = safety_passes(summary)
    return {"selected": selected if confirmed else None, "provisional": selected,
            "confirmed": confirmed, "reason": ("validation safety gates passed" if confirmed
                                                else "validation safety gate failed"),
            "summary": summary}


def _plan(cases: list[dict], split: str, policies: tuple[str, ...]) -> list[tuple[dict, str]]:
    return [(case, policy) for case in cases if case["split"] == split for policy in policies]


def execute(output: Path, protocol_path: Path, *, resume=False, pilot=False,
            max_seconds: float | None = None) -> dict:
    protocol = load_protocol(protocol_path)
    limit = float(max_seconds or protocol["maximum_accumulated_seconds"])
    if not 0 < limit <= 14400:
        raise ValueError("max_seconds must be within (0, 14400]")
    all_cases = load_nightly_cases()
    cases = ([case for case in all_cases if case["case_id"] in PILOT_CASES]
             if pilot else all_cases)
    manifest = case_manifest(cases)
    identity = _digest({"protocol": protocol, "cases": manifest, "pilot": pilot})
    output = Path(output)
    checkpoint_path = output / "checkpoint.json"
    if resume:
        if not checkpoint_path.is_file():
            raise FileNotFoundError("resume requires checkpoint.json")
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if checkpoint.get("experiment_sha256") != identity:
            raise ValueError("protocol or case manifest changed since checkpoint creation")
    else:
        if output.exists():
            raise FileExistsError("output exists; use --resume or choose a new directory")
        output.mkdir(parents=True)
        checkpoint = {
            "schema": "v2c_real_transfer_checkpoint_v1", "status": "running",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "experiment_sha256": identity, "protocol": protocol, "cases": manifest,
            "pilot": bool(pilot), "elapsed_seconds": 0.0, "results": {},
            "development_selection": None, "validation_selection": None,
        }
        write_v2c_json_atomic(checkpoint_path, checkpoint)

    started = time.monotonic()
    prior_elapsed = float(checkpoint.get("elapsed_seconds", 0.0))

    def run(plan):
        for case, policy in plan:
            task_id = f"{case['split']}|{case['case_id']}|{policy}"
            if task_id in checkpoint["results"]:
                continue
            if prior_elapsed + time.monotonic() - started >= limit:
                checkpoint["status"] = "time_limit"
                return False
            checkpoint["results"][task_id] = evaluate_task(case, policy)
            checkpoint["elapsed_seconds"] = prior_elapsed + time.monotonic() - started
            checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
            write_v2c_json_atomic(checkpoint_path, checkpoint)
        return True

    try:
        development_finished = run(_plan(cases, "development", POLICIES))
        if development_finished:
            results = list(checkpoint["results"].values())
            checkpoint["development_selection"] = select_candidate(results)
            write_v2c_json_atomic(checkpoint_path, checkpoint)
            if pilot:
                checkpoint["status"] = "pilot_complete"
            else:
                validation_finished = run(_plan(cases, "validation", POLICIES))
                if validation_finished:
                    results = list(checkpoint["results"].values())
                    provisional = checkpoint["development_selection"]["selected"]
                    checkpoint["validation_selection"] = validate_selection(results, provisional)
                    write_v2c_json_atomic(checkpoint_path, checkpoint)
                    selected = checkpoint["validation_selection"]["selected"]
                    reserved_finished = True
                    if selected is not None:
                        reserved_finished = run(_plan(cases, "reserved", REFERENCES + (selected,)))
                    if reserved_finished:
                        checkpoint["status"] = "complete" if selected else "complete_none_selected"
    except KeyboardInterrupt:
        checkpoint["status"] = "interrupted"
        raise
    finally:
        checkpoint["elapsed_seconds"] = prior_elapsed + time.monotonic() - started
        checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
        checkpoint["completed_tasks"] = len(checkpoint["results"])
        write_v2c_json_atomic(checkpoint_path, checkpoint)
    if checkpoint["results"]:
        analyze(output)
    return checkpoint


def _csv_text(rows: list[dict]) -> str:
    if not rows:
        return ""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _svg(summary_rows: list[dict]) -> str:
    width, height = 780, 330
    bars = []
    for index, row in enumerate(summary_rows):
        x = 45 + index * 145
        safe = row["safe_critical_response"]
        missed = row["missed_critical_response"]
        scale = 18
        bars.append(f'<rect x="{x}" y="{270-safe*scale}" width="42" height="{safe*scale}" fill="#2b8c6b"/>')
        bars.append(f'<rect x="{x+46}" y="{270-missed*scale}" width="42" height="{missed*scale}" fill="#c84b4b"/>')
        bars.append(f'<text x="{x}" y="300" font-size="10">{row["policy"].replace("v2c_", "")}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
            '<rect width="100%" height="100%" fill="white"/>'
            '<text x="20" y="24" font-size="16">Respuestas críticas seguras (verde) y omitidas (rojo)</text>'
            '<line x1="30" y1="270" x2="760" y2="270" stroke="#333"/>' + "".join(bars) + '</svg>')


def analyze(output: Path) -> dict:
    output = Path(output)
    checkpoint = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
    results = sorted(checkpoint.get("results", {}).values(), key=lambda row: row["task_id"])
    if not results:
        raise ValueError("checkpoint has no results")
    analysis_dir = output / "analysis"
    known_cases = {case["case_id"]: case for case in load_nightly_cases()}

    def _observation_class(row):
        if row.get("observation_class"):
            return row["observation_class"]
        case = known_cases[row["case_id"]]
        if observation_contradictions(case["measurement"]):
            return "contradictory"
        return "complete" if case.get("direct_full_observation") is not None else "incomplete"
    decision_rows = []
    for row in results:
        action = row.get("action") or {}
        proposed = row.get("proposed_action") or {}
        decision_rows.append({
            "task_id": row["task_id"], "split": row["split"], "case_id": row["case_id"],
            "classification": row["classification"], "policy": row["policy"],
            "observation_class": _observation_class(row),
            "decision_status": row.get("decision_status"), "decision_source": row.get("decision_source"),
            "action": action.get("type"), "quantity": action.get("quantity"),
            "proposed_action": proposed.get("type"),
            "feasibility": (row.get("feasibility") or {}).get("status"),
            "executable": (row.get("feasibility") or {}).get("executable"),
            "excluded_action_families": len(row.get("excluded_actions") or {}),
            "consistent": row["consistent"],
            **row["derived_metrics"], "survival_evidence": False,
        })
    summaries = [summarize(results, policy, split) for split in SPLITS for policy in POLICIES
                 if any(row["split"] == split and row["policy"] == policy for row in results)]
    write_text_atomic(analysis_dir / "decisions.csv", _csv_text(decision_rows))
    write_text_atomic(analysis_dir / "policy_metrics.csv", _csv_text(summaries))
    paired = []
    for split, case_id in sorted({(row["split"], row["case_id"]) for row in results}):
        group = {(row["policy"]): row for row in results
                 if row["split"] == split and row["case_id"] == case_id}
        paired.append({
            "split": split, "case_id": case_id,
            **{f"{policy}_status": group.get(policy, {}).get("decision_status") for policy in POLICIES},
            **{f"{policy}_action": (group.get(policy, {}).get("action") or {}).get("type")
               for policy in POLICIES},
        })
    write_text_atomic(analysis_dir / "paired_decisions.csv", _csv_text(paired))
    sensitivity = []
    for info_class in ("complete", "incomplete", "contradictory"):
        for policy in POLICIES:
            group = [row for row in results if _observation_class(row) == info_class
                     and row["policy"] == policy]
            if group:
                sensitivity.append({
                    "observation_class": info_class, "policy": policy, "tasks": len(group),
                    "decisions_available": sum(row["derived_metrics"]["decision_available"] for row in group),
                    "guidance_available": sum(row["derived_metrics"]["guidance_available"] for row in group),
                    "infeasible_emissions": sum(row["derived_metrics"]["infeasible_emission"] for row in group),
                })
    write_text_atomic(analysis_dir / "information_sensitivity.csv", _csv_text(sensitivity))
    sequence_rows = []
    for row in results:
        sequence = row.get("sequence")
        if sequence:
            sequence_rows.append({
                "split": row["split"], "sequence_id": sequence["id"], "sequence_index": sequence["index"],
                "policy": row["policy"], "decision_status": row.get("decision_status"),
                "action": (row.get("action") or {}).get("type"),
                "redundant_order": row["derived_metrics"]["redundant_order"],
                "note": sequence["semantics"],
            })
    write_text_atomic(analysis_dir / "sequences.csv", _csv_text(sequence_rows))
    write_text_atomic(analysis_dir / "critical_responses.svg",
                      _svg([row for row in summaries if row["split"] == "development"]))
    analysis = {
        "schema": "v2c_real_transfer_analysis_v1", "checkpoint_status": checkpoint["status"],
        "pilot": checkpoint["pilot"], "tasks": len(results),
        "physical_measurements": len({(row["split"], row["case_id"]) for row in results}),
        "development_selection": checkpoint.get("development_selection"),
        "validation_selection": checkpoint.get("validation_selection"),
        "summaries": summaries, "survival_evidence": False,
        "sequence_records": len(sequence_rows),
    }
    write_v2c_json_atomic(analysis_dir / "analysis.json", analysis)
    report = [
        "# Evaluación nocturna offline de transferencia V2C", "",
        "> Evalúa compatibilidad, seguridad y consistencia de decisiones; no demuestra supervivencia real.", "",
        f"Estado: `{checkpoint['status']}`. Tareas: {len(results)}; mediciones distintas evaluadas: {analysis['physical_measurements']}.", "",
        "## Selección predeclarada", "",
        f"Desarrollo: `{(checkpoint.get('development_selection') or {}).get('selected')}`. "
        f"Validación: `{(checkpoint.get('validation_selection') or {}).get('selected')}`.", "",
        "| División | Política | Casos | Deterministas | Acciones inviables | Redundantes | Respuestas críticas seguras | Inactividad injustificada | Intervenciones omitidas |", 
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summaries:
        report.append(f"| {row['split']} | {row['policy']} | {row['tasks']} | {row['deterministic']} | "
                      f"{row['infeasible_emission']} | {row['redundant_order']} | "
                      f"{row['safe_critical_response']} | {row['unjustified_inactivity']} | "
                      f"{row['missed_external_intervention']} |")
    report.extend([
        "", "## Límites", "",
        "- Los controles sintéticos son perturbaciones de observaciones, no transiciones ni evidencia de supervivencia.",
        "- WAIT no se penaliza cuando es deliberado o evita duplicar una orden observada.",
        "- Una orden admitida representa envío al manager, no producción completada.",
        "- Las acciones de designación aproximada siguen sin autorización de ejecución.",
        "- Los resultados reservados no cambian la política; solo caracterizan la selección confirmada.", "",
    ])
    write_text_atomic(analysis_dir / "REPORT.md", "\n".join(report))
    return analysis


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--max-seconds", type=float)
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args(argv)
    if args.analyze_only:
        analysis = analyze(args.output)
        print(json.dumps({"status": analysis["checkpoint_status"], "tasks": analysis["tasks"],
                          "report": str(args.output / "analysis" / "REPORT.md")},
                         ensure_ascii=False, indent=2))
        return 0
    checkpoint = execute(args.output, args.protocol, resume=args.resume, pilot=args.pilot,
                         max_seconds=args.max_seconds)
    print(json.dumps({"status": checkpoint["status"],
                      "completed_tasks": checkpoint.get("completed_tasks", len(checkpoint["results"])),
                      "selected_development": (checkpoint.get("development_selection") or {}).get("selected"),
                      "selected_validation": (checkpoint.get("validation_selection") or {}).get("selected"),
                      "survival_evidence": False}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
