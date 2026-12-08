"""Pone `simulator/` en sys.path sin copiar ni modificar nada de el.

El simulador es base de evaluacion compartida del equipo: este paquete lo
importa en modo solo-lectura. Nunca escribas en `simulator/` desde aqui.
"""
from __future__ import annotations
import sys
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent.parent / "simulator"

if not (SIM_DIR / "dwarf_sim" / "__init__.py").exists():
    raise RuntimeError(f"No encuentro dwarf_sim en {SIM_DIR}")
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from dwarf_sim.constants import DAYS_PER_YEAR, DAYS_PER_SEASON  # noqa: E402
from dwarf_sim.config import DIFFICULTIES, SCENARIOS, make_config  # noqa: E402
from dwarf_sim.engine import SurvivalSimulator  # noqa: E402
from dwarf_sim.policies import load_policy  # noqa: E402

__all__ = ["SIM_DIR", "DAYS_PER_YEAR", "DAYS_PER_SEASON", "DIFFICULTIES",
           "SCENARIOS", "make_config", "SurvivalSimulator", "load_policy"]
