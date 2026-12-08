"""Un episodio por tarea, para los procesos del Pool.

Va en un modulo aparte para que los procesos hijos (macOS arranca con `spawn`)
lo importen sin ejecutar el bucle evolutivo. Reusa `rl/runner.py`: el mismo
codigo de episodio con que se midieron los heuristicos y el agente C, para que
la comparacion sea justa.
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for _p in (str(AQUI.parent / "rl"), str(AQUI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from politica import PoliticaGenetica  # noqa: E402
from runner import run_policy_episode, sim_config  # noqa: E402

_ENTORNO = {"escenario": "combined_scarcity", "dificultad": "hard", "anios": 10.0}
_CFGS: dict = {}


def iniciar(escenario: str, dificultad: str, anios: float) -> None:
    """Inicializador de cada proceso del Pool."""
    _ENTORNO.update(escenario=escenario, dificultad=dificultad, anios=anios)
    _CFGS.clear()


def config(decision_days: int):
    if decision_days not in _CFGS:
        _CFGS[decision_days] = sim_config(
            scenario=_ENTORNO["escenario"], difficulty=_ENTORNO["dificultad"],
            years=_ENTORNO["anios"], decision_days=decision_days)
    return _CFGS[decision_days]


def episodio(tarea) -> int:
    """tarea = (tipo, carga, semilla) -> dias sobrevividos (topados al horizonte).

    'ga'   carga = genoma; decide cada genoma['ritmo'] dias.
    'heur' carga = (nombre en rl/baselines.BASELINES, decision_days).
    'c'    el agente C de rl/agente_c.py; decide cada 2 dias.
    """
    tipo, carga, semilla = tarea
    if tipo == "ga":
        politica, dd = PoliticaGenetica(carga), carga["ritmo"]
    elif tipo == "heur":
        from baselines import BASELINES
        nombre, dd = carga
        politica = BASELINES[nombre]()
    elif tipo == "c":
        from agente_c import DECISION_DAYS, AgenteC
        politica, dd = AgenteC(), DECISION_DAYS
    else:
        raise ValueError(f"tipo de tarea desconocido: {tipo}")
    return run_policy_episode(config(dd), semilla, politica).days
