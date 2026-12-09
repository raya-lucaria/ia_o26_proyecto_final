"""Evaluador común, congelado y recuperable para las estrategias del equipo."""

from .registry import STRATEGIES, StrategySpec

__all__ = ["STRATEGIES", "StrategySpec"]
