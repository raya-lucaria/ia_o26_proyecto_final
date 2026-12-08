"""Deterministic score-based policy over portable observations only."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import math


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _known_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)


@dataclass(frozen=True)
class HeuristicParameters:
    urgency_weight: float = 4.0
    future_benefit_weight: float = 2.0
    resource_cost_weight: float = 0.75
    overproduction_weight: float = 3.0
    wait_bias: float = 0.05
    target_reserve_days: float = 56.0
    critical_reserve_days: float = 14.0
    overproduction_factor: float = 1.30
    drink_units_per_person_day: float = 7.0 / 84.0
    expected_drinks_per_brew: float = 25.0
    plants_per_brew: int = 5
    plant_safety_reserve: int = 1
    target_empty_barrels: int = 1
    max_pending_brew: int = 2
    max_pending_barrel: int = 2
    order_memory_days: int = 4

    def __post_init__(self):
        positive = (
            "urgency_weight", "future_benefit_weight", "resource_cost_weight",
            "overproduction_weight", "target_reserve_days",
            "critical_reserve_days", "overproduction_factor",
            "drink_units_per_person_day", "expected_drinks_per_brew",
            "plants_per_brew", "order_memory_days",
        )
        if any(getattr(self, name) <= 0 for name in positive):
            raise ValueError("positive heuristic parameters must be greater than zero")
        if self.wait_bias < 0:
            raise ValueError("wait_bias must be nonnegative")
        if self.critical_reserve_days > self.target_reserve_days:
            raise ValueError("critical_reserve_days cannot exceed target_reserve_days")
        if self.overproduction_factor < 1:
            raise ValueError("overproduction_factor must be at least one")
        for name in ("plant_safety_reserve", "target_empty_barrels",
                     "max_pending_brew", "max_pending_barrel"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be nonnegative")

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, values: dict):
        if not isinstance(values, dict):
            raise TypeError("heuristic parameters must be a JSON object")
        known = {field.name for field in fields(cls)}
        unknown = set(values) - known
        if unknown:
            raise ValueError(f"unknown heuristic parameters: {sorted(unknown)}")
        return cls(**values)


class AdaptiveScorePolicy:
    """Choose the highest-scoring reasonable portable action.

    Estimated pending orders are internal beliefs, not observed facts.  They are
    aged out after a bounded number of decisions and reconciled when drinks or
    barrel counts visibly increase.
    """

    ACTION_ORDER = ("WAIT", "BREW_1", "BREW_2", "MAKE_BARREL_1", "MAKE_BARREL_2")

    def __init__(self, parameters: HeuristicParameters | dict | None = None, **overrides):
        if parameters is None:
            values = overrides
        elif isinstance(parameters, HeuristicParameters):
            values = {**parameters.as_dict(), **overrides}
        elif isinstance(parameters, dict):
            values = {**parameters, **overrides}
        else:
            raise TypeError("parameters must be HeuristicParameters, dict, or None")
        self.parameters = HeuristicParameters.from_dict(values)
        self.reset({}, {})

    def reset(self, observation, config):
        self._pending_brew: list[int] = []
        self._pending_barrel: list[int] = []
        self._previous_drinks = None
        self._previous_barrels = None
        self._last_registered: tuple[str, int] | None = None
        self.steps = 0

    @staticmethod
    def _inventory_units(observation, kind):
        inventory = observation.get("inventory", {}).get("by_type")
        if not isinstance(inventory, dict):
            return None
        row = inventory.get(kind)
        if not isinstance(row, dict):
            return 0.0
        return _known_number(row.get("unflagged_units"))

    def _reconcile_memory(self, observation):
        self._pending_brew = [ttl - 1 for ttl in self._pending_brew if ttl > 1]
        self._pending_barrel = [ttl - 1 for ttl in self._pending_barrel if ttl > 1]
        drinks = _known_number(observation.get("storage", {}).get("drink_units_total"))
        barrels = _known_number(observation.get("storage", {}).get("barrels_total"))
        p = self.parameters
        if (drinks is not None and self._previous_drinks is not None
                and drinks > self._previous_drinks and self._pending_brew):
            observed_gain = drinks - self._previous_drinks
            completed = max(1, round(observed_gain / p.expected_drinks_per_brew))
            del self._pending_brew[:completed]
        if (barrels is not None and self._previous_barrels is not None
                and barrels > self._previous_barrels and self._pending_barrel):
            completed = max(1, round(barrels - self._previous_barrels))
            del self._pending_barrel[:completed]
        self._previous_drinks = drinks
        self._previous_barrels = barrels

    def _features(self, observation):
        population_ids = observation.get("population", {}).get("current_citizen_ids")
        population = (float(len(population_ids))
                      if isinstance(population_ids, list) and population_ids else None)
        storage = observation.get("storage", {})
        drinks = _known_number(storage.get("drink_units_total"))
        empty = _known_number(storage.get("empty_unflagged_barrels"))
        barrels = _known_number(storage.get("barrels_total"))
        plants = self._inventory_units(observation, "PLANT")
        wood = self._inventory_units(observation, "WOOD")
        supported = observation.get("supported_actions", {})
        return {
            "population": population,
            "drinks": drinks,
            "empty_barrels": empty,
            "barrels": barrels,
            "plants": plants,
            "wood": wood,
            "supported": supported if isinstance(supported, dict) else {},
        }

    def score_actions(self, observation) -> dict[str, dict]:
        """Return auditable score components for each reasonable action."""
        f = self._features(observation)
        p = self.parameters
        scores = {
            "WAIT": {"urgency": 0.0, "future_benefit": 0.0,
                     "resource_cost": 0.0, "overproduction": 0.0,
                     "score": p.wait_bias}
        }
        if f["population"] is None or f["drinks"] is None:
            return scores

        daily_demand = f["population"] * p.drink_units_per_person_day
        target_units = max(p.expected_drinks_per_brew, daily_demand * p.target_reserve_days)
        pending_brew = len(self._pending_brew)
        pending_barrel = len(self._pending_barrel)
        effective_drinks = f["drinks"] + pending_brew * p.expected_drinks_per_brew
        reserve_days = f["drinks"] / daily_demand
        deficit = max(0.0, target_units - effective_drinks)
        shortage = _clamp(deficit / target_units)
        critical = _clamp((p.critical_reserve_days - reserve_days)
                          / p.critical_reserve_days)

        plants = f["plants"]
        empty = f["empty_barrels"]
        if (f["supported"].get("BREW") is True and plants is not None
                and empty is not None):
            usable_plants = max(0.0, plants - p.plant_safety_reserve)
            plant_orders = math.floor(usable_plants / p.plants_per_brew)
            # Pending queued orders may not yet reserve a visible empty barrel.
            container_orders = max(0, math.floor(empty) - pending_brew)
            capacity = min(plant_orders, container_orders,
                           max(0, p.max_pending_brew - pending_brew))
            for quantity in (1, 2):
                if quantity > capacity or deficit <= 0:
                    continue
                expected = quantity * p.expected_drinks_per_brew
                coverage = min(expected, deficit) / max(deficit, p.expected_drinks_per_brew)
                urgency = (0.65 * shortage + 0.35 * critical) * (0.5 + 0.5 * coverage)
                future = min(expected, deficit) / target_units
                plant_fraction = quantity * p.plants_per_brew / max(plants, 1.0)
                scarcity_penalty = _clamp((2 * quantity * p.plants_per_brew - plants)
                                          / max(quantity * p.plants_per_brew, 1))
                cost = 0.75 * plant_fraction + 0.25 * scarcity_penalty
                excess = max(0.0, effective_drinks + expected
                             - target_units * p.overproduction_factor)
                overproduction = excess / target_units + pending_brew / max(1, p.max_pending_brew)
                total = (p.urgency_weight * urgency
                         + p.future_benefit_weight * future
                         - p.resource_cost_weight * cost
                         - p.overproduction_weight * overproduction)
                scores[f"BREW_{quantity}"] = {
                    "urgency": urgency, "future_benefit": future,
                    "resource_cost": cost, "overproduction": overproduction,
                    "score": total,
                }

        wood = f["wood"]
        if (f["supported"].get("MAKE_BARREL") is True and wood is not None
                and empty is not None):
            desired_brews = math.ceil(deficit / p.expected_drinks_per_brew) if deficit else 0
            if plants is not None:
                desired_brews = min(desired_brews,
                                    math.floor(max(0, plants - p.plant_safety_reserve)
                                               / p.plants_per_brew))
            container_gap = max(0, desired_brews - math.floor(empty) - pending_barrel)
            future_gap = max(0, p.target_empty_barrels - math.floor(empty) - pending_barrel)
            needed = max(container_gap, future_gap)
            capacity = min(math.floor(wood), max(0, p.max_pending_barrel - pending_barrel))
            for quantity in (1, 2):
                if quantity > capacity or needed <= 0:
                    continue
                covered = min(quantity, needed)
                urgency = shortage * covered / max(1, needed)
                future = min(quantity * 30.0, deficit) / target_units
                cost = quantity / max(wood, 1.0)
                excess_empty = max(0.0, empty + pending_barrel + quantity
                                   - max(p.target_empty_barrels, desired_brews))
                overproduction = (excess_empty / max(1, p.target_empty_barrels)
                                  + pending_barrel / max(1, p.max_pending_barrel))
                total = (p.urgency_weight * urgency
                         + p.future_benefit_weight * future
                         - p.resource_cost_weight * cost
                         - p.overproduction_weight * overproduction)
                scores[f"MAKE_BARREL_{quantity}"] = {
                    "urgency": urgency, "future_benefit": future,
                    "resource_cost": cost, "overproduction": overproduction,
                    "score": total,
                }
        return scores

    def act(self, observation):
        self._reconcile_memory(observation)
        scores = self.score_actions(observation)
        # Stable declared order is the deterministic tie breaker.
        winner = max((name for name in self.ACTION_ORDER if name in scores),
                     key=lambda name: (scores[name]["score"], -self.ACTION_ORDER.index(name)))
        self.steps += 1
        self._last_registered = None
        if winner == "WAIT":
            return {"type": "WAIT"}
        kind, quantity_text = winner.rsplit("_", 1)
        quantity = int(quantity_text)
        if kind == "BREW":
            self._pending_brew.extend([self.parameters.order_memory_days] * quantity)
        else:
            self._pending_barrel.extend([self.parameters.order_memory_days] * quantity)
        self._last_registered = (kind, quantity)
        return {"type": kind, "quantity": quantity}

    def observe_transition(self, observation, action, reward, next_observation,
                           terminated, truncated, info):
        if self._last_registered is None:
            return
        responses = info.get("action_results", []) if isinstance(info, dict) else []
        if responses and not all(row.get("accepted") for row in responses):
            kind, quantity = self._last_registered
            pending = self._pending_brew if kind == "BREW" else self._pending_barrel
            del pending[-quantity:]
        self._last_registered = None
