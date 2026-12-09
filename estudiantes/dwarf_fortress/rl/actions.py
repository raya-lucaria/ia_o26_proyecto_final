"""Macro-acciones: una decision discreta por paso.

El espacio literal del simulador es inviable para tabular (hasta 6 ordenes
simultaneas de 9 tipos, cada una con `quantity` 1..30). Pero `apply_action`
solo *encola* trabajos con prioridad fija por tipo, y la cola persiste hasta
`max_pending_jobs`=120; el agente no controla prioridades ni asignacion de
trabajadores. Su unico poder real es que ordenes mete y cuando, asi que una
orden por paso basta.

Cantidades calibradas a la economia medida:
  - BREW toma <=5 PLANT y rinde 25 bebidas (barril de 30), devolviendo 5 SEEDS.
    Con 7 enanos a 0.58 u/dia, una tanda cubre ~43 dias. Solo hay 1 alambique
    al inicio, asi que ordenar mucho mas no acelera nada: se encola y espera.
  - PLANT y HARVEST no son accionables (`farm_auto_plant` los encola solo).
"""
from __future__ import annotations
from typing import Dict, List, Tuple

MACRO_ACTIONS: List[Tuple[str, int]] = [
    ("WAIT", 0),
    ("BREW", 1),
    ("BREW", 2),
    ("MAKE_BARREL", 1),
    ("GATHER_FOOD", 1),
    ("GATHER_FOOD", 3),
    ("GATHER_WOOD", 2),
    ("MINE_STONE", 2),
    ("EXPAND_FARM", 1),      # el lote fino importa: ver docstring
    ("EXPAND_FARM", 4),
    ("BUILD_STILL", 1),
    ("BUILD_CARPENTER", 1),
    ("BUILD_STORAGE", 1),
]

N_ACTIONS = len(MACRO_ACTIONS)
ACTION_NAMES = [k if q <= 1 else f"{k}x{q}" for k, q in MACRO_ACTIONS]
assert len(set(MACRO_ACTIONS)) == len(MACRO_ACTIONS), "macro-acciones duplicadas"


def to_sim_action(index: int) -> Dict[str, object]:
    kind, qty = MACRO_ACTIONS[index]
    if kind == "WAIT":
        return {"type": "WAIT"}
    return {"type": kind, "quantity": qty}


def from_sim_actions(acts, rng) -> int:
    """Proyecta las ordenes de un heuristico a una sola macro-accion.

    El heuristico puede emitir hasta 6 ordenes por paso; el agente ejecuta una.
    Para cada orden se elige la macro-accion del mismo tipo con la cantidad mas
    cercana, y entre ellas una al azar. La transicion que se registra es la de
    la macro-accion *ejecutada*, asi que sigue siendo valida para Q-learning.
    """
    if not isinstance(acts, list):
        acts = [acts]
    candidates = []
    for a in acts:
        kind = str(a.get("type", "WAIT")).upper()
        qty = int(a.get("quantity", 1) or 1)
        same = [i for i, (k, q) in enumerate(MACRO_ACTIONS) if k == kind]
        if same:
            candidates.append(min(same, key=lambda i: abs(MACRO_ACTIONS[i][1] - qty)))
    non_wait = [c for c in candidates if MACRO_ACTIONS[c][0] != "WAIT"]
    pool = non_wait or candidates or [0]
    return rng.choice(pool)


# ---------------------------------------------------------------------------
# Espacios de accion
# ---------------------------------------------------------------------------
# El agente puede usar uno de dos espacios. Ambos son RL puro: la politica sale
# de una tabla Q aprendida de la recompensa, sin logica heuristica adentro.
#
#   single -- una macro-accion por paso (arriba). Barato, pero a dd=7 el mismo
#             heuristico restringido a 1 orden/paso cae de 20/32 escapes a 0/32:
#             a veces hacen falta varias ordenes a la vez.
#   burst  -- rafagas primitivas: en cada paso, si/no para cada uno de 5 tipos de
#             orden -> 2^5 = 32 acciones combinadas. El simulador acepta hasta
#             6 ordenes por paso (`max_actions_per_step`); este espacio se acerca
#             a lo nativo, no se aleja.

class SingleOrderSpace:
    name = "single"

    def __init__(self, macros: List[Tuple[str, int]]):
        self.macros = macros
        self.n = len(macros)
        self.names = [k if q <= 1 else f"{k}x{q}" for k, q in macros]

    def to_sim(self, index: int):
        kind, qty = self.macros[index]
        return {"type": "WAIT"} if kind == "WAIT" else {"type": kind, "quantity": qty}

    def from_sim(self, acts, rng) -> int:
        return from_sim_actions(acts, rng)


class BurstSpace:
    """Rafagas primitivas: un bit por tipo de orden; indice = mascara de bits.

    Los 5 tipos no son arbitrarios: `nocap_1_1` nunca construye alambiques ni
    necesita minar, asi que en la practica usa SOLO estos 5, y aun asi escapa
    16/32 a dd=7 en prueba. EXPAND_FARM va x1 porque en escasez extrema
    invertir menos gana (lote 1 -> 11/24 escapes, lote 8 -> 2/24).
    """
    name = "burst"
    SHORT = {"BREW": "brew", "MAKE_BARREL": "barril", "GATHER_WOOD": "madera",
             "GATHER_FOOD": "comida", "EXPAND_FARM": "granja"}

    def __init__(self, components: List[Tuple[str, int]]):
        self.components = components
        self.n = 2 ** len(components)
        self.names = [self._name(i) for i in range(self.n)]

    def _bits(self, index: int):
        return [(index >> b) & 1 for b in range(len(self.components))]

    def _name(self, index: int) -> str:
        parts = [self.SHORT.get(k, k) for (k, _q), on in zip(self.components, self._bits(index)) if on]
        return "+".join(parts) if parts else "WAIT"

    def to_sim(self, index: int):
        orders = [{"type": k, "quantity": q}
                  for (k, q), on in zip(self.components, self._bits(index)) if on]
        return orders if orders else {"type": "WAIT"}

    def from_sim(self, acts, rng=None) -> int:
        """Proyeccion exacta en tipo: bit encendido si el heuristico pidio ese
        tipo de orden en este paso (cantidades y tipos fuera del espacio se
        descartan)."""
        if not isinstance(acts, list):
            acts = [acts]
        kinds = {str(a.get("type", "")).upper() for a in acts}
        return sum(1 << b for b, (k, _q) in enumerate(self.components) if k in kinds)


SINGLE = SingleOrderSpace(MACRO_ACTIONS)
BURST = BurstSpace([("BREW", 1), ("MAKE_BARREL", 1), ("GATHER_WOOD", 1),
                    ("GATHER_FOOD", 1), ("EXPAND_FARM", 1)])
SPACES: Dict[str, object] = {"single": SINGLE, "burst": BURST}


def get_space(name: str = "single"):
    if name not in SPACES:
        raise ValueError(f"espacio de acciones desconocido: {name}; usa {sorted(SPACES)}")
    return SPACES[name]
