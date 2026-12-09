"""Generate CSV and Markdown reports from an offline V2C calibration checkpoint."""
from __future__ import annotations

import argparse
import csv
import errno
import io
import json
import os
from pathlib import Path
import time
import uuid

from real_game.v2c_calibration.adapter import ACTION_COMPATIBILITY
from strategies.heuristic.v2c_optimization import write_v2c_json_atomic


def _is_access_error(error: OSError) -> bool:
    return (isinstance(error, PermissionError)
            or getattr(error, "winerror", None) in {5, 32, 33}
            or getattr(error, "errno", None) in {errno.EACCES, errno.EPERM, errno.EBUSY})


def write_text_atomic(path: Path, text: str, attempts: int = 6) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        for attempt in range(attempts):
            try:
                os.replace(temporary, path)
                return
            except OSError as error:
                if not _is_access_error(error) or attempt + 1 >= attempts:
                    raise
                time.sleep(0.05 * (2 ** attempt))
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass


def _csv_text(rows: list[dict], fields: list[str]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def analyze(output: Path) -> dict:
    output = Path(output)
    checkpoint = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
    results = list(checkpoint.get("results", {}).values())
    if not results:
        raise ValueError("checkpoint contains no offline results")
    analysis_dir = output / "analysis"

    rows = []
    for result in sorted(results, key=lambda row: row["task_id"]):
        action = result.get("action") or {}
        needs = result.get("needs") or {}
        hydration = needs.get("hydration") or {}
        food = needs.get("food") or {}
        feasibility = result.get("feasibility") or {}
        rows.append({
            "task_id": result["task_id"],
            "case_id": result["case_id"],
            "classification": result["classification"],
            "policy": result["policy"],
            "status": result["status"],
            "action": action.get("type"),
            "quantity": action.get("quantity", 1) if action else None,
            "consistent": result.get("consistent"),
            "feasibility": feasibility.get("status"),
            "executable": feasibility.get("executable"),
            "hydration_critical": hydration.get("critical"),
            "hydration_basis": hydration.get("basis"),
            "food_critical": food.get("critical"),
            "food_basis": food.get("basis"),
            "missing_fields": len(result.get("issues") or []),
            "survival_evidence": False,
        })
    fields = list(rows[0])
    write_text_atomic(analysis_dir / "decisions.csv", _csv_text(rows, fields))

    paired = []
    for case_id in sorted({row["case_id"] for row in rows}):
        group = {row["policy"]: row for row in rows if row["case_id"] == case_id}
        paired.append({
            "case_id": case_id,
            "classification": next(iter(group.values()))["classification"],
            "v1_action": group.get("v1_portable", {}).get("action"),
            "direct_v2c_action": group.get("v2c_direct", {}).get("action"),
            "adapted_v2c_action": group.get("v2c_adapted", {}).get("action"),
            "direct_status": group.get("v2c_direct", {}).get("status"),
            "adapted_status": group.get("v2c_adapted", {}).get("status"),
            "adapted_feasibility": group.get("v2c_adapted", {}).get("feasibility"),
        })
    write_text_atomic(
        analysis_dir / "paired_decisions.csv",
        _csv_text(paired, list(paired[0])),
    )

    action_rows = [
        {"action": action, **details}
        for action, details in ACTION_COMPATIBILITY.items()
    ]
    action_fields = []
    for row in action_rows:
        for key in row:
            if key not in action_fields:
                action_fields.append(key)
    write_text_atomic(
        analysis_dir / "action_compatibility.csv",
        _csv_text(action_rows, action_fields),
    )

    policy_summary = {}
    for policy in sorted({row["policy"] for row in rows}):
        group = [row for row in rows if row["policy"] == policy]
        policy_summary[policy] = {
            "tasks": len(group),
            "available": sum(row["status"] == "available" for row in group),
            "consistent": sum(row["consistent"] is True for row in group),
            "real_recorded_tasks": sum(row["classification"] == "real_recorded" for row in group),
            "actions_not_admitted": sum(row["feasibility"] == "not_admitted" for row in group),
        }
    analysis = {
        "schema": "v2c_real_calibration_analysis_v1",
        "checkpoint_status": checkpoint.get("status"),
        "smoke": checkpoint.get("smoke"),
        "tasks": len(rows),
        "real_recorded_tasks": sum(row["classification"] == "real_recorded" for row in rows),
        "synthetic_control_tasks": sum(row["classification"] == "synthetic_control" for row in rows),
        "policy_summary": policy_summary,
        "survival_evidence": False,
    }
    write_v2c_json_atomic(analysis_dir / "analysis.json", analysis)

    report = [
        "# Evaluación offline de transferencia V2C",
        "",
        "> Este reporte mide compatibilidad de interfaz y consistencia de decisiones. No mide supervivencia real.",
        "",
        f"Estado del checkpoint: `{checkpoint.get('status')}`. Tareas: {len(rows)}. "
        f"Registros reales: {analysis['real_recorded_tasks']}; controles sintéticos: {analysis['synthetic_control_tasks']}.",
        "",
        "## Resumen por política",
        "",
        "| Política | Tareas | Disponibles | Deterministas | Acciones no admitidas |",
        "|---|---:|---:|---:|---:|",
    ]
    for policy, summary in policy_summary.items():
        report.append(
            f"| {policy} | {summary['tasks']} | {summary['available']} | "
            f"{summary['consistent']} | {summary['actions_not_admitted']} |"
        )
    report.extend([
        "",
        "## Decisiones pareadas",
        "",
        "| Caso | Origen | V1 | V2C directa | V2C adaptada | Estado adaptado |",
        "|---|---|---|---|---|---|",
    ])
    for row in paired:
        report.append(
            f"| {row['case_id']} | {row['classification']} | {row['v1_action'] or '—'} | "
            f"{row['direct_v2c_action'] or '—'} | {row['adapted_v2c_action'] or '—'} | "
            f"{row['adapted_status']} / {row['adapted_feasibility'] or '—'} |"
        )
    report.extend([
        "",
        "## Límites y siguiente prueba supervisada",
        "",
        "- Los conteos `unflagged` no prueban accesibilidad ni reserva real.",
        "- Una orden BREW o MAKE_BARREL admitida solo prueba envío al manager, no inicio ni finalización.",
        "- GATHER_FOOD, GATHER_WOOD y EXPAND_FARM tienen semántica de designación aproximada y no se ejecutan aquí.",
        "- La siguiente prueba útil requiere Still terminado, un contenedor vacío observado, accesibilidad explícita, "
        "estado de orden/trabajo antes y después, y un intervalo corto supervisado.",
        "- No deben ajustarse parámetros con estos casos ni con las semillas finales 4901–4910.",
        "",
    ])
    write_text_atomic(analysis_dir / "REPORT.md", "\n".join(report))
    return analysis


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = analyze(args.output)
    print(json.dumps({
        "status": result["checkpoint_status"],
        "tasks": result["tasks"],
        "report": str(args.output / "analysis" / "REPORT.md"),
        "survival_evidence": False,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
