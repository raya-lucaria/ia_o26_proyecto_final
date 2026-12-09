"""Strict, read-only audit of the frozen 3100 comparison."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics

SCENARIOS = ("scarce_food", "scarce_drinks", "container_shortage", "combined_scarcity")
POLICIES = ("wait", "threshold", "network", "uct", "puct")
HASH = "f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5"


def audit(root: Path) -> dict:
    checkpoint = root / "policy_value/model.pt"
    actual_hash = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    if actual_hash != HASH:
        raise ValueError(f"selected checkpoint SHA-256 mismatch: {actual_hash}")
    folder = root / "neural_mcts"
    manifest = json.loads((folder / "evaluate_final_3100_manifest.json").read_text(encoding="utf-8"))
    expected = {f"{scenario}_{seed}_{policy}"
                for seed in range(3100, 3104) for scenario in SCENARIOS for policy in POLICIES}
    completed = manifest.get("completed", [])
    if len(completed) != len(set(completed)) or set(completed) != expected:
        raise ValueError(f"manifest: {len(completed)} entries, missing={sorted(expected-set(completed))}, extra={sorted(set(completed)-expected)}")
    if manifest.get("status") != "complete" or manifest.get("checkpoint_sha256") != HASH:
        raise ValueError("manifest status or checkpoint hash mismatch")
    if (manifest.get("mode"), manifest.get("split"), manifest.get("seed_start")) != ("evaluate", "final", 3100):
        raise ValueError("manifest experiment identity mismatch")
    if manifest.get("action_order") != [{"type": "WAIT"}, {"type": "BREW", "quantity": 1},
                                         {"type": "BREW", "quantity": 2},
                                         {"type": "MAKE_BARREL", "quantity": 1},
                                         {"type": "MAKE_BARREL", "quantity": 2}]:
        raise ValueError("manifest action order mismatch")
    limits = manifest.get("limits", {})
    for field, value in {"max_search_sims": 96, "depth": 12, "years": 0.25,
                         "decision_days": 7, "max_episodes": 80}.items():
        if limits.get(field) != value:
            raise ValueError(f"manifest {field}={limits.get(field)}; expected {value}")
    files = list(folder.glob("evaluate_final_*_31??_*.json"))
    expected_names = {f"evaluate_final_{key}.json" for key in expected}
    found_names = {p.name for p in files}
    if found_names != expected_names or len(files) != 80:
        raise ValueError(f"episode files: missing={sorted(expected_names-found_names)}, extra={sorted(found_names-expected_names)}")
    rows = {}
    for key in expected:
        path = folder / f"evaluate_final_{key}.json"
        row = json.loads(path.read_text(encoding="utf-8"))
        scenario, seed, policy = next((s, n, p) for n in range(3100, 3104)
                                      for s in SCENARIOS for p in POLICIES
                                      if f"{s}_{n}_{p}" == key)
        if (row.get("scenario"), row.get("seed"), row.get("policy")) != (scenario, seed, policy):
            raise ValueError(f"identity mismatch: {path.name}")
        if (not 0 <= row["survival_days"] <= 84 or not isinstance(row["capped"], bool)
                or row["capped"] != (row["survival_days"] == 84)):
            raise ValueError(f"survival/censoring invalid: {path.name}")
        for field in ("food_unmet", "hydration_unmet", "invalid_actions", "search_transitions",
                      "wall_seconds", "cpu_seconds", "peak_rss_bytes"):
            if row[field] < 0:
                raise ValueError(f"negative {field}: {path.name}")
        if policy in ("uct", "puct") and row["search_transitions"] <= 0:
            raise ValueError(f"missing search work: {path.name}")
        if policy not in ("uct", "puct") and row["search_transitions"] != 0:
            raise ValueError(f"unexpected search work: {path.name}")
        rows[key] = row
    def stats(items):
        survival = [r["survival_days"] for r in items]
        return {"n": len(items), "mean": statistics.mean(survival),
                "median": statistics.median(survival), "sample_sd": statistics.stdev(survival),
                "min": min(survival), "max": max(survival),
                "horizon_fraction": sum(r["capped"] for r in items) / len(items),
                "food_unmet_mean": statistics.mean(r["food_unmet"] for r in items),
                "hydration_unmet_mean": statistics.mean(r["hydration_unmet"] for r in items),
                "invalid_actions_total": sum(r["invalid_actions"] for r in items),
                "search_transitions_total": sum(r["search_transitions"] for r in items),
                "wall_seconds_total": sum(r["wall_seconds"] for r in items),
                "cpu_seconds_total": sum(r["cpu_seconds"] for r in items)}
    by_policy = {p: stats([r for r in rows.values() if r["policy"] == p]) for p in POLICIES}
    summary = json.loads((folder / "evaluate_final_3100_summary.json").read_text(encoding="utf-8"))
    if set(summary) != set(POLICIES):
        raise ValueError("summary policy set mismatch")
    for policy, calculated in by_policy.items():
        saved = summary[policy]
        if (saved["episodes"] != 16 or saved["mean_survival"] != calculated["mean"]
                or saved["median_survival"] != calculated["median"]
                or saved["search_transitions"] != calculated["search_transitions_total"]):
            raise ValueError(f"summary mismatch: {policy}")
    by_scenario = {s: {p: stats([r for r in rows.values()
                                 if r["scenario"] == s and r["policy"] == p])
                       for p in POLICIES} for s in SCENARIOS}
    pairs = {}
    for a, b in (("puct", "uct"), ("puct", "network"), ("network", "threshold"),
                 ("uct", "threshold"), ("puct", "threshold"), ("network", "wait")):
        differences = [rows[f"{s}_{n}_{a}"]["survival_days"] - rows[f"{s}_{n}_{b}"]["survival_days"]
                       for n in range(3100, 3104) for s in SCENARIOS]
        pairs[f"{a}_minus_{b}"] = {"mean": statistics.mean(differences),
                                     "median": statistics.median(differences),
                                     "sample_sd": statistics.stdev(differences),
                                     "min": min(differences), "max": max(differences),
                                     "positive": sum(d > 0 for d in differences),
                                     "zero": sum(d == 0 for d in differences),
                                     "negative": sum(d < 0 for d in differences)}
    return {"validated_episodes": len(rows), "missing": [], "checkpoint_sha256": actual_hash,
            "by_policy": by_policy, "by_scenario": by_scenario, "paired": pairs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", required=True, type=Path)
    print(json.dumps(audit(parser.parse_args().artifacts), indent=2))
