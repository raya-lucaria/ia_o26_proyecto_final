"""Baselines heuristicos. Definidos AQUI, no en `simulator/`.

Los tres del simulador (`wait`, `threshold`, `investor`) son obligatorios, pero
`investor` trae `FARM_TILES < 8` escrito a mano en policies.py:49, y ese tope
es justo lo que lo limita: quitarlo lo lleva de ~110 dias al horizonte completo
en `scarce_food`. Comparar el agente aprendido contra el `investor` con tope es
ganarle a un baseline mutilado. `investor_nocap` es el baseline fuerte honesto.
"""
from __future__ import annotations

from simlink import load_policy  # noqa: F401  (reexport por conveniencia)
from dwarf_sim.policies import ThresholdPolicy, available


class InvestorNoCap(ThresholdPolicy):
    """`InvestorPolicy` sin el tope artificial de 8 parcelas."""

    def __init__(self, farm_batch: int = 4, max_tiles: int = 120, stills: int = 3):
        self.farm_batch = farm_batch
        self.max_tiles = max_tiles
        self.stills = stills

    def act(self, o):
        acts = super().act(o)
        if not isinstance(acts, list):
            acts = [acts]
        acts = [a for a in acts if a.get("type") != "WAIT"]
        done, pend = o["infrastructure"]["completed"], o["infrastructure"]["pending"]
        if done["FARM_TILES"] < self.max_tiles and pend["FARM"] == 0:
            acts.append({"type": "EXPAND_FARM", "quantity": self.farm_batch})
        if done["STILL"] < self.stills and pend["STILL"] == 0 and available(o, "STONE") >= 1:
            acts.append({"type": "BUILD_STILL"})
        return acts[:6] or {"type": "WAIT"}


BASELINES = {
    "wait": lambda: load_policy("wait"),
    "threshold": lambda: load_policy("threshold"),
    "investor": lambda: load_policy("investor"),
    "investor_nocap": InvestorNoCap,
    # En escasez extrema invertir MENOS gana: en combined_scarcity/hard, 24
    # semillas, lote 1 escapa a 10 anos en 11/24 y lote 8 solo en 2/24. Estos
    # son los heuristicos mas fuertes que encontramos ahi; compararse contra
    # el de lote 4 seria ganarle al heuristico equivocado.
    "nocap_1_1": lambda: InvestorNoCap(farm_batch=1, stills=1),
    "nocap_1_3": lambda: InvestorNoCap(farm_batch=1, stills=3),
}
