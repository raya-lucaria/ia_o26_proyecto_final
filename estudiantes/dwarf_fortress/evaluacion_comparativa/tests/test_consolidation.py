from __future__ import annotations

import csv
import json
from pathlib import Path
import tempfile
import unittest

from evaluacion_comparativa.consolidate_results import (
    ValidationError,
    paired_tables,
    seed_overlap_rows,
    validate_combined,
    validate_run,
)


def write_json(path: Path, value: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def episode(run_id: str, manifest_id: str, strategy: str, group: str, oracle: bool, seed: int) -> dict:
    job_id = f"{strategy}-{seed}"
    survival = 10 + seed
    return {
        "schema_version": 1, "status": "complete", "run_id": run_id,
        "manifest_id": manifest_id, "job_id": job_id, "strategy": strategy,
        "group": group, "oracle": oracle, "scenario": "scarce_food",
        "environment_seed": seed, "policy_seed": 0, "horizon_days": 168,
        "decision_days": 1, "native_decision_days": 1,
        "frequency_override": False, "difficulty": "normal", "enemies": "off",
        "randomized_start": False, "parameters_unchanged": True,
        "parameter_fingerprint_before": "same", "parameter_fingerprint_after": "same",
        "restricted_survival_days": survival, "censored": False,
        "food_unmet_dwarf_days": 1, "hydration_unmet_dwarf_days": 2,
        "drinks_produced": 3, "actions_rejected": 0, "pending_orders_total": 0,
        "dwarf_days_alive": 50, "wall_seconds": 0.1, "cpu_seconds": 0.1,
        "search_seconds": 0.0, "search_transitions": 0, "peak_rss_bytes": 1024,
        "decisions": 10, "alive_at_end": 6,
    }


def make_run(root: Path, run_id: str, strategies: list[tuple[str, str, bool]], seeds: list[int]) -> Path:
    run = root / run_id
    manifest_id = f"manifest-{run_id}"
    preflight = {
        name: {
            "group": group, "oracle": oracle, "native_decision_days": 1,
            "sources": [], "artifacts": [], "dependencies": [],
        }
        for name, group, oracle in strategies
    }
    manifest = {
        "schema_version": 1, "run_id": run_id, "manifest_id": manifest_id,
        "experiment": {
            "strategies": [name for name, _, _ in strategies],
            "scenarios": ["scarce_food"], "environment_seeds": seeds,
            "policy_seeds": [0], "horizon_days": 168,
            "decision_days_override": None, "difficulty": "normal", "enemies": "off",
            "randomized_start": False, "comparison_mode": "frozen-systems",
            "new_final_seed_set_selected": False, "reserved_final_seeds_used": False,
            "search_depth": 12, "search_simulations": 96, "artifact_root": str(root / "models"),
        },
        "strategy_preflight": preflight, "simulator": {"mechanics_commit": "m", "portable_interface_commit": "p"},
        "evaluator_source_sha256": "e", "repository": {"branch": "b", "head": "h"},
        "host": {"python": "3", "platform": "x", "psutil": "5"},
    }
    write_json(run / "manifest.json", manifest)
    episodes = []
    for name, group, oracle in strategies:
        for seed in seeds:
            row = episode(run_id, manifest_id, name, group, oracle, seed)
            episodes.append(row)
            write_json(run / "episodes" / f"{row['job_id']}.json", row)
            job = {key: row[key] for key in ("run_id", "manifest_id", "job_id", "strategy", "scenario", "environment_seed", "policy_seed", "horizon_days", "decision_days")}
            write_json(run / "jobs" / f"{row['job_id']}.json", job)
    scalar_fields = sorted({key for row in episodes for key, value in row.items() if isinstance(value, (str, int, float, bool)) or value is None})
    with (run / "episodes_valid.csv").open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=scalar_fields)
        writer.writeheader()
        writer.writerows(episodes)
    from evaluacion_comparativa.consolidate_results import evaluator_style_summary
    groups = {"portable": {}, "oracle": {}, "extended": {}}
    for name, group, _ in strategies:
        groups[group][name] = evaluator_style_summary([row for row in episodes if row["strategy"] == name])
    write_json(run / "aggregate.json", {
        "schema_version": 1, "run_id": run_id, "manifest_id": manifest_id,
        "valid_episode_count": len(episodes), "invalid_episode_count": 0,
        "invalid_episodes": [], "groups": groups, "paired_comparison_complete": True,
        "incomplete_pairs": [],
    })
    write_json(run / "incomplete_pairs.json", [])
    return run


class ConsolidationTests(unittest.TestCase):
    def test_validate_run_detects_missing_episode(self):
        with tempfile.TemporaryDirectory() as directory:
            run = make_run(Path(directory), "run", [("wait", "portable", False)], [1, 2])
            (run / "episodes" / "wait-2.json").unlink()
            with self.assertRaises(ValidationError):
                validate_run(run)

    def test_validate_run_detects_logical_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            run = make_run(Path(directory), "run", [("wait", "portable", False)], [1])
            duplicate = json.loads((run / "episodes" / "wait-1.json").read_text(encoding="utf-8"))
            duplicate["job_id"] = "duplicate"
            write_json(run / "episodes" / "duplicate.json", duplicate)
            with self.assertRaises(ValidationError):
                validate_run(run)

    def test_validate_combined_detects_incompatible_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_a = make_run(root, "a", [(name, "portable", False) for name in (
                "wait", "portable_threshold", "adaptive_score_v1", "neural_v3_controlled")], [1])
            run_b = make_run(root, "b", [
                ("policy_value", "portable", False), ("pure_mcts", "oracle", True),
                ("neural_guided_mcts", "oracle", True), ("agente_c", "extended", False),
            ], [1])
            manifest = json.loads((run_b / "manifest.json").read_text(encoding="utf-8"))
            manifest["experiment"]["search_simulations"] = 48
            write_json(run_b / "manifest.json", manifest)
            combined = validate_combined((validate_run(run_a), validate_run(run_b)))
            self.assertFalse(combined["configuration_equivalent"])
            self.assertIn("experiment.search_simulations", combined["configuration_discrepancies"])

    def test_validate_combined_accepts_incremental_ninth_strategy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_a = make_run(root, "a", [(name, "portable", False) for name in (
                "wait", "portable_threshold", "adaptive_score_v1", "neural_v3_controlled")], [1])
            run_b = make_run(root, "b", [
                ("policy_value", "portable", False), ("pure_mcts", "oracle", True),
                ("neural_guided_mcts", "oracle", True), ("agente_c", "extended", False),
            ], [1])
            run_c = make_run(root, "c", [("agente_ga", "extended", False)], [1])
            manifest_c = json.loads((run_c / "manifest.json").read_text(encoding="utf-8"))
            manifest_c["evaluator_source_sha256"] = "new-evaluator"
            manifest_c["repository"]["head"] = "new-head"
            write_json(run_c / "manifest.json", manifest_c)
            combined = validate_combined((
                validate_run(run_a), validate_run(run_b), validate_run(run_c),
            ))
            self.assertEqual(len(combined["episodes"]), 9)
            self.assertEqual(combined["strategies"][-1], "agente_ga")
            self.assertTrue(combined["configuration_equivalent"])
            self.assertFalse(combined["provenance_equivalent"])
            self.assertEqual(
                set(combined["provenance_discrepancies"]),
                {"evaluator_source_sha256", "repository.head"},
            )

    def test_validate_combined_rejects_missing_historical_strategy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            strategies = [
                (name, "portable", False)
                for name in STRATEGY_ORDER_FOR_TEST if name != "agente_c"
            ]
            run_a = make_run(root, "missing-a", strategies[:4], [1])
            run_b = make_run(root, "missing-b", strategies[4:], [1])
            with self.assertRaisesRegex(ValidationError, "faltan políticas"):
                validate_combined((validate_run(run_a), validate_run(run_b)))

    def test_paired_tables_counts_wins_ties_losses(self):
        rows = []
        for seed, wait_value, threshold_value in ((1, 10, 12), (2, 12, 12), (3, 14, 12)):
            for strategy, value in (("wait", wait_value), ("portable_threshold", threshold_value)):
                rows.append({
                    "strategy": strategy, "scenario": "scarce_food",
                    "environment_seed": seed, "policy_seed": 0,
                    "restricted_survival_days": value,
                })
            for strategy in set(STRATEGY_ORDER_FOR_TEST) - {"wait", "portable_threshold"}:
                rows.append({
                    "strategy": strategy, "scenario": "scarce_food",
                    "environment_seed": seed, "policy_seed": 0,
                    "restricted_survival_days": threshold_value,
                })
        _, summaries = paired_tables(rows)
        result = next(row for row in summaries if row["baseline"] == "wait" and row["strategy"] == "portable_threshold" and row["scope"] == "global")
        self.assertEqual((result["wins"], result["ties"], result["losses"]), (1, 1, 1))
        _, focused = paired_tables(
            rows, baselines=("wait",), targets=("portable_threshold",),
        )
        self.assertEqual(
            [(row["baseline"], row["strategy"]) for row in focused if row["scope"] == "global"],
            [("wait", "portable_threshold")],
        )

    def test_seed_overlap_audit_flags_agente_c(self):
        rows = {row["strategy"]: row for row in seed_overlap_rows([42, 211, 313])}
        self.assertEqual(rows["agente_c"]["documented_overlap_seeds"], "42 211 313")
        self.assertEqual(rows["agente_c"]["assessment"], "confirmed_overlap")
        self.assertEqual(rows["agente_ga"]["documented_overlap_seeds"], "42 211 313")
        self.assertEqual(rows["neural_v3_controlled"]["documented_overlap_count"], 0)


STRATEGY_ORDER_FOR_TEST = (
    "wait", "portable_threshold", "adaptive_score_v1", "neural_v3_controlled",
    "policy_value", "pure_mcts", "neural_guided_mcts", "agente_c",
)


if __name__ == "__main__":
    unittest.main()
