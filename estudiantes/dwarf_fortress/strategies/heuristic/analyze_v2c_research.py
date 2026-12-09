"""Generate tables, SVG figures, paired comparisons and a consolidated report."""
from __future__ import annotations

from collections import Counter
import argparse
import csv
import json
from pathlib import Path
from statistics import mean

from strategies.heuristic.v2c_optimization import summarize_candidate
from strategies.heuristic.v2c_research import phase_ranking, write_v2c_json_atomic


PAIR_KEYS = ("scenario", "seed", "difficulty", "horizon_days")


def _flatten(row: dict) -> dict:
    return {
        key: (json.dumps(value, sort_keys=True, separators=(",", ":"))
              if isinstance(value, (dict, list)) else value)
        for key, value in row.items()
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    flat = [_flatten(row) for row in rows]
    fields = []
    for row in flat:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(flat)


def _group_summary(episodes: list[dict], keys: tuple[str, ...]) -> list[dict]:
    groups = {}
    for row in episodes:
        group = tuple(row[key] for key in keys)
        groups.setdefault(group, []).append(row)
    result = []
    for group, rows in sorted(groups.items(), key=lambda item: tuple(map(str, item[0]))):
        summary = summarize_candidate(rows)
        result.append({**dict(zip(keys, group)), **summary})
    return result


def paired_comparison(episodes: list[dict], phase: str, left: str, right: str) -> dict:
    selected = [row for row in episodes if row["phase"] == phase]
    left_rows = {tuple(row[key] for key in PAIR_KEYS): row for row in selected
                 if row["policy_id"] == left}
    right_rows = {tuple(row[key] for key in PAIR_KEYS): row for row in selected
                  if row["policy_id"] == right}
    keys = sorted(set(left_rows) & set(right_rows), key=str)
    deltas = {
        metric: [right_rows[key][metric] - left_rows[key][metric] for key in keys]
        for metric in (
            "survival_days", "hydration_unmet_rate", "food_unmet_rate",
            "actions_rejected", "blocked_orders_end_total", "wall_seconds",
            "cpu_seconds",
        )
    }
    return {
        "phase": phase,
        "left": left,
        "right": right,
        "pairs": len(keys),
        "right_survival_wins": sum(value > 0 for value in deltas["survival_days"]),
        "survival_ties": sum(value == 0 for value in deltas["survival_days"]),
        "right_survival_losses": sum(value < 0 for value in deltas["survival_days"]),
        **{
            f"mean_delta_{metric}": mean(values) if values else None
            for metric, values in deltas.items()
        },
    }


def _paired_rows(episodes: list[dict], checkpoint: dict) -> list[dict]:
    result = []
    a_top = checkpoint.get("selections", {}).get("A_top_three", [])
    for candidate in a_top:
        if candidate != "v2c_original":
            result.append(paired_comparison(
                episodes, "A", "v2c_original", candidate
            ))
    best = checkpoint.get("selections", {}).get("B_best")
    if best:
        for candidate in a_top:
            if candidate != best:
                result.append(paired_comparison(episodes, "B", candidate, best))
        for component in (
            "urgency", "future_benefit", "resource_cost", "overproduction"
        ):
            ablated = f"{best}::ablate_{component}"
            result.append(paired_comparison(episodes, "C", best, ablated))
        for comparator in ("v2c_original", "v1_selected_portable"):
            if comparator != best:
                result.append(paired_comparison(episodes, "D", comparator, best))
    return [row for row in result if row["pairs"]]


def _death_causes(episodes: list[dict]) -> list[dict]:
    counts = Counter(
        (row["phase"], row["policy_id"], row["scenario"],
         row["difficulty"], row["first_death_cause"] or "none")
        for row in episodes
    )
    return [
        {
            "phase": key[0], "policy_id": key[1], "scenario": key[2],
            "difficulty": key[3], "cause": key[4], "episodes": value,
        }
        for key, value in sorted(counts.items(), key=lambda item: tuple(map(str, item[0])))
    ]


def _svg_bars(path: Path, rows: list[dict], metric: str, title: str) -> None:
    if not rows:
        return
    width = 1000
    row_height = 28
    height = 70 + len(rows) * row_height
    values = [float(row.get(metric, 0) or 0) for row in rows]
    maximum = max(values) or 1.0
    body = []
    for index, (row, value) in enumerate(zip(rows, values)):
        y = 48 + index * row_height
        bar = 600 * value / maximum
        label = f"{row['phase']} {row['policy_id']}"
        body.append(
            f'<text x="10" y="{y + 14}" font-size="11">{label}</text>'
            f'<rect x="360" y="{y}" width="{bar:.2f}" height="18" fill="#4472c4"/>'
            f'<text x="{365 + bar:.2f}" y="{y + 14}" font-size="11">{value:.6g}</text>'
        )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        f'<rect width="100%" height="100%" fill="white"/>'
        f'<text x="10" y="24" font-size="17" font-weight="bold">{title}</text>'
        + "".join(body) + "</svg>\n"
    )
    path.write_text(svg, encoding="utf-8")


def analyze(output: Path) -> dict:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    checkpoint = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
    episodes = sorted(checkpoint["episodes"].values(), key=lambda row: row["episode_id"])
    rankings = [row for phase in ("A", "B", "C", "D")
                for row in phase_ranking(checkpoint["episodes"], phase)]
    scenario = _group_summary(
        episodes, ("phase", "policy_id", "scenario", "difficulty", "horizon_days")
    ) if episodes else []
    global_summary = _group_summary(episodes, ("phase", "policy_id")) if episodes else []
    paired = _paired_rows(episodes, checkpoint)
    deaths = _death_causes(episodes)
    analysis = {
        "schema_version": 1,
        "status": checkpoint["status"],
        "smoke_test": manifest["smoke_test"],
        "optimization_integrity": manifest["optimization_integrity"],
        "completed_trajectory_count": checkpoint["completed_trajectory_count"],
        "completed_logical_episode_count": checkpoint[
            "completed_logical_episode_count"
        ],
        "completed_phases": checkpoint["completed_phases"],
        "selections": checkpoint["selections"],
        "rankings": rankings,
        "global_summary": global_summary,
        "scenario_horizon_summary": scenario,
        "paired_comparisons": paired,
        "death_causes": deaths,
        "action_space_warning": manifest["protocol"]["experiments"]["D"][
            "action_space_warning"
        ],
    }
    analysis_dir = output / "analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    write_v2c_json_atomic(analysis_dir / "analysis.json", analysis)
    write_csv(analysis_dir / "episodes.csv", episodes)
    write_csv(analysis_dir / "rankings.csv", rankings)
    write_csv(analysis_dir / "scenario_horizon_summary.csv", scenario)
    write_csv(analysis_dir / "paired_comparisons.csv", paired)
    write_csv(analysis_dir / "death_causes.csv", deaths)
    _svg_bars(
        analysis_dir / "survival.svg", global_summary,
        "survival_days_mean", "Supervivencia media por fase y política",
    )
    _svg_bars(
        analysis_dir / "food_deficit.svg", global_summary,
        "food_unmet_rate", "Déficit alimentario normalizado por exposición",
    )
    _svg_bars(
        analysis_dir / "hydration_deficit.svg", global_summary,
        "hydration_unmet_rate", "Déficit de hidratación normalizado por exposición",
    )
    original = manifest["optimization_integrity"]
    report = [
        "# Investigación V2C consolidada",
        "",
        f"Estado: `{checkpoint['status']}`. Smoke test: `{manifest['smoke_test']}`.",
        "",
        "## Integridad de la optimización",
        "",
        f"Se verificaron {original['checkpoint_episode_count']} episodios, "
        f"{original['complete_configurations']} configuraciones completas, "
        f"{original['logical_parameter_duplicates']} duplicados lógicos y "
        f"{original['all_horizon_configurations']} configuraciones con 16/16 horizontes. "
        f"V2C original ocupa la posición {original['original_rank']}.",
        "",
        "## Ejecución",
        "",
        f"Trayectorias físicas: {checkpoint['completed_trajectory_count']}; "
        f"registros lógicos: {checkpoint['completed_logical_episode_count']}; "
        f"fases completas: {', '.join(checkpoint['completed_phases']) or 'ninguna'}.",
        "",
        f"Selecciones: `{json.dumps(checkpoint['selections'], sort_keys=True)}`.",
        "",
        "## Interpretación",
        "",
        manifest["protocol"]["experiments"]["D"]["action_space_warning"],
        "",
        "Las tablas, comparaciones pareadas y causas de muerte están en este directorio. "
        "Los hitos menores de B son prefijos exactos de la trayectoria de 3360 días, "
        "no simulaciones independientes.",
        "",
    ]
    (analysis_dir / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    return analysis


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("strategies/heuristic/results/v2c_research"),
    )
    args = parser.parse_args(argv)
    analysis = analyze(args.output)
    print(json.dumps({
        "status": analysis["status"],
        "logical_episodes": analysis["completed_logical_episode_count"],
        "analysis": str(args.output / "analysis" / "analysis.json"),
        "report": str(args.output / "analysis" / "REPORT.md"),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
