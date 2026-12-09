"""Genoma y politica de la estrategia (b): algoritmo genetico.

El genoma son los numeros de una politica de reglas "segun lo necesario". Para
cada tipo de orden hay un nivel que la dispara y un nivel objetivo, y la
cantidad que se ordena es lo que falta para llegar al objetivo, descontando lo
que ya esta pendiente. En cada paso se emiten todas las ordenes que hagan falta
(una rafaga de 0 a 6 ordenes) o WAIT si no falta nada. El ritmo de decision
tambien es un gen: cada individuo se evalua con su propio `decision_days`.

Que pusimos nosotros y que encuentra la evolucion:
  - Nosotros: que ordenes existen, que mide cada una (dias de bebida, dias de
    comida, barriles vacios...), descontar pendientes, no pedir lo que es
    fisicamente imposible ahora (fermentar sin barril vacio, barriles sin
    madera, construir sin piedra) y el recorte a 6 ordenes por paso.
  - La evolucion: todos los numeros, desde una poblacion aleatoria.

Solo usa campos publicos de la observacion (POLICY_CONTRACT v0.2).
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, NamedTuple

# Copiados de simulator/dwarf_sim (constants.py, config.py, engine.py).
DAYS_PER_SEASON = 84
DEMANDA = {"easy": 0.82, "normal": 1.0, "hard": 1.18, "brutal": 1.35}
BEBIDAS_POR_TANDA = 25   # BREW: hasta 5 PLANT -> 25 bebidas (+5 SEEDS)
MAX_ORDENES = 6          # max_actions_per_step: con 7 se rechaza el paso entero
MAX_CANTIDAD = 30        # max_order_quantity

# Prioridad al recortar la rafaga a 6 (la bebida mata primero).
PRIORIDAD = ("BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM", "BUILD_STILL",
             "MINE_STONE", "GATHER_WOOD", "BUILD_CARPENTER", "BUILD_STORAGE")


class Gen(NamedTuple):
    nombre: str
    tipo: type      # int o float
    bajo: float
    alto: float
    doc: str


GENES: List[Gen] = [
    Gen("ritmo", int, 1, 14, "cada cuantos dias decide (decision_days)"),
    Gen("brew_disparo", float, 0, 90, "fermenta si quedan menos de X dias de bebida"),
    Gen("brew_extra", float, 0, 90, "...y pide lo que falta para disparo + X dias"),
    Gen("brew_max", int, 1, 6, "tandas maximas por paso"),
    Gen("brew_min_plantas", int, 1, 10, "solo fermenta si hay al menos X plantas"),
    Gen("barriles_meta", int, 0, 8, "barriles vacios (contando pendientes) que mantiene"),
    Gen("madera_meta", int, 0, 12, "madera (contando pendientes) que mantiene"),
    Gen("piedra_meta", int, 0, 10, "piedra (contando pendientes) que mantiene"),
    Gen("comida_disparo", float, 0, 60, "recolecta si quedan menos de X dias de comida"),
    Gen("comida_extra", float, 0, 60, "...y pide lo que falta para disparo + X dias"),
    Gen("comida_pend_max", int, 1, 8, "...pero con a lo mas X ordenes de recoleccion pendientes"),
    Gen("granja_inicio", int, 0, 120, "dia desde el que amplia la granja"),
    Gen("granja_lote", int, 1, 8, "parcelas por ampliacion (una a la vez)"),
    Gen("granja_max", int, 6, 120, "parcelas totales maximas (se empieza con 6)"),
    Gen("granja_semillas", int, 0, 10, "amplia solo si hay al menos X semillas"),
    Gen("alambiques_meta", int, 1, 4, "alambiques totales (se empieza con 1)"),
    Gen("alambiques_inicio", int, 0, 200, "dia desde el que construye alambiques"),
    Gen("carpinterias_meta", int, 1, 3, "carpinterias totales (se empieza con 1)"),
    Gen("almacen_disparo", float, 0.5, 1.1,
        "amplia el almacen de comida si esta lleno en esta fraccion (>1: nunca)"),
]
NOMBRES = [g.nombre for g in GENES]
_POR_NOMBRE = {g.nombre: g for g in GENES}


# ---------------------------------------------------------------------------
# Operadores geneticos
# ---------------------------------------------------------------------------

def reparar(genoma: Dict) -> Dict:
    """Recorta cada gen a su rango y le da su tipo. Idempotente."""
    out = {}
    for g in GENES:
        v = float(min(g.alto, max(g.bajo, float(genoma[g.nombre]))))
        out[g.nombre] = int(round(v)) if g.tipo is int else round(v, 3)
    return out


def aleatorio(rng: random.Random) -> Dict:
    """Individuo uniforme dentro de los rangos: la poblacion inicial."""
    return reparar({g.nombre: (rng.randint(int(g.bajo), int(g.alto)) if g.tipo is int
                               else rng.uniform(g.bajo, g.alto)) for g in GENES})


def cruzar(a: Dict, b: Dict, rng: random.Random) -> Dict:
    """Cruce uniforme: cada gen viene de uno de los dos padres."""
    return {n: (a[n] if rng.random() < 0.5 else b[n]) for n in NOMBRES}


def mutar(genoma: Dict, rng: random.Random, prob: float, escala: float) -> Dict:
    """Cada gen muta con probabilidad `prob`: ruido gaussiano de desviacion
    `escala` * rango. En los enteros el salto minimo es 1."""
    out = dict(genoma)
    for g in GENES:
        if rng.random() >= prob:
            continue
        delta = rng.gauss(0.0, escala * (g.alto - g.bajo))
        if g.tipo is int:
            delta = int(round(delta)) or rng.choice((-1, 1))
        out[g.nombre] = genoma[g.nombre] + delta
    return reparar(out)


def describir(genoma: Dict) -> str:
    return "\n".join(f"  {g.nombre:18s} {genoma[g.nombre]:>8}   {g.doc}" for g in GENES)


# ---------------------------------------------------------------------------
# Politica
# ---------------------------------------------------------------------------

class PoliticaGenetica:
    """Politica de reglas parametrizada por un genoma. Determinista.

    El gen `ritmo` no se usa aqui: es el `decision_days` de la configuracion
    con que se corre la politica (ver `config_para`).
    """

    def __init__(self, genoma: Dict):
        self.g = reparar(genoma)

    def reset(self, observation, config):
        pass

    def observe_transition(self, *args, **kwargs):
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
            # de mas corta esa fuente de semillas y la granja no arranca: la
            # referencia nocap_1_3 escapa 10/16 con tope 1 y 0/16 con tope 2.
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
