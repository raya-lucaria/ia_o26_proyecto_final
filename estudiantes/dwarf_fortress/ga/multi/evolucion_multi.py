"""Evolucion nocturna del agente GA multiescenario.

Entornos: los 8 escenarios del simulador x {normal, hard, brutal}, enemies=off.
(Con enemigos, un ataque mata al azar y no hay ninguna orden de defensa: no hay
nada que aprender. `easy` ya se resuelve.)

Aptitud de un individuo = promedio de los 24 entornos, todos con el mismo peso.
En cada uno se promedia, por episodio:
    0.60 si llega al horizonte + 0.15 * dias/horizonte
    + 0.15 * min(dias, 120)/120 + 0.10 * (1 - carencia)
El tercer termino distingue entre morir el dia 45 y el 55; el ultimo, entre
sobrevivir holgado y de milagro.
  - Criticos (scarce_food y combined_scarcity): 1 anio, muchas semillas; ahi las
    muertes ocurren antes del dia ~85. combined_scarcity lleva el doble.
  - labor_shortage: 3 anios; ahi las muertes son tardias.
  - Los demas: 1 anio, pocas semillas. Vigilan que no se pierda lo ganado.

Semillas: entrenamiento 0-899 (nuevas cada generacion, iguales para todos);
validacion 2100-2107 a 10 anios; seleccion final 2300-2399 (preseleccion, con la
aptitud) y 2200-2231 (a 10 anios); prueba 3000-3031 a 10 anios, una sola vez, con el simulador oficial y contra
`agente_ga.py`. Ninguna se habia usado antes, salvo las de entrenamiento.

Rondas: 1) mitad descendientes del campeon anterior y mitad aleatorios;
2) toda aleatoria, para no depender del campeon; 3 en adelante) mezcla de los
mejores de todas las rondas, sus hijos y algunos aleatorios, hasta el cierre.

Uso (desde estudiantes/dwarf_fortress/):
    python3 ga/multi/evolucion_multi.py --cierre 09:05
    python3 ga/multi/evolucion_multi.py --cierre 09:05 --reanudar   # tras un corte
"""
from __future__ import annotations

import argparse
import json
import random
import time
from multiprocessing import Pool
from pathlib import Path

import trabajo_multi as tm
from agente_ga import GENOMA as GENOMA_ACTUAL
from evolucion import guardar_json, limite_epoch
from politica_multi import (aleatorio, cruzar, desde_v1, describir, mutar, reparar)
from stats import sign_test

ESCENARIOS = ("convenient", "scarce_food", "scarce_drinks", "container_shortage",
              "labor_shortage", "dry_site", "hostile_site", "combined_scarcity")
ENTORNOS = [(e, d) for e in ESCENARIOS for d in ("normal", "hard", "brutal")]
TRAIN = range(0, 900)
VAL = list(range(2100, 2108))
PRESELECCION = range(2300, 2400)
SELECCION = list(range(2200, 2232))
PRUEBA = list(range(3000, 3032))
TOPE = 3360
PROB_CRUCE, PROB_MUT, ESCALA_MUT, TORNEO, ELITE = 0.9, 0.12, 0.15, 3, 4


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def plan(rng, criticas, semillas=TRAIN):
    """Episodios de la generacion: [(entorno, anios, semilla)]."""
    out = []
    for i, (e, _d) in enumerate(ENTORNOS):
        anios, k = ((1.0, 2 * criticas) if e == "combined_scarcity" else
                    (1.0, criticas) if e == "scarce_food" else
                    (3.0, 4) if e == "labor_shortage" else (1.0, 2))
        out += [(i, anios, s) for s in rng.sample(semillas, k)]
    return out


def puntos(dias, carencia, anios):
    h = round(anios * tm.DAYS_PER_YEAR)
    return (0.60 * (dias >= h) + 0.15 * dias / h + 0.15 * min(dias, 120) / 120
            + 0.10 * (1 - min(1.0, carencia / 15.0)))


def aptitudes(pool, pob, episodios):
    tareas = [(g,) + ENTORNOS[i] + (a, s) for g in pob for i, a, s in episodios]
    res = pool.map(tm.rapido, tareas, chunksize=8)
    n, apt = len(episodios), []
    for k in range(len(pob)):
        por = [[] for _ in ENTORNOS]
        for (i, a, _s), (dias, car) in zip(episodios, res[k * n:(k + 1) * n]):
            por[i].append(puntos(dias, car, a))
        apt.append(sum(sum(p) / len(p) for p in por) / len(ENTORNOS))
    return apt


def a_diez_anios(pool, genomas, semillas, funcion=tm.rapido):
    """-> por genoma: lista por entorno con los dias de cada semilla."""
    tareas = [(g, e, d, 10.0, s) for g in genomas for e, d in ENTORNOS for s in semillas]
    res = pool.map(funcion, tareas, chunksize=1)
    dias = [r[0] if isinstance(r, (tuple, list)) else r for r in res]
    n, m = len(semillas), len(ENTORNOS)
    return [[dias[(k * m + i) * n:(k * m + i + 1) * n] for i in range(m)]
            for k in range(len(genomas))]


def resumen(por_entorno):
    """(fraccion que escapa, dias medios): mismo peso a cada entorno."""
    todos = [x for p in por_entorno for x in p]
    return [sum(x >= TOPE for x in todos) / len(todos), sum(todos) / len(todos)]


def criar(pob, apt, rng):
    def torneo():
        return pob[max(rng.sample(range(len(pob)), TORNEO), key=apt.__getitem__)]
    orden = sorted(range(len(pob)), key=lambda i: -apt[i])
    nueva = [dict(pob[i]) for i in orden[:ELITE]]
    while len(nueva) < len(pob):
        p1, p2 = torneo(), torneo()
        hijo = cruzar(p1, p2, rng) if rng.random() < PROB_CRUCE else dict(p1)
        nueva.append(mutar(hijo, rng, PROB_MUT, ESCALA_MUT))
    return nueva


def unicos(genomas):
    vistos, out = set(), []
    for g in genomas:
        k = tuple(sorted(g.items()))
        if k not in vistos:
            vistos.add(k)
            out.append(g)
    return out


def poblacion_inicial(ronda, archivo, n, rng):
    v1 = desde_v1(GENOMA_ACTUAL)
    if ronda == 1:
        pob = [v1] + [mutar(v1, rng, 0.35, 0.25) for _ in range(n // 2 - 1)]
    elif ronda == 2:
        pob = []
    else:
        elite = unicos([g for r in reversed(archivo) for g in r["records"][-3:][::-1]]
                       )[:n // 4]
        elite = unicos(elite + [g for r in reversed(archivo) for g in r["finales"][:6]]
                       )[:n // 2]
        pob = list(elite)
        while len(pob) < n - n // 8:
            p1, p2 = rng.sample(elite, 2)
            pob.append(mutar(cruzar(p1, p2, rng), rng, 0.25, 0.2))
    return pob + [aleatorio(rng) for _ in range(n - len(pob))]


def tabla(nombres, porc, semillas):
    filas = [f"{'entorno':28s}" + "".join(f"{n:>22s}" for n in nombres)]
    for i, (e, d) in enumerate(ENTORNOS):
        fila = f"{e + '/' + d:28s}"
        for p in porc:
            x = p[i]
            fila += f"{sum(v >= TOPE for v in x):9d}/{len(semillas)} {sum(x) / len(x):7.0f}d"
        filas.append(fila)
    tot = f"{'TOTAL':28s}"
    for p in porc:
        f, m = resumen(p)
        n = len(ENTORNOS) * len(semillas)
        tot += f"{round(f * n):9d}/{n} {m:7.0f}d"
    return "\n".join(filas + [tot])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default=str(tm.AQUI.parent / "runs" / "multi"))
    p.add_argument("--cierre", default="09:05", help="fin de la evolucion (HH:MM o epoch)")
    p.add_argument("--poblacion", type=int, default=64)
    p.add_argument("--gens", type=int, default=30, help="generaciones por ronda")
    p.add_argument("--criticas", type=int, default=8,
                   help="semillas por entorno de scarce_food (combined_scarcity: el doble)")
    p.add_argument("--cada", type=int, default=6, help="validar cada tantas generaciones")
    p.add_argument("--procesos", type=int, default=7)
    p.add_argument("--semilla", type=int, default=2026)
    p.add_argument("--max-rondas", type=int, default=10**6)
    p.add_argument("--reanudar", action="store_true")
    p.add_argument("--piloto", action="store_true",
                   help="solo probar la tuberia: pocas semillas y sin tocar las de prueba")
    a = p.parse_args()
    base = Path(a.base)
    base.mkdir(parents=True, exist_ok=True)
    ruta = base / "estado.json"
    if ruta.exists() and not a.reanudar:
        raise SystemExit(f"{ruta} ya existe: usa --reanudar u otra --base")
    cierre = limite_epoch(a.cierre)
    rng = random.Random(a.semilla)
    val, sel, pru = VAL, SELECCION, PRUEBA
    if a.piloto:
        val, sel, pru = [890], [891, 892], [893, 894]

    with Pool(a.procesos) as pool:
        if a.reanudar and ruta.exists():
            e = json.loads(ruta.read_text())
            s = e.pop("rng")
            rng.setstate((s[0], tuple(s[1]), s[2]))
            log(f"reanudando en ronda {e['ronda']}, generacion {e['gen']}")
        else:
            r = resumen(a_diez_anios(pool, [desde_v1(GENOMA_ACTUAL)], val)[0])
            log(f"referencia, agente actual en validacion: escapa {r[0]:.1%}, media {r[1]:.0f}d")
            e = {"ronda": 1, "gen": 0, "pob": poblacion_inicial(1, [], a.poblacion, rng),
                 "archivo": [], "records": [], "mejor_val": None, "actual_val": r,
                 "historia": []}

        def guardar():
            guardar_json(ruta, {**e, "rng": list(rng.getstate())})

        dur = 0.0
        while e["ronda"] <= a.max_rondas and time.time() + 1.3 * dur < cierre:
            t0 = time.time()
            e["gen"] += 1
            crit = a.criticas if e["ronda"] <= 2 else int(a.criticas * 1.75)
            apt = aptitudes(pool, e["pob"], plan(rng, crit))
            orden = sorted(range(len(apt)), key=lambda i: -apt[i])
            msg = (f"ronda {e['ronda']} gen {e['gen']:3d}  apt mejor {apt[orden[0]]:.4f} "
                   f"media {sum(apt) / len(apt):.4f}")
            fin_ronda = e["gen"] >= a.gens
            if e["gen"] % a.cada == 0 or fin_ronda:
                top = unicos([e["pob"][i] for i in orden[:6]])[:2]
                rs = [resumen(x) for x in a_diez_anios(pool, top, val)]
                k = max(range(len(top)), key=lambda i: rs[i])
                msg += f"  VAL 10a: escapa {rs[k][0]:.1%} media {rs[k][1]:.0f}d"
                if e["mejor_val"] is None or rs[k] > e["mejor_val"]:
                    e["mejor_val"] = rs[k]
                    e["records"].append(top[k])
                    guardar_json(base / "mejor.json", {"val": rs[k], "genoma": top[k],
                                                       "ronda": e["ronda"], "gen": e["gen"]})
                    msg += "  *** RECORD de la ronda"
            e["historia"].append([e["ronda"], e["gen"], apt[orden[0]], sum(apt) / len(apt)])
            finales = [e["pob"][i] for i in orden]
            if fin_ronda:
                e["archivo"].append({"ronda": e["ronda"], "records": e["records"],
                                     "val": e["mejor_val"], "finales": finales[:8]})
                e.update(ronda=e["ronda"] + 1, gen=0, records=[], mejor_val=None)
                e["pob"] = poblacion_inicial(e["ronda"], e["archivo"], a.poblacion, rng)
            else:
                e["pob"] = criar(e["pob"], apt, rng)
            e["ultimos"] = finales[:8]
            guardar()
            dur = time.time() - t0
            log(msg + f"  ({dur:.0f}s)")

        # Seleccion: los records y finalistas de cada ronda, en semillas nuevas.
        # Primero todos con la aptitud y muchas semillas; luego los mejores 4 a
        # 10 anios en los 24 entornos.
        rondas = e["archivo"] + ([{"records": e["records"], "finales": e["ultimos"]}]
                                 if e["gen"] else [])
        cand = unicos([g for r in rondas for g in r["records"][-3:] + r["finales"][:2]])
        log(f"seleccion: {len(cand)} candidatos, semillas nuevas")
        r1 = aptitudes(pool, cand, plan(random.Random(1), 8 if a.piloto else 50,
                                        range(850, 900) if a.piloto else PRESELECCION))
        cand = [cand[i] for i in sorted(range(len(cand)), key=r1.__getitem__,
                                        reverse=True)[:4]]
        dias = a_diez_anios(pool, cand, sel)
        r2 = [resumen(x) for x in dias]
        k = max(range(len(cand)), key=lambda i: r2[i])
        for i, r in enumerate(r2):
            log(f"  candidato {i}: escapa {r[0]:.2%} media {r[1]:.0f}d"
                + ("  <- elegido" if i == k else ""))
        ganador = reparar(cand[k])
        guardar_json(base / "seleccion.json", {"semillas": sel, "candidatos": cand,
                                               "resumen": r2, "dias": dias, "elegido": k,
                                               "genoma": ganador})
        print(describir(ganador), flush=True)

        log("PRUEBA: semillas nuevas, simulador oficial, 10 anios, nuevo contra actual")
        nuevo, actual = a_diez_anios(pool, [ganador, "actual"], pru, tm.oficial)
        print(tabla(["nuevo", "agente_ga actual"], [nuevo, actual], pru), flush=True)
        pl = [[x for q in z for x in q] for z in (nuevo, actual)]
        sd = sign_test(*pl)
        se = sign_test(*[[x >= TOPE for x in z] for z in pl])
        print(f"pareado por semilla: dias gana {sd['wins']} pierde {sd['losses']} "
              f"p={sd['p']:.2g} | escapes gana {se['wins']} pierde {se['losses']} "
              f"p={se['p']:.2g}", flush=True)
        guardar_json(base / "resultado.json", {
            "semillas": pru, "entornos": ENTORNOS, "genoma": ganador, "nuevo": nuevo,
            "actual": actual, "resumen": {"nuevo": resumen(nuevo), "actual": resumen(actual)},
            "dias": sd, "escapes": se})
    log(f"listo: {base / 'resultado.json'}")


if __name__ == "__main__":
    main()
