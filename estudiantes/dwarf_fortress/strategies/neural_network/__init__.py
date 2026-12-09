"""Portable supervised MLP strategy for Dwarf Fortress experiments."""

from .policy import NeuralNetworkPolicy, OrderControlledNeuralNetworkPolicy

__all__ = ["NeuralNetworkPolicy", "OrderControlledNeuralNetworkPolicy"]
