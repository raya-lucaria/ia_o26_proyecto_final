r"""Agente C: el mejor agente de aprendizaje por refuerzo del proyecto.

Archivo autocontenido: solo biblioteca estandar. No importa nada del simulador
ni del resto de `rl/` para actuar. Cumple el contrato de politicas del
simulador (POLICY_CONTRACT v0.2: `reset` / `act` / `observe_transition`) y lee
solo campos publicos de la observacion.

Que contiene
------------
La politica greedy de la tabla Q de la corrida C
(`rl/runs/C_dd2_potential/qlearning_q.pkl`, sha256 f68a74606bc55484...).
Para actuar no hacen falta los valores Q, solo la accion de mayor valor en cada
estado: aqui van los 2000 estados con su accion (empates -> menor indice, igual
que en la evaluacion). `rl/runs/` esta en .gitignore, asi que este archivo es
la copia del agente que vive en el repositorio.

Como se entreno
---------------
- combined_scarcity / hard / enemies=off, horizonte de 10 anios (3360 dias).
- Decide cada 2 dias (decision_days=2), una macro-accion por paso (13 acciones).
- Q-learning tabular, gamma=1, alpha=1/n(s,a), Q inicial optimista = 1680.
- epsilon de 1.0 a 0.05 durante el 60% de 15000 episodios; semillas de
  entrenamiento 0-899, semilla del agente 0.
- Recompensa del simulador (+1 por dia con todos los enanos originales vivos)
  mas un bono anual de 200 basado en potencial (Ng, Harada y Russell,
  1999), que no cambia la politica optima. El bono vive solo en el
  entrenamiento; la evaluacion usa la recompensa original.
- Tabla elegida: la final (episodio 15000), que fue tambien la mejor en las
  semillas de validacion 2000-2031.

Resultado en las semillas de prueba 1000-1031 (usadas una sola vez)
--------------------------------------------------------------------
Escapan (llegan a 10 anios) 16/32; mediana 2160 dias; IQR 53-3360.
  - Mejor heuristico decidiendo cada 2 dias (nocap_1_3): 1/32, mediana 49 dias.
    Prueba de signos pareada: C gana 29, pierde 2, empata 1 (p < 0.0001).
  - Mejor heuristico conocido (nocap_1_3 decidiendo cada 7 dias): 20/32, 3360 dias.

Limitaciones
------------
- Solo se entreno con decision_days=2; con otro ritmo la politica pierde el
  sentido (`reset` avisa). En otros escenarios o dificultades corre, pero no
  esta probado.
- 902 de los 2000 estados nunca se visitaron al entrenar; ahi la accion es
  WAIT (todos sus Q se quedaron en el valor inicial y gana el menor indice).
- Es una sola corrida de entrenamiento, sin replicas.

Uso (desde estudiantes/dwarf_fortress/)
---------------------------------------
    # Reproducir el resultado en las semillas de prueba (~4 min)
    python3 rl/agente_c.py

    # Con el CLI del simulador
    PYTHONPATH=simulator:rl python3 -m dwarf_sim run --policy agente_c:AgenteC \
        --scenario combined_scarcity --difficulty hard --years 10 \
        --decision-days 2 --seed 1000 --out <carpeta>
"""
from __future__ import annotations

import warnings

DECISION_DAYS = 2

# Copiados de simulator/dwarf_sim (constants.py y config.py): la demanda es
# 7/84 * multiplicador unidades por enano y dia.
DAYS_PER_SEASON = 84
DEMANDA = {"easy": 0.82, "normal": 1.0, "hard": 1.18, "brutal": 1.35}

# Rasgos del estado y sus cortes (bucket i <=> valor < corte[i]).
CORTES = (
    ("dias_bebida", (4, 8, 15, 30)),     # bebida accesible / (vivos * demanda)
    ("dias_comida", (4, 8, 15, 30)),     # FOOD + PLANT disponibles, igual
    ("barriles_vacios", (1, 2, 4)),
    ("parcelas", (4, 8, 16)),            # FARM_TILES construidas
    ("semillas", (1, 3, 6, 12)),         # SEEDS disponibles
)

# Macro-acciones: una orden por paso.
ACCIONES = (
    ("WAIT", 0), ("BREW", 1), ("BREW", 2), ("MAKE_BARREL", 1),
    ("GATHER_FOOD", 1), ("GATHER_FOOD", 3), ("GATHER_WOOD", 2),
    ("MINE_STONE", 2), ("EXPAND_FARM", 1), ("EXPAND_FARM", 4),
    ("BUILD_STILL", 1), ("BUILD_CARPENTER", 1), ("BUILD_STORAGE", 1),
)

# Politica: un caracter por estado, indice de ACCIONES en base 13 (0-9, a-c).
# Cada renglon es una combinacion (bebida, comida) con 80 estados; dentro del
# renglon, posicion = barriles*20 + parcelas*5 + semillas (indices de bucket).
POLITICA = "".join((
    "00000470010aa6024680000001241a424ab456cc00000298952805613061000007b66662a50231c3"  # bebida <4 d, comida <4 d
    "0000082000000a021360000001a0907985011c4200000158401741622cbc000005b0c60120c28577"  # bebida <4 d, comida 4-8 d
    "0000000000804406816000000270005ac009c1600000021450298b92573400000207003601823501"  # bebida <4 d, comida 8-15 d
    "00000000000000032a000000020000180009a1ba000002500017b00423b200000c00000017311714"  # bebida <4 d, comida 15-30 d
    "000000000000000300050000000000000006b42400000000000000010696000000000000000926cc"  # bebida <4 d, comida >=30 d
    "00000aa500005885803100000029bbc916b0569400000452ac124bc67b9c000000835272045c9865"  # bebida 4-8 d, comida <4 d
    "00000a30006b9009a170000008698052106229660000055a087c4a331c0400000b8c2017c6b00222"  # bebida 4-8 d, comida 4-8 d
    "00000cb000801803770000000b40005513027b8800000576004568622c220000085700c59b12a34a"  # bebida 4-8 d, comida 8-15 d
    "0000000000c0000a3a00000002000022200211a6000005700010003b73c9000000b0000b0001440c"  # bebida 4-8 d, comida 15-30 d
    "00000000000000044400000000000000000b4b8500000000000000014796000000000000000b84cb"  # bebida 4-8 d, comida >=30 d
    "00000a9690090bb661240000054a671a198b0577000002bb6251952754c800000644ab13922491ba"  # bebida 8-15 d, comida <4 d
    "00000700a029b13056c40000017b505a099558a900000a68009985c8a002000003a7508685717b6b"  # bebida 8-15 d, comida 4-8 d
    "000004500082453c77a0000005850059951753c50000054b00c45254c49c00000b5600a60297b721"  # bebida 8-15 d, comida 8-15 d
    "000000000000068a2190000001c0007c462caa850000051500a1106acc9400000740000305885a12"  # bebida 8-15 d, comida 15-30 d
    "0000000000000008190000000000000000075ac400000200000000095b3100000000000001016061"  # bebida 8-15 d, comida >=30 d
    "00000159c82b855ac22300000756a443b402126b000002559358685655110000009a378534c88cb6"  # bebida 15-30 d, comida <4 d
    "0000075a9b27baa240a800000845a94407cb2b3500000a353b554c3478c3000003140b83bcc2b534"  # bebida 15-30 d, comida 4-8 d
    "0000010c3048c155b6a50000009b0098b916979c00000931b03384c7cb67000007a400b37bb0396a"  # bebida 15-30 d, comida 8-15 d
    "0000086b004a16bc75040000000000a3140b4cb50000098000a3b9244748000009000000cc11aac5"  # bebida 15-30 d, comida 15-30 d
    "000000000000000a0ac1000000000000000a83430000000000000004c397000000000000000b7bcc"  # bebida 15-30 d, comida >=30 d
    "00000b501899b891618400000555608c9953b461000000310946033c1ab9000000c1802c85b97566"  # bebida >=30 d, comida <4 d
    "0000065919578484a1130000005522415217b7400000000850c52b544ab60000000800a07c7bc83c"  # bebida >=30 d, comida 4-8 d
    "0000089b4a1b015205810000024c7013a7773ba700000bb6a0cc639b57630000000a008c2c47a898"  # bebida >=30 d, comida 8-15 d
    "000000240004458227390000009a00aab02703c6000000000000097a6c4a00000000000001736cb0"  # bebida >=30 d, comida 15-30 d
    "0000000000000003383800000000000000033458000000000000000a0457000000000000009221ca"  # bebida >=30 d, comida >=30 d
))


def _bucket(valor: float, cortes) -> int:
    for i, corte in enumerate(cortes):
        if valor < corte:
            return i
    return len(cortes)


def _dias(obs: dict, unidades: float) -> float:
    vivos = max(1, obs["population"]["alive"])
    demanda = (7.0 / DAYS_PER_SEASON) * DEMANDA[obs["environment"]["difficulty"]]
    return unidades / (vivos * demanda)


def rasgos(obs: dict) -> tuple:
    """Los cinco valores continuos que ve el agente."""
    inv = obs["inventory"]
    return (
        _dias(obs, obs["storage"]["drink_units_accessible"]),
        _dias(obs, inv["FOOD"]["available"] + inv["PLANT"]["available"]),
        obs["storage"]["empty_available"],
        obs["infrastructure"]["completed"]["FARM_TILES"],
        inv["SEEDS"]["available"],
    )


def estado(obs: dict) -> int:
    """Indice 0-1999 del estado discreto (radix mixto 5x5x4x4x5)."""
    idx = 0
    for valor, (_nombre, cortes) in zip(rasgos(obs), CORTES):
        idx = idx * (len(cortes) + 1) + _bucket(valor, cortes)
    return idx


class AgenteC:
    """Politica del agente C. Determinista y sin estado interno."""

    def __init__(self):
        if len(POLITICA) != 2000:
            raise RuntimeError("POLITICA corrupta: se esperaban 2000 estados")

    def reset(self, observation, config):
        dd = getattr(config, "decision_days", None)
        if dd is not None and dd != DECISION_DAYS:
            warnings.warn(f"AgenteC se entreno con decision_days={DECISION_DAYS} "
                          f"y se esta usando con {dd}", stacklevel=2)

    def act(self, observation):
        tipo, cantidad = ACCIONES[int(POLITICA[estado(observation)], 13)]
        if tipo == "WAIT":
            return {"type": "WAIT"}
        return {"type": tipo, "quantity": cantidad}

    def observe_transition(self, observation, action, reward, next_observation,
                           terminated, truncated, info):
        pass


def _evaluar(semillas, escenario, dificultad, anios):
    import os
    import statistics
    import sys

    aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(aqui, os.pardir, "simulator"))
    from dwarf_sim import SurvivalSimulator, make_config

    cfg = make_config(scenario=escenario, difficulty=dificultad, enemies="off",
                      years=anios, decision_days=DECISION_DAYS,
                      record_events=False, record_daily=False,
                      record_transitions=False, record_actions=False)
    tope = cfg.horizon_days
    agente = AgenteC()
    dias = []
    print(f"{escenario}/{dificultad} enemies=off horizonte={tope}d "
          f"decision={DECISION_DAYS}d semillas={len(semillas)}")
    for s in semillas:
        sim = SurvivalSimulator(cfg)
        obs, _ = sim.reset(seed=s)
        agente.reset(obs, cfg)
        while not (sim.terminated or sim.truncated):
            obs, _r, _t, _tr, _i = sim.step(agente.act(obs))
        dias.append(sim.day)
        causa = sim.report()["outcome"]["first_death_cause"]
        print(f"  semilla {s}: {sim.day:5d} dias  "
              f"{'llego al tope' if sim.day >= tope else causa}")
    escapan = sum(d >= tope for d in dias)
    q = statistics.quantiles(dias, n=4, method="inclusive")
    print(f"escapan {escapan}/{len(dias)}  mediana {statistics.median(dias):.0f}d  "
          f"IQR {q[0]:.0f}-{q[2]:.0f}")
    if escapan:
        print("aviso: los episodios en el tope estan censurados por la derecha")
    return dias


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Evalua al agente C")
    p.add_argument("--semillas", type=int, nargs="+", default=list(range(1000, 1032)))
    p.add_argument("--escenario", default="combined_scarcity")
    p.add_argument("--dificultad", default="hard")
    p.add_argument("--anios", type=float, default=10.0)
    a = p.parse_args()
    _evaluar(a.semillas, a.escenario, a.dificultad, a.anios)
