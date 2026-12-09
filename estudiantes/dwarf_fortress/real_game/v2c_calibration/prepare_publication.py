"""Create a compact publication package from immutable calibration results."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
RESULTS = HERE.parent / "results"
OUTPUT = HERE / "publication"
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PROJECT_BYTES = 50 * 1024 * 1024
PROHIBITED = {
    "__pycache__", ".pytest_cache", ".ipynb_checkpoints", "node_modules",
    ".venv", "venv", "wandb", "mlruns",
}

PHASES = {
    "initial_compatibility": ("v2c_calibration_offline", 21, 0, 21),
    "variants_pilot": ("v2c_transfer_nightly_pilot_20261208", 40, 0, 40),
    "transfer_evaluation": ("v2c_transfer_nightly", 169, 0, 169),
    "survival_nightly": ("v2c_hybrid_survival_nightly", 0, 810, 3240),
    "capability_pilot": ("v2c_capability_pilot_20261208", 0, 48, 48),
    "capability_confirmation": ("v2c_capability_confirmation", 0, 720, 1440),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        if not fields:
            return
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def checkpoint_counts(document: dict) -> tuple[int, int, int, str]:
    status = str(document.get("status", "unknown"))
    results = document.get("results")
    if isinstance(results, dict):
        return len(results), 0, len(results), status
    episodes = document.get("episodes", {})
    records = len(episodes)
    if "completed_trajectories" in document:
        physical = len(document["completed_trajectories"])
    else:
        physical = len(document.get("trajectories", {}))
    return 0, physical, records, status


def original_manifest() -> list[dict]:
    rows = []
    for phase, (directory, _, _, _) in PHASES.items():
        root = RESULTS / directory
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            rows.append({
                "phase": phase,
                "source": path.relative_to(PROJECT).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
                "published_copy": not (
                    path.name in {"checkpoint.json", "stdout.log", "stderr.log"}
                    or path.suffix == ".tmp"
                ),
            })
    return rows


def copy_phase_views() -> None:
    for phase, (directory, _, _, _) in PHASES.items():
        source = RESULTS / directory
        target = OUTPUT / "phases" / phase
        for path in sorted(p for p in source.rglob("*") if p.is_file()):
            if path.name in {"checkpoint.json", "stdout.log", "stderr.log"} or path.suffix == ".tmp":
                continue
            copy(path, target / path.relative_to(source))


def phase_inventory() -> list[dict]:
    rows = []
    for phase, (directory, expected_tasks, expected_physical, expected_records) in PHASES.items():
        root = RESULTS / directory
        checkpoint = load_json(root / "checkpoint.json")
        tasks, physical, records, status = checkpoint_counts(checkpoint)
        actual = (tasks, physical, records)
        expected = (expected_tasks, expected_physical, expected_records)
        if actual != expected:
            raise ValueError(f"{phase}: expected {expected}, got {actual}")
        rows.append({
            "phase": phase,
            "status": status,
            "compatibility_tasks": tasks,
            "physical_trajectories": physical,
            "experimental_records": records,
            "source_directory": root.relative_to(PROJECT).as_posix(),
            "source_bytes": sum(p.stat().st_size for p in root.rglob("*") if p.is_file()),
        })
    return rows


def max_horizon_summary(phase: str, directory: str) -> list[dict]:
    document = load_json(RESULTS / directory / "checkpoint.json")
    episodes = list(document["episodes"].values())
    horizon = max(int(row["horizon_days"]) for row in episodes)
    episodes = [row for row in episodes if int(row["horizon_days"]) == horizon]
    result = []
    for policy in sorted({row["policy_id"] for row in episodes}):
        rows = [row for row in episodes if row["policy_id"] == policy]
        n = len(rows)
        result.append({
            "phase": phase,
            "policy": policy,
            "horizon_days": horizon,
            "physical_trajectories": n,
            "survival_mean": sum(row["survival_days"] for row in rows) / n,
            "horizon_fraction": sum(bool(row["censored"]) for row in rows) / n,
            "food_unmet_rate": sum(row["food_unmet_rate"] for row in rows) / n,
            "hydration_unmet_rate": sum(row["hydration_unmet_rate"] for row in rows) / n,
            "actions_rejected": sum(row["actions_rejected"] for row in rows),
            "redundant_orders": sum(row.get("redundant_orders", 0) for row in rows),
            "abstentions": sum(row.get("abstentions", 0) for row in rows),
            "investments": sum(sum(row.get("investments_completed", {}).values()) for row in rows),
        })
    return result


def status_summary() -> list[dict]:
    document = load_json(RESULTS / "v2c_hybrid_survival_nightly" / "checkpoint.json")
    episodes = list(document["episodes"].values())
    horizon = max(row["horizon_days"] for row in episodes)
    rows = [row for row in episodes
            if row["policy_id"] == "v2c_hybrid_protected" and row["horizon_days"] == horizon]
    counts = Counter()
    for row in rows:
        counts.update(row.get("hybrid_diagnostics", {}).get("decision_status_counts", {}))
    return [{"decision_status": key, "count": value} for key, value in sorted(counts.items())]


def policy_hashes() -> list[dict]:
    files = {
        "V1 selected portable parameters": PROJECT / "strategies/heuristic/selected_parameters_v1.json",
        "V1 policy": PROJECT / "strategies/heuristic/policy.py",
        "V2C final parameters": PROJECT / "strategies/heuristic/v2c_final_parameters.json",
        "V2C final policy": PROJECT / "strategies/heuristic/final_v2c.py",
        "Capability-aware variant": HERE / "capability_variant.py",
    }
    return [{
        "artifact": label,
        "path": path.relative_to(PROJECT).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
    } for label, path in files.items()]


def publication_manifest() -> list[dict]:
    rows = []
    for path in sorted(p for p in OUTPUT.rglob("*") if p.is_file()
                       and p.name not in {"MANIFEST.json", "MANIFEST.sha256"}):
        rows.append({
            "path": path.relative_to(OUTPUT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })
    return rows


def write_publication_list() -> None:
    paths = []
    for path in sorted(p for p in HERE.rglob("*") if p.is_file()):
        if any(part in {"__pycache__", ".pytest_cache"} for part in path.parts):
            continue
        paths.append(path.relative_to(PROJECT).as_posix())
    anticipated = {
        (OUTPUT / "PUBLICATION_LIST.txt").relative_to(PROJECT).as_posix(),
        (OUTPUT / "MANIFEST.json").relative_to(PROJECT).as_posix(),
        (OUTPUT / "MANIFEST.sha256").relative_to(PROJECT).as_posix(),
    }
    paths = sorted(set(paths) | anticipated)
    (OUTPUT / "PUBLICATION_LIST.txt").write_text("\n".join(paths) + "\n", encoding="utf-8")


def refresh_manifest() -> dict:
    write_publication_list()
    manifest = publication_manifest()
    validation = validate_package(manifest)
    write_json(OUTPUT / "MANIFEST.json", {
        "schema_version": 1,
        "scope": "v2c calibration-real publication evidence",
        "files": manifest,
        "validation": validation,
    })
    lines = [f"{row['sha256']}  {row['path']}" for row in manifest]
    (OUTPUT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return validation


def validate_package(manifest: list[dict]) -> dict:
    oversize = [row["path"] for row in manifest if row["bytes"] > MAX_FILE_BYTES]
    prohibited = [row["path"] for row in manifest
                  if any(part.lower() in PROHIBITED for part in Path(row["path"]).parts)]
    forbidden_names = [row["path"] for row in manifest
                       if Path(row["path"]).name in {"checkpoint.json", "stdout.log", "stderr.log"}]
    total = sum(row["bytes"] for row in manifest)
    return {
        "files": len(manifest),
        "bytes": total,
        "max_file_bytes": max((row["bytes"] for row in manifest), default=0),
        "limits": {"per_file": MAX_FILE_BYTES, "project": MAX_PROJECT_BYTES},
        "oversize_files": oversize,
        "prohibited_paths": prohibited,
        "forbidden_result_files": forbidden_names,
        "package_within_limits": not oversize and not prohibited and not forbidden_names
                                and total <= MAX_PROJECT_BYTES,
    }


def build() -> None:
    generated = OUTPUT / "generated"
    phases = OUTPUT / "phases"
    if generated.exists() or phases.exists():
        raise FileExistsError("publication output already generated; remove only generated/ and phases/ to rebuild")
    inventory = phase_inventory()
    originals = original_manifest()
    copy_phase_views()
    write_csv(generated / "phase_inventory.csv", inventory)
    survival = []
    survival.extend(max_horizon_summary("survival_nightly", "v2c_hybrid_survival_nightly"))
    survival.extend(max_horizon_summary("capability_pilot", "v2c_capability_pilot_20261208"))
    survival.extend(max_horizon_summary("capability_confirmation", "v2c_capability_confirmation"))
    write_csv(generated / "survival_global.csv", survival)
    write_csv(generated / "hybrid_abstention_causes.csv", status_summary())
    write_csv(generated / "policy_hashes.csv", policy_hashes())
    write_json(generated / "original_sources_manifest.json", originals)

    validation = refresh_manifest()
    if not validation["package_within_limits"]:
        raise ValueError(f"publication limits failed: {validation}")
    print(json.dumps({"inventory": inventory, "validation": validation}, ensure_ascii=False, indent=2))


def verify() -> None:
    manifest = load_json(OUTPUT / "MANIFEST.json")
    mismatches = []
    for row in manifest["files"]:
        path = OUTPUT / row["path"]
        if not path.is_file() or path.stat().st_size != row["bytes"] or sha256(path) != row["sha256"]:
            mismatches.append(row["path"])
    if mismatches:
        raise ValueError(f"manifest mismatches: {mismatches}")
    current = phase_inventory()
    print(json.dumps({"manifest_files": len(manifest["files"]), "mismatches": 0,
                      "phase_inventory": current}, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--refresh-manifest", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify()
    elif args.refresh_manifest:
        print(json.dumps(refresh_manifest(), ensure_ascii=False, indent=2))
    else:
        build()


if __name__ == "__main__":
    main()
