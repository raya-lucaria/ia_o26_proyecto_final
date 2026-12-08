"""Discretizacion de la observacion a un indice tabular.

Todo se mide en *dias de reserva*, no en unidades crudas, porque la demanda del
simulador es `7/84 * demand_dificultad` unidades por enano-dia (una unidad cada
~12 dias en `normal`, 8.9 en `brutal`). Normalizar por poblacion y por demanda
hace que los estados generalicen cuando cambia la dificultad o mueren enanos.

Dos cosas que hay que elegir por escenario, y que si se eligen mal dejan al
agente ciego:

* **los cortes** (`buckets`). En `combined_scarcity` se arranca con 13.1 dias de
  bebida y de comida; unos cortes que empiezan en 15 metan todo el episodio en
  un solo bucket. Usa `tight` ahi.
* **el conjunto de features** (`names`). Cada feature multiplica la tabla, asi
  que incluye solo los que atan en ese escenario. En escasez extrema `seeds`
  importa mucho mas que `season`.
"""
from __future__ import annotations
from typing import Callable, Dict, List, NamedTuple, Sequence

from simlink import DAYS_PER_SEASON, DIFFICULTIES


def demand_per_dwarf_day(difficulty: str) -> float:
    """Unidades de comida (y de bebida) que pide un enano por dia."""
    return (7.0 / DAYS_PER_SEASON) * DIFFICULTIES[difficulty]["demand"]


def _bucket(value: float, edges: Sequence[float]) -> int:
    for i, edge in enumerate(edges):
        if value < edge:
            return i
    return len(edges)


class Feature(NamedTuple):
    name: str
    extract: Callable[[dict], float]
    edges: tuple          # n buckets = len(edges) + 1
    doc: str

    @property
    def n(self) -> int:
        return len(self.edges) + 1


def _alive(obs: dict) -> int:
    return max(1, obs["population"]["alive"])


def _per_dwarf_days(obs: dict, units: float) -> float:
    return units / (_alive(obs) * demand_per_dwarf_day(obs["environment"]["difficulty"]))


def _drink_days(obs):
    return _per_dwarf_days(obs, obs["storage"]["drink_units_accessible"])


def _food_days(obs):
    inv = obs["inventory"]
    return _per_dwarf_days(obs, inv["FOOD"]["available"] + inv["PLANT"]["available"])


def _plant_days(obs):
    return _per_dwarf_days(obs, obs["inventory"]["PLANT"]["available"])


# Los cortes de reservas TIENEN que estar a la escala del escenario.
# La sed mata en `ceil(8 * survival_dificultad)` dias, asi que la resolucion
# fina va abajo: ahi esta el acantilado.
BUCKETS: Dict[str, Dict[str, tuple]] = {
    "wide":  {"drink": (15, 40, 80, 150), "food": (15, 40, 80, 150),
              "plant": (10, 30, 70), "barrels": (1, 3, 6), "farm": (4, 10, 25),
              "seeds": (1, 4, 10, 20), "wood": (1, 3, 8), "stone": (1, 4)},
    "tight": {"drink": (4, 8, 15, 30), "food": (4, 8, 15, 30),
              "plant": (3, 8, 20), "barrels": (1, 2, 4), "farm": (4, 8, 16),
              "seeds": (1, 3, 6, 12), "wood": (1, 2, 5), "stone": (1, 4)},
}


def _registry(buckets: str) -> Dict[str, Feature]:
    b = BUCKETS[buckets]
    return {
        "drink_days": Feature("drink_days", _drink_days, b["drink"],
                              "dias de bebida accesible por enano"),
        "food_days": Feature("food_days", _food_days, b["food"],
                             "dias de comida (FOOD+PLANT) por enano"),
        "plant_days": Feature("plant_days", _plant_days, b["plant"],
                              "dias de PLANT: unico insumo del fermentado"),
        "empty_barrels": Feature("empty_barrels",
                                 lambda o: o["storage"]["empty_available"], b["barrels"],
                                 "barriles vacios; BREW exige >=1"),
        "farm_tiles": Feature("farm_tiles",
                              lambda o: o["infrastructure"]["completed"]["FARM_TILES"], b["farm"],
                              "parcelas construidas (tope 120)"),
        "seeds": Feature("seeds", lambda o: o["inventory"]["SEEDS"]["available"], b["seeds"],
                         "plantar gasta 1 SEED por parcela y SOLO el fermentado "
                         "las devuelve (5 PLANT -> 25 bebidas + 5 SEEDS); es el "
                         "cuello de botella en combined_scarcity, que arranca con 4"),
        "stills": Feature("stills",
                          lambda o: o["infrastructure"]["completed"]["STILL"], (1, 2, 4),
                          "alambiques: limitan fermentados en paralelo"),
        "wood": Feature("wood", lambda o: o["inventory"]["WOOD"]["available"], b["wood"],
                        "madera: insumo de MAKE_BARREL; regenera 2 por estacion"),
        "stone": Feature("stone", lambda o: o["inventory"]["STONE"]["available"], b["stone"],
                         "piedra: insumo de los BUILD_*"),
        "season": Feature("season", lambda o: o["time"]["season"] - 1, (1, 2, 3),
                          "estacion 1-4: ciclo de cultivo y regeneracion"),
    }


FEATURE_SETS: Dict[str, List[str]] = {
    # Escenarios normales: reservas grandes, episodios largos, la estacion pesa.
    "default": ["drink_days", "food_days", "empty_barrels", "farm_tiles", "season"],
    # Escasez extrema: `seeds` ata mucho mas que `season`, y la mayoria de los
    # episodios acaban antes de cambiar de estacion.
    "scarce": ["drink_days", "food_days", "empty_barrels", "farm_tiles", "seeds"],
    "scarce_plus": ["drink_days", "food_days", "plant_days", "empty_barrels",
                    "farm_tiles", "seeds"],
}


class Discretizer:
    def __init__(self, names: Sequence[str] = None, buckets: str = "wide",
                 feature_set: str = None):
        if buckets not in BUCKETS:
            raise ValueError(f"buckets debe ser uno de {sorted(BUCKETS)}")
        reg = _registry(buckets)
        if names is None:
            names = FEATURE_SETS[feature_set or "default"]
        unknown = [n for n in names if n not in reg]
        if unknown:
            raise ValueError(f"features desconocidos: {unknown}; "
                             f"disponibles: {sorted(reg)}")
        self.buckets = buckets
        self.names = list(names)
        self.features = [reg[n] for n in names]
        self.n_states = 1
        for f in self.features:
            self.n_states *= f.n

    def __call__(self, obs: dict) -> int:
        idx = 0
        for f in self.features:
            idx = idx * f.n + _bucket(f.extract(obs), f.edges)
        return idx

    def describe(self, state: int) -> dict:
        """Invierte el indice: util para imprimir la politica aprendida."""
        out = {}
        for f in reversed(self.features):
            out[f.name] = state % f.n
            state //= f.n
        return dict(reversed(list(out.items())))

    def __repr__(self) -> str:
        dims = "x".join(str(f.n) for f in self.features)
        return (f"<Discretizer {self.buckets} [{', '.join(self.names)}] "
                f"{dims} = {self.n_states} estados>")
