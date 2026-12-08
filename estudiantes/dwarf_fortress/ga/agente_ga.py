r"""Agente GA: el ganador del algoritmo genetico del proyecto (estrategia b).

Archivo autocontenido: solo biblioteca estandar. No importa nada del simulador
ni del resto de `ga/` para actuar. Cumple el contrato de politicas del
simulador (POLICY_CONTRACT v0.2: `reset` / `act` / `observe_transition`) y lee
solo campos publicos de la observacion.

Que contiene
------------
Una politica de reglas "segun lo necesario" y los 19 numeros (el genoma) que
la evolucion encontro para ella. En cada paso emite todas las ordenes que hagan
falta (una rafaga de 0 a 6) o WAIT. Para cada tipo de orden hay un nivel que la
dispara y un nivel objetivo, y se ordena lo que falta para llegar al objetivo,
descontando lo que ya esta pendiente.
  - Lo que pusimos nosotros: que ordenes existen, que mide cada una (dias de
    bebida, dias de comida, barriles vacios...), descontar pendientes, no pedir
    lo fisicamente imposible (fermentar sin barril, construir sin piedra) y el
    recorte a 6 ordenes por paso.
  - Lo que encontro la evolucion, desde una poblacion aleatoria: todos los
    numeros de GENOMA, incluido el ritmo de decision (cada 1 dia).
Es la misma politica que `ga/politica.py:PoliticaGenetica` con este genoma.
`ga/runs/` esta en .gitignore, asi que este archivo es la copia del agente que
vive en el repositorio.

Como se evoluciono
------------------
- combined_scarcity / hard / enemies=off, horizonte de 10 anios (3360 dias).
- Poblacion de 40, inicial aleatoria; torneo de 3, cruce uniforme (p=0.9),
  mutacion gaussiana por gen (p=0.15), elitismo de 2.
- Aptitud: dias sobrevividos + 200 por anio completo, promedio sobre 16-24
  semillas de entrenamiento (0-899), las mismas para toda la generacion.
- Maraton nocturna (`ga/maraton.py`): corrida principal de 40 generaciones y
  dos rondas que mezclan a los mejores de las corridas anteriores.
- Seleccion: cada corrida guarda su record en validacion (2000-2031); el
  ganador se eligio entre 6 candidatos en una validacion ampliada con semillas
  nuevas (2032-2095): escapa 54/64. Es el mejor de la ultima generacion de la
  ronda 1 (`ga/runs/maraton/ronda_1`, generacion 25).

Resultado en las semillas de prueba 1000-1031
---------------------------------------------
Escapan (llegan a 10 anios con los 7 enanos originales) 28/32; mediana 3360
dias; media 2946; peor semilla 49 dias. Pruebas pareadas por semilla:
  - nocap_1_3 decidiendo cada 7 dias (mejor heuristico): 20/32.
    Dias: gana 11, pierde 2 (p=0.023). Escapes: gana 10, pierde 2 (p=0.039).
  - nocap_1_1 decidiendo cada 7 dias: 16/32.
    Dias: gana 13, pierde 2 (p=0.007). Escapes: gana 13, pierde 1 (p=0.002).
  - Agente C (RL, `rl/agente_c.py`): 16/32.
    Dias: gana 14, pierde 3 (p=0.013). Escapes: gana 14, pierde 2 (p=0.004).
La prueba se corrio dos veces (07:13 y 09:30 del 6 de diciembre de 2026) porque
la maraton siguio despues de la primera; la validacion ampliada eligio el mismo
genoma ambas veces y los numeros son identicos.

Limitaciones
------------
- Solo se evoluciono con decision_days=1; con otro ritmo los umbrales pierden
  el sentido (`reset` avisa). En otros escenarios o dificultades corre, pero no
  esta probado.
- Quedan muertes tempranas (antes del dia ~50) en 4/32 semillas de prueba y
  10/64 de la validacion ampliada; ningun genoma las evito.
- Los 6 candidatos finales quedaron entre 52 y 54 de 64: estadisticamente
  empatados. Muchos genes casi no importan (otro candidato que difiere en 14 de
  19 genes sobrevive casi igual).
- Una sola maraton, sin replicas. Los episodios en el tope estan censurados por
  la derecha: no sabemos cuanto habrian durado.

Uso (desde estudiantes/dwarf_fortress/)
---------------------------------------
    # Reproducir el resultado en las semillas de prueba (~3 min)
    python3 ga/agente_ga.py

    # Otras semillas
    python3 ga/agente_ga.py --semillas 2032 2033 2034

    # Con el CLI del simulador (ojo: --decision-days 1)
    PYTHONPATH=simulator:ga python3 -m dwarf_sim run --policy agente_ga:AgenteGA \
        --scenario combined_scarcity --difficulty hard --years 10 \
        --decision-days 1 --seed 1000 --out <carpeta>
"""
from __future__ import annotations

import math
import warnings

# Copiados de simulator/dwarf_sim (constants.py, config.py, engine.py).
DAYS_PER_SEASON = 84
DEMANDA = {"easy": 0.82, "normal": 1.0, "hard": 1.18, "brutal": 1.35}
BEBIDAS_POR_TANDA = 25   # BREW: hasta 5 PLANT -> 25 bebidas (+5 SEEDS)
MAX_ORDENES = 6          # max_actions_per_step: con 7 se rechaza el paso entero
MAX_CANTIDAD = 30        # max_order_quantity

# Orden de la rafaga cuando hay que recortar a 6: lo que mantiene vivos primero.
PRIORIDAD = ("BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM", "BUILD_STILL",
             "MINE_STONE", "GATHER_WOOD", "BUILD_CARPENTER", "BUILD_STORAGE")

# El genoma ganador (ga/runs/maraton/final/seleccion.json). "Dias" de bebida o
# comida = unidades disponibles / consumo diario de la colonia.
GENOMA = {
    "ritmo": 1,                # cada cuantos dias decide (decision_days)
    "brew_disparo": 46.193,    # fermenta si quedan menos de X dias de bebida
    "brew_extra": 47.853,      # ...y pide lo que falta para disparo + X dias
    "brew_max": 4,             # tandas maximas por paso
    "brew_min_plantas": 2,     # solo fermenta si hay al menos X plantas
    "barriles_meta": 0,        # barriles vacios (contando pendientes) que mantiene
    "madera_meta": 9,          # madera (contando pendientes) que mantiene
    "piedra_meta": 9,          # piedra (contando pendientes) que mantiene
    "comida_disparo": 30.4,    # recolecta si quedan menos de X dias de comida
    "comida_extra": 0.0,       # ...y pide lo que falta para disparo + X dias
    "comida_pend_max": 2,      # ...pero con a lo mas X ordenes de recoleccion pendientes
    "granja_inicio": 0,        # dia desde el que amplia la granja
    "granja_lote": 2,          # parcelas por ampliacion (una a la vez)
    "granja_max": 66,          # parcelas totales maximas (se empieza con 6)
    "granja_semillas": 3,      # amplia solo si hay al menos X semillas
    "alambiques_meta": 3,      # alambiques totales (se empieza con 1)
    "alambiques_inicio": 0,    # dia desde el que construye alambiques
    "carpinterias_meta": 1,    # carpinterias totales (se empieza con 1)
    "almacen_disparo": 0.667,  # amplia el almacen de comida si esta lleno en esta fraccion
}
DECISION_DAYS = GENOMA["ritmo"]


class AgenteGA:
    """Politica del agente GA. Determinista y sin estado interno."""

    def __init__(self, genoma: dict = None):
        self.g = dict(GENOMA if genoma is None else genoma)

    def reset(self, observation, config):
        dd = getattr(config, "decision_days", None)
        if dd is not None and dd != self.g["ritmo"]:
            warnings.warn(f"AgenteGA se evoluciono con decision_days={self.g['ritmo']} "
                          f"y se esta usando con {dd}", stacklevel=2)

    def observe_transition(self, observation, action, reward, next_observation,
                           terminated, truncated, info):
        pass

    def act(self, o):
        g = self.g
        inv, st = o["inventory"], o["storage"]
        infra, prod, env = o["infrastructure"], o["production"], o["environment"]

        def disp(k):
            return inv.get(k, {}).get("available", 0)

        def pend(k):
            return prod["queued"].get(k, 0) + prod["running"].get(k, 0)

        vivos = max(1, o["population"]["alive"])
        necesidad = vivos * (7.0 / DAYS_PER_SEASON) * DEMANDA[env["difficulty"]]  # u/dia
        dia = o["time"]["day"]
        ordenes = {}

        def pedir(tipo, q):
            q = min(int(q), MAX_CANTIDAD)
            if q >= 1:
                ordenes[tipo] = q

        # Bebida: fermentar lo que falte para llegar a la meta en dias.
        dias_bebida = st["drink_units_accessible"] / necesidad
        pb = pend("BREW")
        if dias_bebida < g["brew_disparo"] and disp("PLANT") >= g["brew_min_plantas"]:
            falta = (g["brew_disparo"] + g["brew_extra"] - dias_bebida) * necesidad
            q = math.ceil(falta / BEBIDAS_POR_TANDA) - pb
            pedir("BREW", min(q, g["brew_max"], st["empty_available"] - pb))

        # Barriles vacios: insumo del fermentado.
        q = g["barriles_meta"] - st["empty_available"] - pend("MAKE_BARREL")
        pedir("MAKE_BARREL", min(q, disp("WOOD")))

        # Comida silvestre: lo que falte para la meta en dias (rinde ~2*suelo).
        dias_comida = (disp("FOOD") + disp("PLANT")) / necesidad
        if dias_comida < g["comida_disparo"]:
            rinde = max(1.0, 2.0 * env.get("soil_factor", 1.0))
            falta = (g["comida_disparo"] + g["comida_extra"] - dias_comida) * necesidad
            # El tope importa mucho: los enanos comen FOOD antes que PLANT, y cada
            # PLANT comida devuelve 1 semilla (engine.py, _take_food). Recolectar
            # de mas corta esa fuente de semillas y la granja no arranca.
            q = min(math.ceil(falta / rinde), g["comida_pend_max"])
            pedir("GATHER_FOOD", q - pend("GATHER_FOOD"))

        # Granja: una ampliacion a la vez, si hay semillas para sembrarla.
        parcelas = infra["completed"]["FARM_TILES"]
        if (dia >= g["granja_inicio"] and infra["pending"]["FARM"] == 0
                and parcelas < g["granja_max"] and disp("SEEDS") >= g["granja_semillas"]):
            pedir("EXPAND_FARM", min(g["granja_lote"], g["granja_max"] - parcelas))

        # Alambiques: limitan cuantas tandas se fermentan en paralelo.
        if dia >= g["alambiques_inicio"]:
            q = g["alambiques_meta"] - infra["completed"]["STILL"] - infra["pending"]["STILL"]
            pedir("BUILD_STILL", min(q, disp("STONE")))

        # Piedra y madera: mantener un nivel (cada orden rinde ~2*factor).
        rinde = max(1.0, 2.0 * env.get("stone_factor", 1.0))
        pedir("MINE_STONE", math.ceil(
            (g["piedra_meta"] - disp("STONE") - pend("MINE_STONE") * rinde) / rinde))
        rinde = max(1.0, 2.0 * env.get("wood_factor", 1.0))
        pedir("GATHER_WOOD", math.ceil(
            (g["madera_meta"] - disp("WOOD") - pend("GATHER_WOOD") * rinde) / rinde))

        q = (g["carpinterias_meta"] - infra["completed"]["CARPENTER"]
             - infra["pending"]["CARPENTER"])
        pedir("BUILD_CARPENTER", min(q, disp("STONE")))

        cap = st.get("food_stockpile_capacity", 0)
        if (cap and st.get("food_units_stored", 0) >= g["almacen_disparo"] * cap
                and pend("BUILD_STORAGE") == 0):
            pedir("BUILD_STORAGE", 1)

        rafaga = [{"type": t, "quantity": ordenes[t]} for t in PRIORIDAD if t in ordenes]
        return rafaga[:MAX_ORDENES] or {"type": "WAIT"}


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
    agente = AgenteGA()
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
              f"{'llego al tope' if sim.day >= tope else causa}", flush=True)
    escapan = sum(d >= tope for d in dias)
    if len(dias) >= 2:
        q = statistics.quantiles(dias, n=4, method="inclusive")
        iqr = f"  IQR {q[0]:.0f}-{q[2]:.0f}"
    else:
        iqr = ""
    print(f"escapan {escapan}/{len(dias)}  mediana {statistics.median(dias):.0f}d  "
          f"media {statistics.fmean(dias):.0f}d{iqr}")
    if escapan:
        print("aviso: los episodios en el tope estan censurados por la derecha")
    return dias


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Evalua al agente GA")
    p.add_argument("--semillas", type=int, nargs="+", default=list(range(1000, 1032)))
    p.add_argument("--escenario", default="combined_scarcity")
    p.add_argument("--dificultad", default="hard")
    p.add_argument("--anios", type=float, default=10.0)
    a = p.parse_args()
    _evaluar(a.semillas, a.escenario, a.dificultad, a.anios)
