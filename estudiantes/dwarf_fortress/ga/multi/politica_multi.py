"""Genoma y politica del agente GA multiescenario (segunda version).

Parte de la politica de `ga/politica.py` (reglas "segun lo necesario", rafagas
de 0 a 6 ordenes, ritmo de decision como gen) y le agrega lo que le faltaba al
primer campeon para sobrevivir en otros escenarios:

  1. Fase de arranque: hasta el dia `arranque_dias` varios genes usan su version
     `a_*`. Las muertes por hambre ocurren en los primeros ~85 dias, cuando
     conviene algo distinto que en el anio 8.
  2. Mano de obra: tope de parcelas por trabajador y minimo de enanos libres
     para invertir. Sembrar y cosechar tienen prioridad sobre fermentar en el
     simulador, asi que una granja enorme con 3 trabajadores mata de sed.
  3. Comida contra bebida: no fermentar si queda poca comida, salvo que la
     bebida sea urgente.
  4. Granja segun las semillas: ampliar lo que las semillas alcanzan a llenar.

Con los valores neutros de `NEUTRO` es exactamente la politica anterior
(`desde_v1`; lo comprueba `prueba_multi.py`).

Solo biblioteca estandar y solo campos publicos de la observacion.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, NamedTuple

DAYS_PER_SEASON = 84
DEMANDA = {"easy": 0.82, "normal": 1.0, "hard": 1.18, "brutal": 1.35}
BEBIDAS_POR_TANDA = 25
MAX_ORDENES = 6
MAX_CANTIDAD = 30
PRIORIDAD = ("BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM", "BUILD_STILL",
             "MINE_STONE", "GATHER_WOOD", "BUILD_CARPENTER", "BUILD_STORAGE")


class Gen(NamedTuple):
    nombre: str
    tipo: type
    bajo: float
    alto: float
    doc: str


# Genes con dos valores: el de arranque ("a_" + nombre) y el de regimen.
_FASE = [
    Gen("brew_disparo", float, 0, 90, "fermenta si quedan menos de X dias de bebida"),
    Gen("brew_extra", float, 0, 90, "...y pide lo que falta para disparo + X dias"),
    Gen("brew_max", int, 1, 6, "tandas maximas por paso"),
    Gen("brew_min_plantas", int, 1, 10, "solo fermenta si hay al menos X plantas"),
    Gen("reserva_comida", float, 0, 40, "no fermenta si quedan menos de X dias de comida"),
    Gen("barriles_meta", int, 0, 8, "barriles vacios (contando pendientes) que mantiene"),
    Gen("madera_meta", int, 0, 12, "madera (contando pendientes) que mantiene"),
    Gen("piedra_meta", int, 0, 10, "piedra (contando pendientes) que mantiene"),
    Gen("comida_disparo", float, 0, 60, "recolecta si quedan menos de X dias de comida"),
    Gen("comida_extra", float, 0, 60, "...y pide lo que falta para disparo + X dias"),
    Gen("comida_pend_max", int, 1, 8, "...con a lo mas X recolecciones pendientes"),
    Gen("granja_lote", int, 1, 8, "parcelas maximas por ampliacion"),
    Gen("granja_pend_max", int, 1, 12, "amplia solo si hay menos de X parcelas en obra"),
    Gen("granja_semillas", int, 0, 10, "amplia solo si hay al menos X semillas"),
    Gen("granja_por_semilla", int, 0, 1, "1: amplia solo lo que las semillas llenan"),
    Gen("alambiques_meta", int, 1, 4, "alambiques totales (se empieza con 1)"),
    Gen("libres_min", int, 0, 5, "invierte solo con al menos X enanos libres"),
]
_UNICOS = [
    Gen("ritmo", int, 1, 14, "cada cuantos dias decide (decision_days)"),
    Gen("arranque_dias", int, 0, 200, "hasta que dia usa los genes a_*"),
    Gen("bebida_urgente", float, 0, 30, "con menos de X dias de bebida ignora reserva_comida"),
    Gen("granja_anticipa", float, 0, 1, "semillas futuras que cuenta por cada planta"),
    Gen("granja_inicio", int, 0, 120, "dia desde el que amplia la granja"),
    Gen("granja_max", int, 6, 120, "parcelas totales maximas"),
    Gen("granja_por_trab", float, 1, 40, "parcelas maximas por trabajador"),
    Gen("alambiques_inicio", int, 0, 200, "dia desde el que construye alambiques"),
    Gen("carpinterias_meta", int, 1, 3, "carpinterias totales (se empieza con 1)"),
    Gen("almacen_disparo", float, 0.5, 1.1, "amplia el almacen si esta lleno en esta fraccion"),
]
GENES: List[Gen] = (_UNICOS + _FASE
                    + [g._replace(nombre="a_" + g.nombre, doc="(arranque) " + g.doc)
                       for g in _FASE])
NOMBRES = [g.nombre for g in GENES]
CON_FASE = [g.nombre for g in _FASE]

# Valores de los genes nuevos que dejan la politica igual a la anterior.
NEUTRO = {"arranque_dias": 0, "bebida_urgente": 0.0, "granja_anticipa": 0.0,
          "granja_por_trab": 40.0, "reserva_comida": 0.0, "granja_pend_max": 1,
          "granja_por_semilla": 0, "libres_min": 0}


def reparar(genoma: Dict) -> Dict:
    """Recorta cada gen a su rango y le da su tipo. Idempotente."""
    out = {}
    for g in GENES:
        v = float(min(g.alto, max(g.bajo, float(genoma[g.nombre]))))
        out[g.nombre] = int(round(v)) if g.tipo is int else round(v, 3)
    return out


def desde_v1(genoma_v1: Dict) -> Dict:
    """Traduce un genoma de 19 genes a esta familia, con la misma conducta."""
    g = {**genoma_v1, **NEUTRO}
    for n in CON_FASE:
        g["a_" + n] = g[n]
    return reparar(g)


def aleatorio(rng: random.Random) -> Dict:
    return reparar({g.nombre: (rng.randint(int(g.bajo), int(g.alto)) if g.tipo is int
                               else rng.uniform(g.bajo, g.alto)) for g in GENES})


def cruzar(a: Dict, b: Dict, rng: random.Random) -> Dict:
    return {n: (a[n] if rng.random() < 0.5 else b[n]) for n in NOMBRES}


def mutar(genoma: Dict, rng: random.Random, prob: float, escala: float) -> Dict:
    """Ruido gaussiano por gen. El tamanio del salto se sortea por individuo:
    unos hijos afinan y otros exploran."""
    escala *= rng.choice((0.3, 1.0, 2.0))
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
    return "\n".join(f"  {g.nombre:22s} {genoma[g.nombre]:>8}   {g.doc}" for g in GENES)


class PoliticaMulti:
    """Determinista. Su unico estado es cuantos enanos pueden trabajar, leido
    de la primera observacion (dia 0, cuando todos estan libres)."""

    def __init__(self, genoma: Dict):
        g = reparar(genoma)
        self.ritmo = g["ritmo"]
        self.unico = {x.nombre: g[x.nombre] for x in _UNICOS}
        self.regimen = {n: g[n] for n in CON_FASE}
        self.arranque = {n: g["a_" + n] for n in CON_FASE}
        self.trabajadores = 7

    def reset(self, observation, config=None):
        self.trabajadores = max(1, observation["labor"]["available_workers"])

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
