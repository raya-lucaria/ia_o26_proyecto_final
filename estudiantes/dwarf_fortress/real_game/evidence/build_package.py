"""Build a compact evidence package from recorded real-game artifacts.

This command is offline-only. It never calls DFHack and never changes a save.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_ROOT = Path(os.environ.get("ARTEFACTOS", ROOT.parent / "dwarf_research_artifacts"))
SIM = ROOT / "simulator"
RESULTS = Path(__file__).resolve().parents[1] / "results"
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SIM))
sys.path.insert(0, str(ROOT / "strategies" / "policy_value"))
sys.path.insert(0, str(ROOT / "ga"))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def source_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid_observation(obs):
    if not isinstance(obs, dict):
        return False
    required = ("time", "population", "inventory", "storage", "production",
                "status", "supported_actions")
    if any(key not in obs for key in required):
        return False
    time = obs.get("time", {})
    return isinstance(time, dict) and isinstance(time.get("year"), int) and isinstance(time.get("year_tick"), int)


def trial_observations():
    rows = []
    for path in sorted(RESULTS.glob("*.json")):
        try:
            doc = read_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if doc.get("source") != "real_dwarf_fortress_dfhack":
            continue
        for result in doc.get("results", []):
            obs = result.get("observation")
            if not valid_observation(obs):
                continue
            rows.append({
                "provenance": {"file": path.name, "sha256": source_hash(path),
                               "captured_at": doc.get("captured_at"),
                               "source": doc.get("source"), "policy": doc.get("policy")},
                "trajectory": obs.get("world_folder") or result.get("world_folder") or doc.get("world_folder"),
                "save": result.get("save") or doc.get("save"),
                "time": result.get("time"),
                "observation": obs,
                "facilities": result.get("before_facilities"),
                "citizen_ids": result.get("baseline_ids"),
                "action": result.get("requested"),
                "action_status": {"selected": result.get("requested"),
                                   "submitted": result.get("submissions"),
                                   "job_started": None, "job_completed": None,
                                   "state_change_observed": bool(result.get("after_inventory") or result.get("after_orders"))},
            })
    # Same source/time/save/observation is one observation; action attempts remain in actions.csv.
    unique = {}
    for row in rows:
        key = (row["save"], tuple(row["time"] or ()), row["provenance"]["sha256"])
        unique.setdefault(key, row)
    return list(unique.values())


def calibration_observations():
    rows = []
    for path in sorted((SIM / "results" / "measurements").glob("*.json")):
        try:
            doc = read_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if doc.get("source") != "real_dfhack_read_only":
            continue
        if not isinstance(doc.get("year"), int) or not isinstance(doc.get("year_tick"), int):
            continue
        normalized = {
            "schema_version": "raw_dfhack_snapshot",
            "source": doc.get("source"),
            "time": {"year": doc.get("year"), "year_tick": doc.get("year_tick"),
                     "absolute_ticks": None},
            "population": {"current_citizen_ids": [u.get("id") for u in doc.get("citizens", []) if isinstance(u, dict)]},
            "inventory": {"raw_items": doc.get("items", []), "by_type": None, "accessible_units": None},
            "storage": {"barrels_total": None, "empty_unflagged_barrels": None,
                        "drink_units_total": None, "drink_units_accessible": None},
            "production": {"queued_orders": doc.get("orders", []), "ongoing_jobs": None,
                            "completed_jobs": None},
            "infrastructure": {"workshops": None}, "status": {"paused": doc.get("paused")},
            "supported_actions": {"WAIT": True, "BREW": None, "MAKE_BARREL": None},
            "unavailable": ["typed_inventory", "accessibility", "workshops", "job_history"]}
        rows.append({"provenance": {"file": str(path.relative_to(ROOT)), "sha256": source_hash(path),
                                    "captured_at": doc.get("captured_at"),
                                    "source": doc.get("source")},
                     "trajectory": doc.get("world_folder"), "save": doc.get("save"),
                     "time": [doc.get("year"), doc.get("year_tick")],
                     "observation": normalized, "raw_observation": doc, "facilities": None,
                     "citizen_ids": [u.get("id") for u in doc.get("citizens", []) if isinstance(u, dict)],
                     "action": None, "action_status": {"selected": None,
                     "submitted": False, "job_started": None, "job_completed": None,
                     "state_change_observed": False}})
    return rows


def replay(rows):
    from strategies.heuristic.policy import AdaptiveScorePolicy
    policies = [("AdaptiveScorePolicyV1", "available", AdaptiveScorePolicy(
        json.loads((ROOT / "strategies" / "heuristic" / "selected_parameters_v1.json").read_text()))) ]
    try:
        from strategies.policy_value.policy import PolicyValuePolicy
        checkpoint = ARTIFACT_ROOT / "policy_value" / "model.pt"
        if checkpoint.is_file():
            policies.append(("PolicyValuePolicy", "available", PolicyValuePolicy(checkpoint)))
        else:
            policies.append(("PolicyValuePolicy", "unavailable: checkpoint missing", None))
    except Exception as exc:
        policies.append(("PolicyValuePolicy", f"unavailable: {type(exc).__name__}", None))
    # These names are deliberately reported when their implementation is absent
    # from this checkout or requires incompatible hidden simulator fields.
    policies.extend([( "FinalHeuristicV2C", "unavailable: research branch not present", None),
                     ("AgenteGA", "unavailable: requires extended simulator observation", None),
                     ("AgenteGAMulti", "unavailable: requires extended simulator observation", None),
                     ("RealModelBasedMCTS", "unavailable: requires surrogate simulator state", None)])
    output = []
    missing = {
        "FinalHeuristicV2C": ["research branch policy module"],
        "AgenteGA": ["storage.drink_units_accessible", "storage.empty_available", "production.queued/running", "environment.difficulty"],
        "AgenteGAMulti": ["multi-agent policy module", "storage.drink_units_accessible", "production.queued/running"],
        "RealModelBasedMCTS": ["surrogate simulator binding", "belief state", "job timing"],
    }
    for row in rows:
        for name, status, policy in policies:
            requested = ""
            reason = status
            if policy is not None:
                try:
                    policy.reset(row["observation"], {"decision_days": 1})
                    requested = json.dumps(policy.act(row["observation"]), separators=(",", ":"))
                    reason = "replayed against recorded portable observation"
                except Exception as exc:
                    status = f"incompatible: {type(exc).__name__}"
                    reason = str(exc)
            output.append({"provenance_file": row["provenance"]["file"],
                           "save": row["save"], "trajectory": row["trajectory"],
                           "time": json.dumps(row["time"]), "policy": name,
                           "status": status, "requested_action": requested,
                           "native_decision_cadence": "1 day" if name != "PolicyValuePolicy" else "checkpoint-defined",
                           "missing_input_fields": "; ".join(missing.get(name, [])),
                           "approximation_level": "none: recorded portable fields" if name == "AdaptiveScorePolicyV1" else "none: unavailable",
                           "game_supported_actions": json.dumps((row["observation"] or {}).get("supported_actions", {}), separators=(",", ":")),
                           "executable": "unknown: capability/resource fields incomplete",
                           "reason": reason})
    return output


def main():
    rows = calibration_observations() + trial_observations()
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "observations.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    with (OUT / "actions.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["provenance_file", "source_sha256", "save", "trajectory", "time", "selected", "submitted", "accepted_or_designated", "job_started", "job_completed", "state_change_observed"])
        writer.writeheader()
        for row in rows:
            status = row["action_status"]
            writer.writerow({"provenance_file": row["provenance"]["file"], "source_sha256": row["provenance"]["sha256"], "save": row["save"],
                             "trajectory": row["trajectory"], "time": json.dumps(row["time"]),
                             "selected": json.dumps(status["selected"]),
                             "submitted": json.dumps(status["submitted"]),
                             "accepted_or_designated": "unknown",
                             "job_started": "unknown", "job_completed": "unknown",
                             "state_change_observed": status["state_change_observed"]})
    replay_rows = replay(rows)
    with (OUT / "policy_replay.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(replay_rows[0]) if replay_rows else ["policy"])
        writer.writeheader(); writer.writerows(replay_rows)
    manifest = [{"file": row["provenance"]["file"], "sha256": row["provenance"]["sha256"]} for row in rows]
    (OUT / "source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (OUT / "package_meta.json").write_text(json.dumps({"schema": "hermy_evidence_v2",
        "offline_only": True, "observation_count": len(rows), "replay_count": len(replay_rows)}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"observations": len(rows), "replays": len(replay_rows)}))


if __name__ == "__main__":
    main()
