r"""Agente GA multiescenario: el ganador de la segunda evolucion (estrategia b).

Archivo autocontenido: solo biblioteca estandar. Cumple el contrato de politicas
del simulador (`reset` / `act` / `observe_transition`) y lee solo campos publicos
de la observacion. No reemplaza a `ga/agente_ga.py`, que sigue igual.

Es la politica de reglas de `ga/multi/politica_multi.py` con los 44 numeros que
encontro la evolucion (`ga/multi/evolucion_multi.py`). Decide cada 2 dias. Frente
al agente anterior agrega una fase de arranque (primeros 29 dias), un tope de
parcelas por trabajador, una reserva de comida antes de fermentar y la
ampliacion de la granja segun las semillas.

Resultado (semillas de prueba 3000-3031, 10 anios, enemies=off)
---------------------------------------------------------------
8 escenarios x {normal, hard, brutal} x 32 semillas = 768 partidas. Llegan a 10
anios con los 7 enanos: este agente 732, `agente_ga.py` 615. Pareado por semilla,
este escapa donde el anterior no en 123 partidas, y al reves en 6.
  - labor_shortage: 96/96 (antes 0/96).   - scarce_food: 96/96 (antes 75/96).
  - combined_scarcity: normal 32/32 (antes 32), hard 26/32 (antes 28), brutal
    4/32 (antes 0).
  - dry_site/brutal: 30/32 (antes 32).    - Los demas: 32/32 ambos.

Limitaciones
------------
- combined_scarcity/brutal sigue casi sin resolver, y en combined_scarcity/hard
  no mejora al anterior, que se entreno solo para ese entorno.
- Sin enemigos: los ataques matan al azar y no hay ordenes de defensa.
- Se evoluciono con decision_days=2 (`reset` avisa si se usa otro).
- `easy` no se midio. Una sola corrida nocturna, sin replicas. Las partidas que
  llegan a 10 anios estan censuradas: no sabemos cuanto habrian durado.

Uso
---
    python3 ga/agente_ga_multi.py

Sin opciones: corre los 24 entornos con las 32 semillas de prueba, a 10 anios y
con el ritmo correcto, y muestra la tabla de arriba (unos minutos, en paralelo).
Se puede llamar desde cualquier carpeta. Opcional, para ver solo una parte:
    python3 ga/agente_ga_multi.py --escenario labor_shortage --dificultad brutal
"""
from __future__ import annotations

import math
import warnings

DAYS_PER_SEASON = 84
DEMANDA = {"easy": 0.82, "normal": 1.0, "hard": 1.18, "brutal": 1.35}
BEBIDAS_POR_TANDA = 25
MAX_ORDENES = 6
MAX_CANTIDAD = 30
PRIORIDAD = ("BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM", "BUILD_STILL",
             "MINE_STONE", "GATHER_WOOD", "BUILD_CARPENTER", "BUILD_STORAGE")

# "Dias" de bebida o comida = unidades disponibles / consumo diario de la colonia.
# Los genes a_* valen hasta el dia `arranque_dias`; despues, los que no llevan a_.
GENOMA = {
    "ritmo": 2,                     # cada cuantos dias decide (decision_days)
    "arranque_dias": 29,            # hasta que dia usa los genes a_*
    "bebida_urgente": 8.415,        # con menos de X dias de bebida ignora reserva_comida
    "granja_anticipa": 0.143,       # semillas futuras que cuenta por cada planta
    "granja_inicio": 0,             # dia desde el que amplia la granja
    "granja_max": 47,               # parcelas totales maximas
    "granja_por_trab": 2.097,       # parcelas maximas por trabajador
    "alambiques_inicio": 84,        # dia desde el que construye alambiques
    "carpinterias_meta": 1,         # carpinterias totales (se empieza con 1)
    "almacen_disparo": 1.1,         # amplia el almacen si esta lleno en esta fraccion
    "brew_disparo": 33.048,         # fermenta si quedan menos de X dias de bebida
    "brew_extra": 13.198,           # ...y pide lo que falta para disparo + X dias
    "brew_max": 1,                  # tandas maximas por paso
    "brew_min_plantas": 1,          # solo fermenta si hay al menos X plantas
    "reserva_comida": 36.143,       # no fermenta si quedan menos de X dias de comida
    "barriles_meta": 0,             # barriles vacios (contando pendientes) que mantiene
    "madera_meta": 2,               # madera (contando pendientes) que mantiene
    "piedra_meta": 4,               # piedra (contando pendientes) que mantiene
    "comida_disparo": 18.37,        # recolecta si quedan menos de X dias de comida
    "comida_extra": 28.225,         # ...y pide lo que falta para disparo + X dias
    "comida_pend_max": 1,           # ...con a lo mas X recolecciones pendientes
    "granja_lote": 1,               # parcelas maximas por ampliacion
    "granja_pend_max": 2,           # amplia solo si hay menos de X parcelas en obra
    "granja_semillas": 5,           # amplia solo si hay al menos X semillas
    "granja_por_semilla": 1,        # 1: amplia solo lo que las semillas llenan
    "alambiques_meta": 1,           # alambiques totales (se empieza con 1)
    "libres_min": 0,                # invierte solo con al menos X enanos libres
    "a_brew_disparo": 71.951,       # (arranque) fermenta si quedan menos de X dias de bebida
    "a_brew_extra": 17.62,          # (arranque) ...y pide lo que falta para disparo + X dias
    "a_brew_max": 2,                # (arranque) tandas maximas por paso
    "a_brew_min_plantas": 1,        # (arranque) solo fermenta si hay al menos X plantas
    "a_reserva_comida": 36.717,     # (arranque) no fermenta si quedan menos de X dias de comida
    "a_barriles_meta": 6,           # (arranque) barriles vacios (contando pendientes) que mantiene
    "a_madera_meta": 0,             # (arranque) madera (contando pendientes) que mantiene
    "a_piedra_meta": 2,             # (arranque) piedra (contando pendientes) que mantiene
    "a_comida_disparo": 4.695,      # (arranque) recolecta si quedan menos de X dias de comida
    "a_comida_extra": 20.613,       # (arranque) ...y pide lo que falta para disparo + X dias
    "a_comida_pend_max": 5,         # (arranque) ...con a lo mas X recolecciones pendientes
    "a_granja_lote": 8,             # (arranque) parcelas maximas por ampliacion
    "a_granja_pend_max": 10,        # (arranque) amplia solo si hay menos de X parcelas en obra
    "a_granja_semillas": 2,         # (arranque) amplia solo si hay al menos X semillas
    "a_granja_por_semilla": 0,      # (arranque) 1: amplia solo lo que las semillas llenan
    "a_alambiques_meta": 1,         # (arranque) alambiques totales (se empieza con 1)
    "a_libres_min": 2,              # (arranque) invierte solo con al menos X enanos libres
}
DECISION_DAYS = GENOMA["ritmo"]


class AgenteGAMulti:
    """Determinista. Su unico estado es cuantos enanos pueden trabajar, leido de
    la primera observacion (dia 0, cuando todos estan libres)."""

    def __init__(self, genoma: dict = None):
        self.unico = dict(GENOMA if genoma is None else genoma)
        self.ritmo = self.unico["ritmo"]
        self.arranque = {n[2:]: v for n, v in self.unico.items() if n.startswith("a_")}
        self.regimen = {n: self.unico[n] for n in self.arranque}
        self.trabajadores = 7

    def reset(self, observation, config=None):
        self.trabajadores = max(1, observation["labor"]["available_workers"])
        dd = getattr(config, "decision_days", None)
        if dd is not None and dd != self.ritmo:
            warnings.warn(f"AgenteGAMulti se evoluciono con decision_days={self.ritmo} "
                          f"y se esta usando con {dd}", stacklevel=2)

    def observe_transition(self, *args, **kwargs):
        pass

    def act(self, o):
        u = self.unico
        dia = o["time"]["day"]
        g = self.arranque if dia < u["arranque_dias"] else self.regimen
        inv, st = o["inventory"], o["storage"]
        infra, prod, env = o["infrastructure"], o["production"], o["environment"]

        def disp(k):
            return inv.get(k, {}).get("available", 0)

        def pend(k):
            return prod["queued"].get(k, 0) + prod["running"].get(k, 0)

        vivos = max(1, o["population"]["alive"])
        necesidad = vivos * (7.0 / DAYS_PER_SEASON) * DEMANDA[env["difficulty"]]
        ordenes = {}

        def pedir(tipo, q):
            q = min(int(q), MAX_CANTIDAD)
            if q >= 1:
                ordenes[tipo] = q

        dias_bebida = st["drink_units_accessible"] / necesidad
        dias_comida = (disp("FOOD") + disp("PLANT")) / necesidad

        # Bebida, cuidando la reserva de comida.
        pb = pend("BREW")
        if (dias_bebida < g["brew_disparo"] and disp("PLANT") >= g["brew_min_plantas"]
                and (dias_comida >= g["reserva_comida"] or dias_bebida < u["bebida_urgente"])):
            falta = (g["brew_disparo"] + g["brew_extra"] - dias_bebida) * necesidad
            q = math.ceil(falta / BEBIDAS_POR_TANDA) - pb
            pedir("BREW", min(q, g["brew_max"], st["empty_available"] - pb))

        q = g["barriles_meta"] - st["empty_available"] - pend("MAKE_BARREL")
        pedir("MAKE_BARREL", min(q, disp("WOOD")))

        if dias_comida < g["comida_disparo"]:
            rinde = max(1.0, 2.0 * env.get("soil_factor", 1.0))
            falta = (g["comida_disparo"] + g["comida_extra"] - dias_comida) * necesidad
            q = min(math.ceil(falta / rinde), g["comida_pend_max"])
            pedir("GATHER_FOOD", q - pend("GATHER_FOOD"))

        # Inversiones: solo si sobran manos.
        if o["labor"]["available_workers"] >= g["libres_min"]:
            parcelas, obra = infra["completed"]["FARM_TILES"], infra["pending"]["FARM"]
            tope = min(u["granja_max"], int(u["granja_por_trab"] * self.trabajadores))
            if (dia >= u["granja_inicio"] and obra < g["granja_pend_max"]
                    and parcelas + obra < tope and disp("SEEDS") >= g["granja_semillas"]):
                q = min(g["granja_lote"], tope - parcelas - obra)
                if g["granja_por_semilla"]:
                    vacias = o["agriculture"]["tiles_by_stage"]["empty"]
                    sobran = disp("SEEDS") + u["granja_anticipa"] * disp("PLANT") - vacias - obra
                    q = min(q, math.ceil(sobran))
                pedir("EXPAND_FARM", q)

            if dia >= u["alambiques_inicio"]:
                q = (g["alambiques_meta"] - infra["completed"]["STILL"]
                     - infra["pending"]["STILL"])
                pedir("BUILD_STILL", min(q, disp("STONE")))

            rinde = max(1.0, 2.0 * env.get("stone_factor", 1.0))
            pedir("MINE_STONE", math.ceil(
                (g["piedra_meta"] - disp("STONE") - pend("MINE_STONE") * rinde) / rinde))
            rinde = max(1.0, 2.0 * env.get("wood_factor", 1.0))
            pedir("GATHER_WOOD", math.ceil(
                (g["madera_meta"] - disp("WOOD") - pend("GATHER_WOOD") * rinde) / rinde))

            q = (u["carpinterias_meta"] - infra["completed"]["CARPENTER"]
                 - infra["pending"]["CARPENTER"])
            pedir("BUILD_CARPENTER", min(q, disp("STONE")))

            cap = st.get("food_stockpile_capacity", 0)
            if (cap and st.get("food_units_stored", 0) >= u["almacen_disparo"] * cap
                    and pend("BUILD_STORAGE") == 0):
                pedir("BUILD_STORAGE", 1)

        rafaga = [{"type": t, "quantity": ordenes[t]} for t in PRIORIDAD if t in ordenes]
        return rafaga[:MAX_ORDENES] or {"type": "WAIT"}


ESCENARIOS = ("convenient", "scarce_food", "scarce_drinks", "container_shortage",
              "labor_shortage", "dry_site", "hostile_site", "combined_scarcity")
DIFICULTADES = ("normal", "hard", "brutal")
SEMILLAS = range(3000, 3032)
ANIOS = 10.0


def _partida(tarea):
    """(escenario, dificultad, semilla) -> dias sobrevividos."""
    import sys
    from pathlib import Path

    ruta = str(Path(__file__).resolve().parents[1] / "simulator")
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
    from dwarf_sim import SurvivalSimulator, make_config

    escenario, dificultad, semilla = tarea
    cfg = make_config(scenario=escenario, difficulty=dificultad, enemies="off",
                      years=ANIOS, decision_days=DECISION_DAYS, record_events=False,
                      record_daily=False, record_transitions=False, record_actions=False)
    sim, agente = SurvivalSimulator(cfg), AgenteGAMulti()
    obs, _ = sim.reset(seed=semilla)
    agente.reset(obs, cfg)
    while not (sim.terminated or sim.truncated):
        obs, *_ = sim.step(agente.act(obs))
    return sim.day


def main():
    import argparse
    import os
    from multiprocessing import Pool

    p = argparse.ArgumentParser(
        description="Corre al agente GA multiescenario. Sin opciones: todos los entornos.")
    p.add_argument("--escenario", choices=ESCENARIOS, help="solo este escenario")
    p.add_argument("--dificultad", choices=("easy",) + DIFICULTADES, help="solo esta dificultad")
    p.add_argument("--semillas", type=int, nargs="+", default=list(SEMILLAS))
    a = p.parse_args()
    entornos = [(e, d) for e in ([a.escenario] if a.escenario else ESCENARIOS)
                for d in ([a.dificultad] if a.dificultad else DIFICULTADES)]
    n, tope = len(a.semillas), int(ANIOS * 336)
    print(f"Agente GA multiescenario: {len(entornos)} entornos x {n} semillas, "
          f"{ANIOS:.0f} anios, decide cada {DECISION_DAYS} dias, sin enemigos\n")
    print(f"{'entorno':28s}{'sobreviven':>12s}{'dias (media)':>14s}", flush=True)
    total = 0
    with Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        res = pool.imap(_partida, [(e, d, s) for e, d in entornos for s in a.semillas])
        for e, d in entornos:
            dias = [next(res) for _ in range(n)]
            vivos = sum(x >= tope for x in dias)
            total += vivos
            print(f"{e + '/' + d:28s}{f'{vivos}/{n}':>12s}{sum(dias) / n:14.0f}", flush=True)
    print(f"{'TOTAL':28s}{f'{total}/{n * len(entornos)}':>12s}")


if __name__ == "__main__":
    main()
