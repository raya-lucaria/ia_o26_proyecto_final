"""Gráficas del análisis global: victorias por rival, todos contra todos y cómo pierde cada genético."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def eliminations(folder, cand):
    """Cómo eliminan al genético: lanzado fuera (3 s), noqueado y sacado (4 s) u orilla/empujón, por ronda."""
    import glob
    k = dict(lanzado=0, noqueado=0, orilla=0); n = 0
    for f in glob.glob(str(folder / "bots" / cand / "*" / "round-*.jsonl")):
        n += 1; thrown = koed = -10**9
        for line in open(f, encoding="utf-8"):
            e = json.loads(line); t = e["type"]; tick = e.get("tick", 0)
            if t == "throw" and e.get("other") == 0 and e["slot"] != 0: thrown = tick
            elif t == "ko" and e["slot"] == 0: koed = tick
            elif t == "elimination" and e["slot"] == 0:
                k["lanzado" if tick - thrown <= 150 else "noqueado" if tick - koed <= 200 else "orilla"] += 1
    return {key: v / max(1, n) for key, v in k.items()}


def heat(ax, data, rows, cols, title, fmt="{:.0f}"):
    im = ax.imshow(data, cmap="RdYlGn", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(cols)), cols, fontsize=9, rotation=25, ha="right")
    ax.set_yticks(range(len(rows)), rows, fontsize=9)
    for i in range(len(rows)):
        for j in range(len(cols)):
            if not np.isnan(data[i, j]):
                ax.text(j, i, fmt.format(data[i, j]), ha="center", va="center", fontsize=8)
    ax.set_title(title, loc="left", fontsize=11)
    return im


def main(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    bots, duels = d["bots"], d["duelos"]
    cands = list(bots)
    names = [c[8:] for c in cands]
    matchups = list(next(iter(bots.values())))

    # 1. Victorias contra los demás bots, con el total.
    wins = np.array([[100 * bots[c][m]["tasa"] for m in matchups] for c in cands])
    total = [100 * sum(bots[c][m]["ganadas"] for m in matchups) / sum(bots[c][m]["jugadas"] for m in matchups)
             for c in cands]
    wins = np.column_stack([wins, total])
    fig, ax = plt.subplots(figsize=(12, 5.5))
    heat(ax, wins, names, matchups + ["TOTAL"], f"% de victorias contra los demás bots ({d['rondas_por_enfrentamiento']} rondas, física de pelea, sin viento)")
    fig.tight_layout(); fig.savefig(path.parent / "victorias.png", dpi=130)

    # 2. Todos contra todos: % de victorias de la fila contra la columna.
    n = len(names)
    rr = np.full((n, n), np.nan)
    for key, r in duels.items():
        x, y = key.split("|")
        i, j = names.index(x), names.index(y)
        rr[i, j] = 100 * r["a"] / max(1, r["jugadas"])
        rr[j, i] = 100 * r["b"] / max(1, r["jugadas"])
    score = np.nanmean(rr, axis=1)
    order = np.argsort(-score)
    rr = rr[order][:, order]
    labels = [f"{names[k]} ({score[k]:.0f} %)" for k in order]
    fig, ax = plt.subplots(figsize=(9, 7))
    heat(ax, rr, labels, [names[k] for k in order], "Todos contra todos: % de victorias de la fila contra la columna")
    fig.tight_layout(); fig.savefig(path.parent / "todos_contra_todos.png", dpi=130)

    # 3. Cómo pierde y cómo pelea: promedio por ronda en todos los enfrentamientos contra bots.
    def per_round(c, k):
        return sum(bots[c][m][k] for m in matchups) / sum(bots[c][m]["jugadas"] for m in matchups)
    panels = [("noqueado", "Lo noquean"), (None, "Cómo lo eliminan"), ("eliminado", "Lo eliminan (total)"),
              ("noqueos", "Noquea"), ("lanzados", "Lanza"), ("eliminaciones", "Saca rivales")]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), sharex=True)
    colors = plt.cm.tab10(range(len(cands)))
    elim = [eliminations(path.parent, c[8:]) for c in cands]
    for ax, (key, title) in zip(axes.flat, panels):
        if key is None:
            bottom = np.zeros(len(cands))
            for part, label, color in [("lanzado", "lanzado fuera", "#d63031"), ("noqueado", "noqueado y sacado", "#6a4ce2"),
                                       ("orilla", "orilla o empujón", "#fdcb6e")]:
                vals = np.array([e[part] for e in elim])
                ax.bar(range(len(cands)), vals, bottom=bottom, color=color, label=label)
                bottom += vals
            ax.legend(frameon=False, fontsize=8)
        else:
            ax.bar(range(len(cands)), [per_round(c, key) for c in cands], color=colors)
        ax.set_title(f"{title} por ronda", loc="left", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e5e5e5"); ax.set_axisbelow(True)
    for ax in axes[1]:
        ax.set_xticks(range(len(cands)), names, rotation=35, ha="right", fontsize=9)
    fig.suptitle("Cómo pelea y cómo pierde cada genético (todos los enfrentamientos contra bots)", x=.01, ha="left")
    fig.tight_layout(); fig.savefig(path.parent / "fallas.png", dpi=130)

    # Tabla de texto para el resumen.
    print(f"{'candidato':10}{'total':>7}{'rr':>6}{'noqd':>6}{'solo':>6}{'elim':>6}{'noq':>6}{'lanz':>6}{'saca':>6}{'t.ag':>6}")
    for k, c in enumerate(cands):
        ta = sum(bots[c][m]["tiempo_agotado"] for m in matchups)
        print(f"{names[k]:10}{total[k]:7.1f}{score[k]:6.0f}" + "".join(f"{per_round(c, s):6.2f}" for s in
              ["noqueado", "cayo_solo", "eliminado", "noqueos", "lanzados", "eliminaciones"]) + f"{ta:6d}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
