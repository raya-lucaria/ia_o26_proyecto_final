"""Analyze a complete or partial independent V2C final evaluation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from strategies.heuristic.analyze_v2c_research import (
    _death_causes,
    _group_summary,
    _svg_bars,
    paired_comparison,
    write_csv,
)
from strategies.heuristic.v2c_optimization import write_v2c_json_atomic


def _resource_summary(episodes: list[dict]) -> list[dict]:
    groups = {}
    for row in episodes:
        key = (row["policy_id"], row["scenario"], row["difficulty"])
        groups.setdefault(key, []).append(row)
    result = []
    for (policy, scenario, difficulty), rows in sorted(groups.items()):
        def avg(path):
            values = []
            for row in rows:
                value = row["resources"]
                for name in path:
                    value = value[name]
                values.append(value)
            return mean(values)
        result.append({
            "policy_id": policy,
            "scenario": scenario,
            "difficulty": difficulty,
            "episodes": len(rows),
            "food_available_mean": avg(("inventory_available", "FOOD")),
            "plants_available_mean": avg(("inventory_available", "PLANT")),
            "seeds_available_mean": avg(("inventory_available", "SEEDS")),
            "wood_available_mean": avg(("inventory_available", "WOOD")),
            "stone_available_mean": avg(("inventory_available", "STONE")),
            "drinks_accessible_mean": avg(("drinks_accessible",)),
            "empty_barrels_mean": avg(("empty_barrels_available",)),
            "wild_food_remaining_mean": avg(("natural_reserves", "wild_food")),
            "trees_remaining_mean": avg(("natural_reserves", "trees")),
            "natural_stone_remaining_mean": avg(("natural_reserves", "stone")),
            "farm_tiles_mean": avg(("infrastructure", "FARM_TILES")),
        })
    return result


def analyze(output: Path) -> dict:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    checkpoint = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
    episodes = sorted(checkpoint["episodes"].values(), key=lambda row: row["episode_id"])
    global_summary = _group_summary(episodes, ("policy_id",)) if episodes else []
    scenario_summary = _group_summary(
        episodes, ("policy_id", "scenario")
    ) if episodes else []
    difficulty_summary = _group_summary(
        episodes, ("policy_id", "difficulty")
    ) if episodes else []
    scenario_difficulty = _group_summary(
        episodes, ("policy_id", "scenario", "difficulty")
    ) if episodes else []
    pairs = []
    for left, right in (
        ("v2c_original", "v2c_optimized_final"),
        ("v1_selected_portable", "v2c_optimized_final"),
        ("v1_selected_portable", "v2c_original"),
    ):
        comparison = paired_comparison(episodes, "FINAL", left, right)
        if comparison["pairs"]:
            pairs.append(comparison)
    resources = _resource_summary(episodes) if episodes else []
    deaths = _death_causes(episodes)
    analysis = {
        "schema_version": 1,
        "experiment": "v2c_independent_final_evaluation",
        "status": checkpoint["status"],
        "smoke_test": manifest["smoke_test"],
        "completed_episodes": checkpoint["completed_episode_count"],
        "expected_episodes": manifest["expected_episode_count"],
        "global_summary": global_summary,
        "scenario_summary": scenario_summary,
        "difficulty_summary": difficulty_summary,
        "scenario_difficulty_summary": scenario_difficulty,
        "paired_comparisons": pairs,
        "resource_endpoint_summary": resources,
        "death_causes": deaths,
        "interface_warning": manifest["protocol"]["interpretation_warning"],
        "post_evaluation_rule": manifest["protocol"]["post_evaluation_rule"],
    }
    directory = output / "analysis"
    directory.mkdir(parents=True, exist_ok=True)
    write_v2c_json_atomic(directory / "analysis.json", analysis)
    write_csv(directory / "episodes.csv", episodes)
    write_csv(directory / "global_summary.csv", global_summary)
    write_csv(directory / "scenario_summary.csv", scenario_summary)
    write_csv(directory / "difficulty_summary.csv", difficulty_summary)
    write_csv(directory / "scenario_difficulty_summary.csv", scenario_difficulty)
    write_csv(directory / "paired_comparisons.csv", pairs)
    write_csv(directory / "resource_endpoint_summary.csv", resources)
    write_csv(directory / "death_causes.csv", deaths)
    _svg_bars(
        directory / "survival.svg",
        [{"phase": "FINAL", **row} for row in global_summary],
        "survival_days_mean", "Supervivencia media - evaluación final",
    )
    _svg_bars(
        directory / "food_deficit.svg",
        [{"phase": "FINAL", **row} for row in global_summary],
        "food_unmet_rate", "Déficit alimentario normalizado - evaluación final",
    )
    _svg_bars(
        directory / "hydration_deficit.svg",
        [{"phase": "FINAL", **row} for row in global_summary],
        "hydration_unmet_rate", "Déficit de hidratación normalizado - evaluación final",
    )
    report = [
        "# Evaluación final independiente de V2C",
        "",
        f"Estado: `{checkpoint['status']}`. Episodios: "
        f"{checkpoint['completed_episode_count']}/{manifest['expected_episode_count']}. "
        f"Smoke test: `{manifest['smoke_test']}`.",
        "",
        "## Protocolo",
        "",
        "La política `cfg_9038ea8ed0d9` quedó congelada antes de abrir las "
        "semillas 4901–4910. Los resultados de esta evaluación no pueden usarse "
        "para ajustar parámetros ni seleccionar otra configuración.",
        "",
        "## Comparabilidad",
        "",
        manifest["protocol"]["interpretation_warning"],
        "",
        "Las métricas agregadas, desgloses, comparaciones pareadas, recursos "
        "finales, causas de muerte y gráficas están en los archivos de este directorio.",
        "",
    ]
    (directory / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    return analysis


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("strategies/heuristic/results/v2c_final_evaluation"),
    )
    args = parser.parse_args(argv)
    result = analyze(args.output)
    print(json.dumps({
        "status": result["status"],
        "completed_episodes": result["completed_episodes"],
        "analysis": str(args.output / "analysis" / "analysis.json"),
        "report": str(args.output / "analysis" / "REPORT.md"),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
