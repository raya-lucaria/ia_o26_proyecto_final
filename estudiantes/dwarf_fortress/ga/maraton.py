"""Maraton nocturno del AG.

1. Corrida principal desde poblacion aleatoria.
2. Si la principal termina antes de `--continuar-antes`, se encadenan rondas
   hasta el cierre (la decision se toma una sola vez, con la hora en que
   termino la principal). La poblacion inicial de cada ronda MEZCLA a los
   mejores de todas las corridas anteriores (records y mejores de su ultima
   generacion), sus cruces mutados y unos cuantos aleatorios para no perder
   diversidad.
3. Ninguna generacion termina despues de `--cierre`.
4. Fase final: el ganador se elige en una validacion AMPLIADA (semillas nuevas
   2032-..., disjuntas de entrenamiento, validacion y prueba). Las corridas ya
   eligieron sus records mirando muchas veces las mismas 32 semillas de
   validacion; eso premia la suerte, y semillas nuevas lo corrigen. Despues,
   prueba (1000-1031) UNA sola vez.

Uso (desde estudiantes/dwarf_fortress/):
    python3 ga/maraton.py --base ga/runs/maraton
    python3 ga/maraton.py --base ga/runs/maraton --reanudar   # tras un corte
"""
from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for _p in (str(AQUI.parent / "rl"), str(AQUI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import trabajo  # noqa: E402
from evaluar_ga import evaluar_en_prueba  # noqa: E402
from evolucion import DAYS_PER_YEAR, guardar_json, limite_epoch  # noqa: E402
from politica import aleatorio, cruzar, describir, mutar, reparar  # noqa: E402
from stats import format_table, summarize  # noqa: E402


def reloj(t: float = None) -> str:
    return time.strftime("%H:%M", time.localtime(t if t is not None else time.time()))


def log(msg: str) -> None:
    print(f"[maraton {reloj()}] {msg}", flush=True)


def correr(args: list) -> int:
    cmd = [sys.executable, "-u", str(AQUI / "evolucion.py")] + [str(x) for x in args]
    log("$ " + " ".join(cmd[1:]))
    return subprocess.run(cmd).returncode


def leer(run: Path):
    """-> (record, mejor de la ultima generacion, poblacion ordenada por aptitud)."""
    prog = json.loads((run / "progreso.json").read_text())
    rec = json.loads((run / "mejor.json").read_text())
    apt, pob = prog["aptitudes"], prog["poblacion"]
    orden = sorted(range(len(pob)), key=lambda i: -apt[i])
    return rec, prog["gen"], [pob[i] for i in orden]


def clave(g: dict) -> tuple:
    return tuple(sorted(reparar(g).items()))


def poblacion_mezclada(runs, n: int, rng: random.Random, aleatorios: int) -> list:
    elite, vistos = [], set()
    for run in reversed(runs):              # la corrida mas reciente primero
        rec, _gen, orden = leer(run)
        for g in [rec["genoma"]] + orden[:8]:
            if clave(g) not in vistos:
                vistos.add(clave(g))
                elite.append(reparar(g))
    elite = elite[:n // 2]
    hijos = []
    while len(elite) + len(hijos) < n - aleatorios:
        if len(elite) >= 2:
            p1, p2 = rng.sample(elite, 2)
            hijos.append(mutar(cruzar(p1, p2, rng), rng, 0.3, 0.2))
        else:
            hijos.append(mutar(elite[0], rng, 0.3, 0.2))
    return elite + hijos + [aleatorio(rng) for _ in range(n - len(elite) - len(hijos))]


def main() -> None:
    p = argparse.ArgumentParser(description="Maraton nocturno del AG")
    p.add_argument("--base", default=str(AQUI / "runs" / "maraton"))
    p.add_argument("--continuar-antes", default="07:00",
                   help="se encadenan rondas hasta el cierre solo si la principal termina "
                        "antes de esta hora (HH:MM o epoch)")
    p.add_argument("--cierre", default="09:35", help="ninguna generacion termina despues")
    p.add_argument("--margen-min", type=float, default=15.0,
                   help="no empezar una ronda si faltan menos de estos minutos al cierre")
    p.add_argument("--poblacion", type=int, default=40)
    p.add_argument("--generaciones", type=int, default=40)
    p.add_argument("--semillas-gen", type=int, default=16)
    p.add_argument("--gen-ronda", type=int, default=25)
    p.add_argument("--semillas-ronda", type=int, default=24,
                   help="mas semillas en las rondas: distinguir entre individuos buenos")
    p.add_argument("--aleatorios-ronda", type=int, default=4)
    p.add_argument("--semillas-val2", type=int, default=64)
    p.add_argument("--procesos", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    p.add_argument("--reanudar", action="store_true",
                   help="reanudar la principal y las rondas que ya existan (tras un corte)")
    p.add_argument("--sin-prueba", action="store_true",
                   help="no evaluar en prueba al final (para probar la maraton)")
    a = p.parse_args()

    base = Path(a.base)
    base.mkdir(parents=True, exist_ok=True)
    continuar = limite_epoch(a.continuar_antes)
    cierre = limite_epoch(a.cierre)
    log(f"rondas extra solo si la principal termina antes de las {reloj(continuar)}; "
        f"cierre de la evolucion a las {reloj(cierre)}")
    comunes = ["--procesos", a.procesos, "--sin-prueba", "--hasta", cierre]

    runs = []
    principal = base / "principal"
    args = ["--out", principal, "--poblacion", a.poblacion, "--generaciones",
            a.generaciones, "--semillas-gen", a.semillas_gen, "--semilla", 0] + comunes
    if a.reanudar and (principal / "progreso.json").exists():
        args.append("--reanudar")
    correr(args)
    if (principal / "mejor.json").exists():
        runs.append(principal)

    # Se decide UNA vez, con la hora en que termino la principal. (Antes se
    # revisaba la hora antes de cada ronda: una ronda que acababa a las 7:09
    # cortaba la maraton aunque quedaran horas hasta el cierre.)
    prog_p = principal / "progreso.json"
    fin_principal = prog_p.stat().st_mtime if prog_p.exists() else time.time()
    seguir = fin_principal < continuar
    log(f"la principal termino a las {reloj(fin_principal)}: "
        + ("se encadenan rondas hasta el cierre" if seguir else "sin rondas extra"))

    rng = random.Random(12345)
    ronda = 0
    while runs and seguir and time.time() + a.margen_min * 60 < cierre:
        ronda += 1
        out = base / f"ronda_{ronda}"
        out.mkdir(parents=True, exist_ok=True)
        # Se genera aunque se reanude, para que el rng avance igual que sin corte.
        pob0 = poblacion_mezclada(runs, a.poblacion, rng, a.aleatorios_ronda)
        extra = []
        if a.reanudar and (out / "progreso.json").exists():
            extra = ["--reanudar"]
            log(f"ronda {ronda}: ya existe, se reanuda")
        else:
            guardar_json(out / "poblacion_inicial.json", pob0)
            log(f"ronda {ronda}: poblacion inicial mezclada de {len(runs)} corrida(s)")
        correr(["--out", out, "--poblacion", a.poblacion, "--generaciones", a.gen_ronda,
                "--semillas-gen", a.semillas_ronda, "--semilla", 100 + ronda,
                "--poblacion-inicial", out / "poblacion_inicial.json"] + comunes + extra)
        if (out / "mejor.json").exists():
            runs.append(out)
    if not runs:
        log("ninguna corrida produjo un record; no hay nada que evaluar")
        return
    log(f"fin de la evolucion: {len(runs)} corrida(s); empieza la fase final")

    # Candidatos: record y mejor de la ultima generacion de cada corrida.
    cand, vistos = {}, set()
    for run in runs:
        rec, gen, orden = leer(run)
        for nombre, g in ((f"{run.name}:record g{rec['gen']}", rec["genoma"]),
                          (f"{run.name}:ultima g{gen}", orden[0])):
            if clave(g) not in vistos:
                vistos.add(clave(g))
                cand[nombre] = reparar(g)
    val2 = list(range(2032, 2032 + a.semillas_val2))
    tope = int(round(10.0 * DAYS_PER_YEAR))
    final = base / "final"
    final.mkdir(parents=True, exist_ok=True)
    log(f"validacion ampliada: {len(cand)} candidatos x {len(val2)} semillas "
        f"({val2[0]}-{val2[-1]})")
    with Pool(a.procesos, initializer=trabajo.iniciar,
              initargs=("combined_scarcity", "hard", 10.0)) as pool:
        dias = pool.map(trabajo.episodio,
                        [("ga", g, s) for g in cand.values() for s in val2], chunksize=1)
        n = len(val2)
        por = {k: dias[i * n:(i + 1) * n] for i, k in enumerate(cand)}
        res = {k: summarize(v, tope) for k, v in por.items()}
        print(format_table([{"name": k, "summary": res[k]} for k in cand], tope), flush=True)
        elegido = max(cand, key=lambda k: (res[k]["capped"], res[k]["median"], res[k]["mean"]))
        log(f"elegido en validacion ampliada: {elegido} "
            f"(escapa {res[elegido]['capped']}/{n}, mediana {res[elegido]['median']:.0f}d)")
        guardar_json(final / "seleccion.json", {"semillas": val2, "candidatos": cand,
                                                "dias": por, "resumen": res,
                                                "elegido": elegido})
        print(describir(cand[elegido]), flush=True)
        if a.sin_prueba:
            log(f"sin prueba (--sin-prueba): {final / 'seleccion.json'}")
            return

        genomas = {"AG final (val. ampliada)": cand[elegido]}
        rec_principal = json.loads((principal / "mejor.json").read_text())["genoma"]
        if clave(rec_principal) != clave(cand[elegido]):
            genomas["AG principal (record)"] = reparar(rec_principal)
        log("prueba (una sola vez)")
        out = evaluar_en_prueba(pool, genomas, tope)
        out["genomas"] = genomas
        out["elegido_en_val2"] = elegido
        guardar_json(final / "resultado.json", out)
    log(f"listo: {final / 'resultado.json'}")


if __name__ == "__main__":
    main()
