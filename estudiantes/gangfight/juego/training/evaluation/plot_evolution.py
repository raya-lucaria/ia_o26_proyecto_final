"""Grafica una corrida del bot genético: fitness.png y winrates.png desde generations.csv."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OPPONENTS = [("chase", "win_chase"), ("edge", "win_edge"), ("random", "win_random"), ("passive", "win_passive"),
             ("3 luchadores", "win_ffa3"), ("4 luchadores", "win_ffa4")]


def opponent_columns(rows):
    """Columnas de victorias del CSV (win_*), en su orden. Desde la versión de reglas 4 hay una por combinación de rivales."""
    names = dict((column, name) for name, column in OPPONENTS)
    return [(names.get(column, column[4:]), column) for column in (rows[0] if rows else {}) if column.startswith("win_")]


DUEL_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
GROUP_COLORS = ["#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT = "#3d3d3d"
MUTED = "#8a8a8a"
WINDOW = 25


def short_name(name):
    """Quita los prefijos model: y model5: y separa las combinaciones con espacios."""
    parts = [part.split(":", 1)[1] if part.startswith(("model:", "model5:")) else part for part in name.split("+")]
    return " + ".join(parts)


def split_columns(columns):
    """Separa los duelos (un rival) de las peleas de 3 o 4 luchadores (combinaciones con + y ffa3/ffa4)."""
    groups = [(short_name(n), c) for n, c in columns if "+" in c or c in ("win_ffa3", "win_ffa4")]
    duels = [(short_name(n), c) for n, c in columns if (short_name(n), c) not in groups]
    return duels, groups


def moving_average(values, window):
    """Media de los últimos `window` valores; al inicio usa los que haya."""
    out, total = [], 0.0
    for i, value in enumerate(values):
        total += value
        if i >= window:
            total -= values[i - window]
        out.append(total / min(i + 1, window))
    return out


def _panel(axis, generations, rows, series, colors, chance, title):
    axis.set_title(title, loc="left", fontsize=10, color=TEXT, pad=22)
    for line in chance:
        value, label = line
        axis.axhline(value, color=MUTED, linestyle=(0, (4, 3)), linewidth=.9)
        axis.annotate(label, (generations[0], value), xytext=(4, 3), textcoords="offset points", fontsize=8,
                      color=MUTED)
    ends = []
    for (name, column), color in zip(series, colors):
        smooth = moving_average([row[column] * 100 for row in rows], WINDOW)
        axis.plot(generations, smooth, color=color, linewidth=2, label=name)
        ends.append([smooth[-1], name, color])
    # Etiquetas directas al final de cada línea, separadas para que no se encimen.
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 6)
    for y, name, color in ends:
        axis.annotate(name, (generations[-1], y), xytext=(6, 0), textcoords="offset points",
                      va="center", fontsize=8, color=TEXT)
    axis.set_ylim(-2, 102)
    axis.set_ylabel("% victorias", color=TEXT)
    axis.grid(alpha=.25)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    if series:
        axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=8, frameon=False, ncol=len(series),
                    borderaxespad=0, handlelength=1.6)


def _plot_winrates(rows, generations, run):
    duels, groups = split_columns(opponent_columns(rows))
    panels = [p for p in [("duelos", duels, DUEL_COLORS, [(50, "azar 1v1")]),
                          ("grupos", groups, GROUP_COLORS, [(100 / 3, "azar 3"), (25, "azar 4")])] if p[1]]
    heights = [3] * len(panels) + [1.3]
    figure, axes = plt.subplots(len(panels) + 1, 1, figsize=(11, 2.6 * len(panels) + 2), sharex=True,
                                gridspec_kw={"height_ratios": heights})
    titles = {"duelos": "Duelos 1 contra 1", "grupos": "Peleas de 3 y 4 luchadores"}
    for axis, (key, series, colors, chance) in zip(axes, panels):
        _panel(axis, generations, rows, series, colors, chance, titles[key])
        _mark_phase(axis, rows)
    timeout = axes[-1]
    timeout.plot(generations, moving_average([row["timeout_rate"] * 100 for row in rows], WINDOW),
                 color=MUTED, linewidth=2)
    timeout.set_title("Rondas con tiempo agotado (toda la población)", loc="left", fontsize=10, color=TEXT)
    timeout.set_ylabel("%", color=TEXT)
    timeout.set_ylim(bottom=0)
    timeout.grid(alpha=.25)
    for side in ("top", "right"):
        timeout.spines[side].set_visible(False)
    timeout.set_xlabel("generación", color=TEXT)
    figure.suptitle(f"Victorias del mejor de cada generación, media móvil de {WINDOW} generaciones",
                    x=.01, ha="left", fontsize=12, color=TEXT)
    figure.tight_layout()
    figure.subplots_adjust(right=.8)
    winrates_path = run / "winrates.png"
    figure.savefig(winrates_path, dpi=130)
    plt.close(figure)
    return winrates_path


def read_rows(lines):
    rows = []
    for row in csv.DictReader(lines):
        parsed = {key: float(value) for key, value in row.items()}
        parsed["generation"] = int(parsed["generation"])
        parsed["phase"] = int(parsed["phase"])
        rows.append(parsed)
    return rows


def phase_switch(rows):
    """Primera generación evaluada en la fase 2, o None si la corrida no llegó a ella."""
    return next((row["generation"] for row in rows if row["phase"] >= 2), None)


def _mark_phase(axis, rows):
    switch = phase_switch(rows)
    # Una corrida sembrada arranca en fase 2: no hay cambio que marcar.
    if switch is not None and switch > rows[0]["generation"]:
        axis.axvline(switch, color="#888888", linestyle="--", linewidth=1)
        axis.text(switch, axis.get_ylim()[1], " fase 2", va="top", fontsize=9, color="#555555")


def plot(run):
    run = Path(run)
    with (run / "generations.csv").open(encoding="utf-8") as stream:
        rows = read_rows(stream)
    generations = [row["generation"] for row in rows]

    figure, axis = plt.subplots(figsize=(9, 4.5))
    axis.plot(generations, [row["best"] for row in rows], label="mejor", color="#1f6feb", linewidth=1.6)
    axis.plot(generations, [row["mean"] for row in rows], label="media", color="#d97706", linewidth=1.2)
    lower = [row["mean"] - row["std"] for row in rows]
    upper = [row["mean"] + row["std"] for row in rows]
    axis.fill_between(generations, lower, upper, color="#d97706", alpha=.15, linewidth=0)
    axis.set_xlabel("generación")
    axis.set_ylabel("fitness")
    axis.set_title(f"Evolución de {run.name}")
    axis.grid(alpha=.3)
    axis.legend(loc="lower right")
    _mark_phase(axis, rows)
    figure.tight_layout()
    fitness_path = run / "fitness.png"
    figure.savefig(fitness_path, dpi=130)
    plt.close(figure)

    winrates_path = _plot_winrates(rows, generations, run)
    return [fitness_path, winrates_path]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path, help="Carpeta de la corrida, por ejemplo results/principal-s41")
    args = cli.parse_args()
    for path in plot(args.run):
        print(path)


if __name__ == "__main__":
    main()
