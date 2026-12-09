"""Build the compact, versionable evidence package from immutable local results."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil


HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = HERE / "evidence" / "v2c_publication_c12264b"
RESULTS = HERE / "results"
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_FOLDER_BYTES = 50 * 1024 * 1024
PROHIBITED_PARTS = {
    "datos", "modelos", "node_modules", ".venv", "venv", "__pycache__",
    ".ipynb_checkpoints", "wandb", "mlruns",
}


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def flatten(row: dict) -> dict:
    return {
        key: canonical_json(value) if isinstance(value, (dict, list)) else value
        for key, value in row.items()
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    flat = [flatten(row) for row in rows]
    fields: list[str] = []
    for row in flat:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        if not fields:
            return
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(flat)


def copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def require_new(path: Path) -> None:
    if path.exists():
        raise FileExistsError(f"generated target already exists: {path}")


def pilot_rows() -> tuple[list[dict], list[dict], list[dict]]:
    rows = []
    summaries = []
    paired = []
    sources = (
        ("pilot_v2a_v2b", RESULTS / "v2_initial_pilot" / "results.json"),
        ("pilot_v2c", RESULTS / "v2c_initial_pilot" / "results.json"),
    )
    for phase, path in sources:
        document = load_json(path)
        for row in document["episodes"]:
            policy = row["policy"]
            record = {
                "evidence_phase": phase,
                "record_id": f"{phase}|{policy}|{row['scenario']}|{row['seed']}",
                "trajectory_id": f"{phase}|{policy}|{row['scenario']}|{row['seed']}",
                "derived_record": False,
                **row,
            }
            rows.append(record)
        for scope in ("global_summary", "scenario_summary"):
            for row in document[scope]:
                summaries.append({"evidence_phase": phase, "scope": scope, **row})
        comparisons = document.get("paired_comparisons") or {
            "v2c_vs_v2b": document.get("paired_comparison")
        }
        for name, comparison in comparisons.items():
            if comparison:
                paired.append({
                    "evidence_phase": phase,
                    "comparison": name,
                    **comparison,
                })
    return rows, summaries, paired


def optimization_rows() -> tuple[list[dict], list[dict]]:
    checkpoint = load_json(RESULTS / "v2c_optimization_nightly" / "checkpoint.json")
    episodes = []
    configurations = []
    for candidate_id, record in checkpoint["configurations"].items():
        for row in record["episodes"].values():
            episodes.append({
                "evidence_phase": "optimization",
                "trajectory_id": row["episode_id"],
                "derived_record": False,
                **row,
            })
        configurations.append({
            "candidate_id": candidate_id,
            "is_original_reference": record["is_original_reference"],
            "complete": record["complete"],
            **(record["summary"] or {}),
            "parameters": record["parameters"],
        })
    return episodes, configurations


def research_rows() -> tuple[dict[str, list[dict]], dict]:
    checkpoint = load_json(RESULTS / "v2c_research" / "checkpoint.json")
    phases = {"A": [], "B": [], "C": [], "D": []}
    for row in checkpoint["episodes"].values():
        phases[row["phase"]].append({"evidence_phase": row["phase"], **row})
    return phases, checkpoint


def final_rows() -> list[dict]:
    checkpoint = load_json(RESULTS / "v2c_final_evaluation" / "checkpoint.json")
    return [
        {"evidence_phase": "final", **row}
        for row in checkpoint["episodes"].values()
    ]


def build_data(output: Path) -> dict:
    generated = [
        output / name for name in (
            "parameters", "protocols", "pilots", "optimization", "research",
            "final", "summary", "graphs", "source_reports",
        )
    ]
    for path in generated:
        require_new(path)

    parameters = (
        "selected_parameters_v1.json", "v2_pilot_parameters.json",
        "v2c_pilot_parameters.json", "v2c_final_parameters.json",
    )
    for name in parameters:
        copy(HERE / name, output / "parameters" / name)
    for name in ("V2C_RESEARCH_PROTOCOL.json", "V2C_FINAL_EVALUATION_PROTOCOL.json"):
        copy(HERE / name, output / "protocols" / name)
    copy(
        RESULTS / "v2c_optimization_nightly" / "manifest.json",
        output / "protocols" / "V2C_OPTIMIZATION_MANIFEST.json",
    )

    pilots, pilot_summaries, pilot_paired = pilot_rows()
    if len(pilots) != 84:
        raise ValueError(f"expected 84 pilot records, got {len(pilots)}")
    write_csv(output / "pilots" / "episodes.csv", pilots)
    write_csv(output / "pilots" / "summaries.csv", pilot_summaries)
    write_csv(output / "pilots" / "paired_comparisons.csv", pilot_paired)

    optimization, configurations = optimization_rows()
    if len(optimization) != 3200 or len(configurations) != 200:
        raise ValueError("optimization count mismatch")
    write_csv(output / "optimization" / "episodes.csv", optimization)
    write_csv(output / "optimization" / "configurations.csv", configurations)
    copy(
        RESULTS / "v2c_optimization_nightly" / "ranking.csv",
        output / "optimization" / "ranking_top20.csv",
    )
    copy(
        RESULTS / "v2c_optimization_nightly" / "analysis.json",
        output / "optimization" / "analysis.json",
    )

    research, research_checkpoint = research_rows()
    expected_research = {"A": 240, "B": 360, "C": 200, "D": 240}
    for phase, expected in expected_research.items():
        if len(research[phase]) != expected:
            raise ValueError(f"phase {phase}: expected {expected}, got {len(research[phase])}")
    names = {
        "A": "generalization_episodes.csv",
        "B": "sustainability_episodes.csv",
        "C": "ablation_episodes.csv",
        "D": "robustness_episodes.csv",
    }
    for phase, name in names.items():
        write_csv(output / "research" / name, research[phase])
    research_analysis = RESULTS / "v2c_research" / "analysis"
    for name in (
        "rankings.csv", "paired_comparisons.csv", "scenario_horizon_summary.csv",
        "death_causes.csv", "analysis.json",
    ):
        copy(research_analysis / name, output / "research" / name)

    final = final_rows()
    if len(final) != 360:
        raise ValueError(f"expected 360 final records, got {len(final)}")
    write_csv(output / "final" / "episodes.csv", final)
    final_analysis = RESULTS / "v2c_final_evaluation" / "analysis"
    for name in (
        "global_summary.csv", "scenario_summary.csv", "difficulty_summary.csv",
        "scenario_difficulty_summary.csv", "paired_comparisons.csv",
        "resource_endpoint_summary.csv", "death_causes.csv", "analysis.json",
    ):
        copy(final_analysis / name, output / "final" / name)

    for prefix, directory in (
        ("research", research_analysis), ("final", final_analysis),
    ):
        for name in ("survival.svg", "food_deficit.svg", "hydration_deficit.svg"):
            copy(directory / name, output / "graphs" / f"{prefix}_{name}")

    for name in (
        "V2_PILOT_REPORT.md", "V2C_PILOT_REPORT.md", "V2C_OPTIMIZATION_PREP.md",
    ):
        copy(HERE / name, output / "source_reports" / name)
    copy(research_analysis / "REPORT.md", output / "source_reports" / "V2C_RESEARCH_REPORT.md")
    copy(final_analysis / "REPORT.md", output / "source_reports" / "V2C_FINAL_REPORT.md")

    research_analysis_document = load_json(research_analysis / "analysis.json")
    final_analysis_document = load_json(final_analysis / "analysis.json")
    summary_rows = pilot_summaries + [
        {"evidence_phase": row["phase"], "scope": "global", **row}
        for row in research_analysis_document["global_summary"]
    ] + [
        {"evidence_phase": "final", "scope": "global", **row}
        for row in final_analysis_document["global_summary"]
    ]
    write_csv(output / "summary" / "key_results.csv", summary_rows)
    all_paired = pilot_paired + [
        {"evidence_phase": row["phase"], **row}
        for row in research_analysis_document["paired_comparisons"]
    ] + [
        {"evidence_phase": "final", **row}
        for row in final_analysis_document["paired_comparisons"]
    ]
    write_csv(output / "summary" / "paired_comparisons.csv", all_paired)

    inventory = [
        {"phase": "pilots", "logical_records": 84, "physical_trajectories": 84},
        {"phase": "optimization", "logical_records": 3200, "physical_trajectories": 3200},
        {"phase": "generalization", "logical_records": 240, "physical_trajectories": 240},
        {"phase": "sustainability", "logical_records": 360, "physical_trajectories": 120},
        {"phase": "ablation", "logical_records": 200, "physical_trajectories": 200},
        {"phase": "robustness", "logical_records": 240, "physical_trajectories": 240},
        {"phase": "final", "logical_records": 360, "physical_trajectories": 360},
    ]
    write_csv(output / "summary" / "experiment_inventory.csv", inventory)

    logical = len(pilots) + len(optimization) + sum(map(len, research.values())) + len(final)
    physical = len(pilots) + len(optimization) + len(final)
    physical += sum(len({row["source_trajectory_id"] for row in research[phase]})
                    for phase in research)
    if logical != 4684 or physical != 4444:
        raise ValueError(f"total mismatch: logical={logical}, physical={physical}")
    if research_checkpoint["completed_trajectory_count"] != 800:
        raise ValueError("research physical trajectory count mismatch")
    return {"logical_records": logical, "physical_trajectories": physical}


def write_manifest(output: Path, counts: dict | None = None) -> dict:
    manifest_path = output / "MANIFEST.json"
    sidecar = output / "MANIFEST.sha256"
    files = [
        path for path in output.rglob("*")
        if path.is_file() and path not in {manifest_path, sidecar}
    ]
    records = []
    forbidden = []
    total = 0
    for path in sorted(files):
        relative = path.relative_to(output).as_posix()
        size = path.stat().st_size
        total += size
        parts = set(path.relative_to(output).parts[:-1])
        if parts & PROHIBITED_PARTS or path.name == ".env":
            forbidden.append(relative)
        records.append({"path": relative, "bytes": size, "sha256": sha256(path)})
    oversized = [row["path"] for row in records if row["bytes"] > MAX_FILE_BYTES]
    manifest = {
        "schema_version": 1,
        "evidence_package": "v2c_publication_c12264b",
        "source_commit": "c12264b",
        "manifest_scope": "all package files except MANIFEST.json and MANIFEST.sha256",
        "verified_counts": counts or {
            "logical_records": 4684,
            "physical_trajectories": 4444,
        },
        "file_count": len(records),
        "total_bytes_excluding_manifest": total,
        "limits": {
            "max_file_bytes": MAX_FILE_BYTES,
            "max_project_bytes": MAX_FOLDER_BYTES,
            "oversized_files": oversized,
            "evidence_under_project_limit": total <= MAX_FOLDER_BYTES,
        },
        "prohibited_files_or_directories": forbidden,
        "files": records,
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    sidecar.write_text(f"{sha256(manifest_path)}  MANIFEST.json\n", encoding="ascii")
    if oversized or forbidden or total > MAX_FOLDER_BYTES:
        raise ValueError("evidence package violates publication limits")
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest-only", action="store_true")
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    counts = None if args.manifest_only else build_data(args.output)
    manifest = write_manifest(args.output, counts)
    print(json.dumps({
        "output": str(args.output),
        "logical_records": manifest["verified_counts"]["logical_records"],
        "physical_trajectories": manifest["verified_counts"]["physical_trajectories"],
        "files": manifest["file_count"],
        "bytes": manifest["total_bytes_excluding_manifest"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
