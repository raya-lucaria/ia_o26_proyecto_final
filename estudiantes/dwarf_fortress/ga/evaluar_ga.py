"""Evaluacion en las semillas de prueba (1000-1031) contra las referencias.

La llama `evolucion.py` una sola vez al terminar. Tambien sirve sola, por
ejemplo si una corrida se detiene antes de tiempo (todo se guarda por
generacion):

    python3 ga/evaluar_ga.py ga/runs/<corrida>

Evalua el record (elegido en validacion) y el mejor de la ultima generacion
guardada contra nocap_1_3 y nocap_1_1 decidiendo cada 7 dias (los mejores
heuristicos) y el agente C (el mejor de RL). Dos pruebas pareadas por semilla:
  - de signos sobre los dias (cuenta cualquier ventaja, aunque sea de 3 dias);
  - de McNemar exacta sobre los escapes (solo cuenta llegar o no al tope).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for _p in (str(AQUI.parent / "rl"), str(AQUI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import trabajo  # noqa: E402
from stats import bootstrap_ci, format_table, sign_test, summarize  # noqa: E402

TEST_SEEDS = list(range(1000, 1032))
DAYS_PER_YEAR = 336
REFERENCIAS = {
    "nocap_1_3 (cada 7 d)": ("heur", ("nocap_1_3", 7)),
    "nocap_1_1 (cada 7 d)": ("heur", ("nocap_1_1", 7)),
    "agente C (cada 2 d)": ("c", None),
}


def evaluar_en_prueba(pool, genomas: dict, tope: int) -> dict:
    """`genomas`: etiqueta -> genoma. Imprime la tabla y las pruebas."""
    nombres = list(genomas) + list(REFERENCIAS)
    tareas = [("ga", g, s) for g in genomas.values() for s in TEST_SEEDS]
    tareas += [(t, c, s) for t, c in REFERENCIAS.values() for s in TEST_SEEDS]
    dias = pool.map(trabajo.episodio, tareas, chunksize=1)
    n = len(TEST_SEEDS)
    por_nombre = {k: dias[i * n:(i + 1) * n] for i, k in enumerate(nombres)}

    print(f"\nPRUEBA: semillas {TEST_SEEDS[0]}-{TEST_SEEDS[-1]}, horizonte {tope}d")
    print(format_table([{"name": k, "summary": summarize(v, tope)}
                        for k, v in por_nombre.items()], tope))
    print("\nIC95% de la mediana (bootstrap, 10k remuestreos):")
    for k, v in por_nombre.items():
        lo, hi = bootstrap_ci(v)
        print(f"  {k:28s} [{lo:6.0f}, {hi:6.0f}]")

    pruebas = []
    print("\nPruebas pareadas por semilla (G/P/E = gana/pierde/empata el AG):")
    for g in genomas:
        for r in REFERENCIAS:
            sd = sign_test(por_nombre[g], por_nombre[r])
            se = sign_test([d >= tope for d in por_nombre[g]],
                           [d >= tope for d in por_nombre[r]])
            pruebas.append({"ga": g, "ref": r, "dias": sd, "escapes": se})
            print(f"  {g:24s} vs {r:22s} dias {sd['wins']:2d}G/{sd['losses']:2d}P/"
                  f"{sd['ties']:2d}E p={sd['p']:.4f} | escapes {se['wins']:2d}G/"
                  f"{se['losses']:2d}P p={se['p']:.4f}")
    print("\nAVISO: los episodios en el tope estan censurados por la derecha.")
    return {"semillas": TEST_SEEDS, "tope": tope, "dias": por_nombre,
            "resumen": {k: summarize(v, tope) for k, v in por_nombre.items()},
            "pruebas": pruebas}


def main() -> None:
    p = argparse.ArgumentParser(description="Evalua una corrida del AG en prueba")
    p.add_argument("corrida", help="carpeta de la corrida (ga/runs/<nombre>)")
    p.add_argument("--procesos", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    a = p.parse_args()
    run = Path(a.corrida)
    prog = json.loads((run / "progreso.json").read_text())
    args = prog["args"]
    genomas = {}
    if (run / "mejor.json").exists():
        rec = json.loads((run / "mejor.json").read_text())
        genomas[f"AG record (gen {rec['gen']})"] = rec["genoma"]
    apt = prog["aptitudes"]
    mejor_ultima = prog["poblacion"][max(range(len(apt)), key=apt.__getitem__)]
    genomas[f"AG ultima gen ({prog['gen']})"] = mejor_ultima
    tope = int(round(args["anios"] * DAYS_PER_YEAR))
    with Pool(a.procesos, initializer=trabajo.iniciar,
              initargs=(args["escenario"], args["dificultad"], args["anios"])) as pool:
        res = evaluar_en_prueba(pool, genomas, tope)
    res["genomas"] = genomas
    (run / "prueba.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(f"\nguardado en {run / 'prueba.json'}")


if __name__ == "__main__":
    main()
