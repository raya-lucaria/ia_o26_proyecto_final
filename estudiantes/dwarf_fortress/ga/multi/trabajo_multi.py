"""Episodios para los procesos del Pool, en varios escenarios.

`rapido` simula con el mismo motor, pero arma solo la parte de la observacion
que usa la politica (armar la completa dos veces por paso es la mitad del
tiempo). `oficial` usa `rl/runner.py`, el codigo con que se midio todo lo
anterior. `prueba_multi.py` comprueba que los dos dan los mismos dias; la
prueba final usa siempre el oficial.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for _p in (str(AQUI.parents[1] / "rl"), str(AQUI.parent), str(AQUI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from politica_multi import PoliticaMulti  # noqa: E402
from runner import run_policy_episode, sim_config  # noqa: E402
from simlink import SurvivalSimulator  # noqa: E402

DAYS_PER_YEAR = 336
_CFGS: dict = {}


def config(escenario, dificultad, anios, dd):
    k = (escenario, dificultad, anios, dd)
    if k not in _CFGS:
        _CFGS[k] = sim_config(scenario=escenario, difficulty=dificultad,
                              years=anios, decision_days=dd, enemies="off")
    return _CFGS[k]


def observacion_minima(s):
    cola, curso, obra = Counter(), Counter(), Counter()
    for j in s.jobs:
        if j.status == "queued":
            cola[j.kind] += 1
        elif j.status == "running":
            curso[j.kind] += 1
        if j.status in ("queued", "running", "waiting_worker"):
            obra[j.kind] += 1
    c = s.config
    return {
        "time": {"day": s.day},
        "population": {"alive": sum(d.alive for d in s.dwarves)},
        "inventory": {k: {"available": s.stock(k)}
                      for k in ("FOOD", "PLANT", "SEEDS", "WOOD", "STONE")},
        "storage": {"drink_units_accessible": s.drinks(),
                    "empty_available": s.empty_barrels(),
                    "food_stockpile_capacity": s.infrastructure["FOOD_STORAGE"],
                    "food_units_stored": s.stock("FOOD", usable=False)
                    + s.stock("PLANT", usable=False)},
        "infrastructure": {
            "completed": {"STILL": s.infrastructure["STILL"],
                          "CARPENTER": s.infrastructure["CARPENTER"],
                          "FARM_TILES": len(s.farm)},
            "pending": {"STILL": obra["BUILD_STILL"], "CARPENTER": obra["BUILD_CARPENTER"],
                        "FARM": obra["EXPAND_FARM"]}},
        "production": {"queued": cola, "running": curso},
        "labor": {"available_workers": len(s._available_dwarves())},
        "agriculture": {"tiles_by_stage": {"empty": sum(t.stage == "empty" for t in s.farm)}},
        "environment": {"difficulty": c.difficulty, "soil_factor": s.land["soil"],
                        "stone_factor": s.land["stone"], "wood_factor": s.land["wood"]},
    }


def rapido(tarea):
    """tarea = (genoma, escenario, dificultad, anios, semilla) -> (dias, carencia).

    carencia: dias-enano con hambre o sed sin cubrir, por enano.
    """
    genoma, esc, dif, anios, semilla = tarea
    politica = PoliticaMulti(genoma)
    cfg = config(esc, dif, anios, politica.ritmo)
    s = SurvivalSimulator(cfg)
    s.reset(seed=semilla)
    o = observacion_minima(s)
    politica.reset(o, cfg)
    while not (s.terminated or s.truncated):
        accion = politica.act(o)
        for x in (accion if isinstance(accion, list) else [accion]):
            s.apply_action(x)
        for _ in range(cfg.decision_days):
            if s.terminated or s.truncated:
                break
            s._day()
        o = observacion_minima(s)
    m = s.metrics
    return s.day, (m["food_unmet_dwarf_days"] + m["hydration_unmet_dwarf_days"]) / 7.0


def oficial(tarea):
    """tarea = (genoma o 'actual', escenario, dificultad, anios, semilla) -> dias.

    'actual' es el agente que ya teniamos, `ga/agente_ga.py`, sin cambios.
    """
    genoma, esc, dif, anios, semilla = tarea
    if genoma == "actual":
        from agente_ga import DECISION_DAYS, AgenteGA
        politica, dd = AgenteGA(), DECISION_DAYS
    else:
        politica = PoliticaMulti(genoma)
        dd = politica.ritmo
    return run_policy_episode(config(esc, dif, anios, dd), semilla, politica).days
