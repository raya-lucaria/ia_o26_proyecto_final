"""Invariantes de la estrategia (b). Correr antes de cualquier experimento:

    python3 ga/prueba.py        (~1-2 min)
"""
from __future__ import annotations

import math
import random
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for _p in (str(AQUI.parent / "rl"), str(AQUI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import trabajo  # noqa: E402
from politica import (GENES, MAX_CANTIDAD, MAX_ORDENES, PRIORIDAD,  # noqa: E402
                      PoliticaGenetica, aleatorio, cruzar, mutar, reparar)
from simlink import SurvivalSimulator  # noqa: E402

# nocap_1_3 escrito en esta familia (7 enanos, dificultad hard: 0.688 u/dia).
# No es identico: aqui los alambiques se piden juntos y los barriles cuentan
# pendientes. Sirve para ver si la familia puede expresar una politica buena.
# Medido en semillas 0-15 cada 7 dias: escapa 10/16 (nocap_1_3 real: 7/16);
# con comida_pend_max 2 o 3 escapa 0/16.
REFERENCIA_NOCAP_1_3 = {
    "ritmo": 7, "brew_disparo": 45 / 0.6883, "brew_extra": 0, "brew_max": 3,
    "brew_min_plantas": 1, "barriles_meta": 2, "madera_meta": 2, "piedra_meta": 2,
    "comida_disparo": 14 / 0.6883, "comida_extra": 0, "comida_pend_max": 1,
    "granja_inicio": 0,
    "granja_lote": 1, "granja_max": 120, "granja_semillas": 0, "alambiques_meta": 3,
    "alambiques_inicio": 0, "carpinterias_meta": 1, "almacen_disparo": 1.1,
}

PROHIBIDOS = {"bad_action", "unknown_or_automatic_action", "invalid_quantity",
              "quantity_out_of_range", "too_many_actions"}
fallos = 0


def check(cond: bool, nombre: str) -> None:
    global fallos
    print(f"{'PASS' if cond else 'FAIL'}  {nombre}")
    fallos += 0 if cond else 1


def en_rango(g: dict) -> bool:
    return all(gen.bajo <= g[gen.nombre] <= gen.alto
               and isinstance(g[gen.nombre], gen.tipo) for gen in GENES)


def correr(genoma, semilla):
    """Episodio con revision de cada accion. -> (dias, pasos, problemas)."""
    cfg = trabajo.config(genoma["ritmo"])
    pol = PoliticaGenetica(genoma)
    sim = SurvivalSimulator(cfg)
    obs, _ = sim.reset(seed=semilla)
    pol.reset(obs, cfg)
    pasos, problemas = 0, []
    while not (sim.terminated or sim.truncated):
        acc = pol.act(obs)
        if isinstance(acc, dict):
            if acc != {"type": "WAIT"}:
                problemas.append(f"dict que no es WAIT: {acc}")
        else:
            if not 1 <= len(acc) <= MAX_ORDENES:
                problemas.append(f"rafaga de {len(acc)}")
            for o in acc:
                if o["type"] not in PRIORIDAD or not (
                        isinstance(o["quantity"], int) and 1 <= o["quantity"] <= MAX_CANTIDAD):
                    problemas.append(f"orden invalida: {o}")
        obs, _r, _t, _tr, info = sim.step(acc)
        for res in info["action_results"]:
            if not res.get("accepted", True) and res.get("reason") in PROHIBIDOS:
                problemas.append(f"rechazo {res.get('reason')}")
        pasos += 1
    return sim.day, pasos, problemas


def main() -> None:
    trabajo.iniciar("combined_scarcity", "hard", 10.0)
    rng = random.Random(123)

    pob = [aleatorio(rng) for _ in range(500)]
    check(all(en_rango(g) for g in pob), "aleatorio: 500 genomas en rango y con su tipo")
    check(all(reparar(g) == g for g in pob), "reparar es idempotente")
    hijos = [mutar(cruzar(rng.choice(pob), rng.choice(pob), rng), rng, 0.5, 0.3)
             for _ in range(2000)]
    check(all(en_rango(h) for h in hijos), "cruce + mutacion: 2000 hijos en rango")
    check(all(mutar(g, rng, 0.0, 0.3) == g for g in pob[:50]), "mutar con prob 0 no cambia")
    check(en_rango(reparar(REFERENCIA_NOCAP_1_3)), "genoma de referencia en rango")

    problemas, ritmo_ok = [], True
    for i, g in enumerate(pob[:12] + [reparar(REFERENCIA_NOCAP_1_3)]):
        dias, pasos, prob = correr(g, 1000 + i)
        problemas += prob
        dd = g["ritmo"]
        ritmo_ok &= trabajo.config(dd).decision_days == dd and (pasos - 1) * dd < dias <= pasos * dd
    check(not problemas, f"13 episodios: rafagas validas y sin rechazos de formato "
                         f"({len(problemas)} problemas{': ' + problemas[0] if problemas else ''})")
    check(ritmo_ok, "el gen ritmo es el decision_days del episodio")

    g = pob[0]
    check(trabajo.episodio(("ga", g, 5)) == trabajo.episodio(("ga", g, 5)),
          "determinismo: mismo genoma y semilla -> mismos dias")

    tareas = [("ga", pob[i], 10 + i) for i in range(4)]
    with Pool(2, initializer=trabajo.iniciar,
              initargs=("combined_scarcity", "hard", 10.0)) as pool:
        en_pool = pool.map(trabajo.episodio, tareas)
    check(en_pool == [trabajo.episodio(t) for t in tareas], "Pool da lo mismo que en proceso")
    check(trabajo.episodio(("c", None, 1031)) == 203,
          "tarea 'c' reproduce al agente C (semilla 1031 -> 203 dias)")

    sim_dir = AQUI.parent / "simulator"
    st = subprocess.run(["git", "status", "--porcelain", "--", str(sim_dir)],
                        capture_output=True, text=True, cwd=sim_dir)
    check(st.returncode == 0 and st.stdout.strip() == "", "simulator/ sin cambios en git")

    # Informativo: expresividad de la familia (semillas de entrenamiento 0-15).
    ref = [trabajo.episodio(("ga", reparar(REFERENCIA_NOCAP_1_3), s)) for s in range(16)]
    noc = [trabajo.episodio(("heur", ("nocap_1_3", 7), s)) for s in range(16)]
    print(f"\ninfo: semillas 0-15, cada 7 dias -> referencia en la familia escapa "
          f"{sum(d >= 3360 for d in ref)}/16; nocap_1_3 real escapa "
          f"{sum(d >= 3360 for d in noc)}/16")

    print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLOS'}")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
