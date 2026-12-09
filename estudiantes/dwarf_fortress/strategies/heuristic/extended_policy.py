"""Simulator-only extensions of the immutable portable V1 heuristic.

V2A adds food gathering.  V2B additionally reasons about farm expansion and
wood gathering.  Both variants require the simulator's full observation and
therefore have no confirmed DFHack compatibility.

The drink and barrel candidates are produced by ``AdaptiveScorePolicy`` after
an exact projection to its original portable schema.  This keeps the V1
parameters, feasibility filters, order memory, and score components unchanged.
New candidates use the same weighted equation::

    score = w_u * urgency + w_f * future_benefit
            - w_c * resource_cost - w_o * overproduction

All values used below are either policy design parameters or fields present in
the documented full simulator observation/configuration.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import math

from strategies.heuristic.policy import (
    AdaptiveScorePolicy,
    HeuristicParameters,
    _clamp,
    _known_number,
)


# Values audited in dwarf_sim.config.ECONOMIES.  They affect simulated crop
# output and are deliberately labelled simulator-specific rather than DF facts.
SIMULATOR_ECONOMY_YIELD_FACTORS = {
    "abundant": 1.6,
    "normal": 1.0,
    "scarce": 0.48,
}


@dataclass(frozen=True)
class ExtendedHeuristicParameters:
    """Parameters fixed before the 60-episode development pilot."""

    food_units_per_person_day: float = 7.0 / 84.0
    food_target_reserve_days: float = 42.0
    food_critical_reserve_days: float = 14.0
    food_overproduction_factor: float = 1.30
    max_pending_gather_food: int = 2
    max_pending_expand_farm: int = 2
    max_pending_gather_wood: int = 1
    farm_capacity_margin: float = 1.15
    wood_safety_stock: int = 1
    queue_pressure_scale: float = 2.0

    def __post_init__(self):
        positive = (
            "food_units_per_person_day",
            "food_target_reserve_days",
            "food_critical_reserve_days",
            "food_overproduction_factor",
            "farm_capacity_margin",
            "queue_pressure_scale",
        )
        if any(getattr(self, name) <= 0 for name in positive):
            raise ValueError("positive extended parameters must be greater than zero")
        if self.food_critical_reserve_days > self.food_target_reserve_days:
            raise ValueError("critical food reserve cannot exceed the target")
        if self.food_overproduction_factor < 1:
            raise ValueError("food overproduction factor must be at least one")
        for name in (
            "max_pending_gather_food",
            "max_pending_expand_farm",
            "max_pending_gather_wood",
            "wood_safety_stock",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be nonnegative")

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, values: dict):
        if not isinstance(values, dict):
            raise TypeError("extended parameters must be a JSON object")
        known = {field.name for field in fields(cls)}
        unknown = set(values) - known
        if unknown:
            raise ValueError(f"unknown extended parameters: {sorted(unknown)}")
        return cls(**values)


def _available(observation: dict, kind: str) -> float | None:
    row = observation.get("inventory", {}).get(kind)
    if not isinstance(row, dict):
        return None
    return _known_number(row.get("available"))


def project_full_to_portable(observation: dict) -> dict:
    """Project a full simulator observation to the exact schema consumed by V1."""
    inventory = observation.get("inventory")
    if not isinstance(inventory, dict):
        portable_inventory = None
    else:
        portable_inventory = {}
        for kind, row in inventory.items():
            if not isinstance(row, dict):
                continue
            portable_inventory[kind] = {
                "total_units": row.get("total"),
                "unflagged_units": row.get("available"),
            }
    all_dwarves = observation.get("population", {}).get("all")
    citizen_ids = None
    if isinstance(all_dwarves, list):
        citizen_ids = [row.get("id") for row in all_dwarves
                       if isinstance(row, dict) and row.get("alive") is True]
    storage = observation.get("storage", {})
    return {
        "schema_version": 1,
        "source": "simulator_projection",
        "population": {"current_citizen_ids": citizen_ids},
        "inventory": {"by_type": portable_inventory, "accessible_units": None},
        "storage": {
            "drink_units_total": storage.get("drink_units_total"),
            "barrels_total": storage.get("total"),
            "empty_unflagged_barrels": storage.get("empty_available"),
            "drink_units_accessible": None,
        },
        "supported_actions": {
            "WAIT": True,
            "BREW": True,
            "MAKE_BARREL": True,
        },
        "production": {"queued_orders": None},
    }


class ExtendedScorePolicy(AdaptiveScorePolicy):
    """Base for deterministic simulator-only variants.

    ``variant`` is either ``V2A`` or ``V2B``.  A policy submits one action per
    daily decision, as V1 does; quantity can create one or two jobs.
    """

    VARIANT_ACTIONS = {
        "V2A": ("WAIT", "BREW_1", "BREW_2", "MAKE_BARREL_1",
                "MAKE_BARREL_2", "GATHER_FOOD_1", "GATHER_FOOD_2"),
        "V2B": ("WAIT", "BREW_1", "BREW_2", "MAKE_BARREL_1",
                "MAKE_BARREL_2", "GATHER_FOOD_1", "GATHER_FOOD_2",
                "EXPAND_FARM_1", "EXPAND_FARM_2", "GATHER_WOOD_1"),
    }

    def __init__(
        self,
        base_parameters: HeuristicParameters | dict | None = None,
        extended_parameters: ExtendedHeuristicParameters | dict | None = None,
        *,
        variant: str,
    ):
        if variant not in self.VARIANT_ACTIONS:
            raise ValueError(f"unknown extended heuristic variant: {variant}")
        self.variant = variant
        if extended_parameters is None:
            self.extended_parameters = ExtendedHeuristicParameters()
        elif isinstance(extended_parameters, ExtendedHeuristicParameters):
            self.extended_parameters = extended_parameters
        else:
            self.extended_parameters = ExtendedHeuristicParameters.from_dict(
                extended_parameters
            )
        super().__init__(base_parameters)

    def reset(self, observation, config):
        super().reset(project_full_to_portable(observation), config)
        config = config if isinstance(config, dict) else {}
        self._sim_config = {
            "harvest_yield_min": float(config.get("harvest_yield_min", 1)),
            "harvest_yield_max": float(config.get("harvest_yield_max", 6)),
            "crop_growth_days": float(config.get("crop_growth_days", 24)),
            "gather_food_work_days": 1.5,
            "gather_wood_work_days": 2.0,
            "build_days": float(config.get("build_days", 4)),
            "max_farm_tiles": int(config.get("max_farm_tiles", 120)),
            "max_pending_jobs": int(config.get("max_pending_jobs", 120)),
        }

    @staticmethod
    def _pending(observation: dict, kind: str) -> int:
        production = observation.get("production", {})
        queued = production.get("queued", {})
        running = production.get("running", {})
        jobs = production.get("jobs", [])
        count = 0
        if isinstance(queued, dict):
            count += int(queued.get(kind, 0) or 0)
        if isinstance(running, dict):
            count += int(running.get(kind, 0) or 0)
        # waiting_worker does not appear in queued/running aggregate counts.
        if isinstance(jobs, list):
            count += sum(
                row.get("kind") == kind and row.get("status") == "waiting_worker"
                for row in jobs if isinstance(row, dict)
            )
        return count

    def _population(self, observation: dict) -> float | None:
        return _known_number(observation.get("population", {}).get("alive"))

    def _labor_cost(self, observation: dict, work_days: float, quantity: int) -> float:
        labor = observation.get("labor", {})
        available = _known_number(labor.get("available_workers")) or 0.0
        working = _known_number(labor.get("working")) or 0.0
        workforce = max(1.0, available + working)
        production = observation.get("production", {})
        queued = production.get("queued", {})
        queue_total = (sum(value for value in queued.values()
                           if isinstance(value, (int, float)))
                       if isinstance(queued, dict) else 0.0)
        busy_fraction = _clamp(working / workforce)
        queue_pressure = _clamp(queue_total /
                                (workforce * self.extended_parameters.queue_pressure_scale))
        work_fraction = _clamp(quantity * work_days / workforce)
        return 0.50 * work_fraction + 0.30 * busy_fraction + 0.20 * queue_pressure

    def _food_features(self, observation: dict) -> dict | None:
        population = self._population(observation)
        food = _available(observation, "FOOD")
        plants = _available(observation, "PLANT")
        if population is None or population <= 0 or food is None or plants is None:
            return None
        p = self.extended_parameters
        daily_demand = population * p.food_units_per_person_day
        target = max(1.0, daily_demand * p.food_target_reserve_days)
        stock = food + plants
        agriculture = observation.get("agriculture", {})
        stages = agriculture.get("tiles_by_stage", {})
        future_tiles = sum(float(stages.get(name, 0) or 0)
                           for name in ("growing", "ready", "harvesting"))
        environment = observation.get("environment", {})
        soil = _known_number(environment.get("soil_factor")) or 0.0
        economy = environment.get("economy")
        economy_factor = SIMULATOR_ECONOMY_YIELD_FACTORS.get(economy, 0.0)
        configured_yield = ((self._sim_config["harvest_yield_min"]
                             + self._sim_config["harvest_yield_max"]) / 2.0)
        expected_tile_yield = max(0.0, configured_yield * soil * economy_factor)
        future_farm = future_tiles * expected_tile_yield
        pending_gather = self._pending(observation, "GATHER_FOOD")
        expected_gather = max(1.0, round(soil * 2.0)) if soil > 0 else 0.0
        effective = stock + future_farm + pending_gather * expected_gather
        deficit = max(0.0, target - effective)
        reserve_days = stock / daily_demand
        shortage = _clamp(deficit / target)
        critical = _clamp((p.food_critical_reserve_days - reserve_days)
                          / p.food_critical_reserve_days)
        return {
            "population": population,
            "daily_demand": daily_demand,
            "target": target,
            "stock": stock,
            "deficit": deficit,
            "shortage": shortage,
            "critical": critical,
            "future_farm": future_farm,
            "expected_tile_yield": expected_tile_yield,
            "expected_gather": expected_gather,
            "pending_gather": pending_gather,
        }

    def _weighted(self, urgency: float, future: float, cost: float,
                  overproduction: float) -> dict:
        p = self.parameters
        total = (p.urgency_weight * urgency
                 + p.future_benefit_weight * future
                 - p.resource_cost_weight * cost
                 - p.overproduction_weight * overproduction)
        return {
            "urgency": urgency,
            "future_benefit": future,
            "resource_cost": cost,
            "overproduction": overproduction,
            "score": total,
        }

    def _gather_food_scores(self, observation: dict, food: dict) -> dict:
        p = self.extended_parameters
        environment = observation.get("environment", {})
        reserves = environment.get("natural_reserves", {})
        wild_food = _known_number(reserves.get("wild_food"))
        if (wild_food is None or wild_food <= 0 or food["deficit"] <= 0
                or food["expected_gather"] <= 0
                or food["pending_gather"] >= p.max_pending_gather_food):
            return {}
        capacity = min(
            p.max_pending_gather_food - food["pending_gather"],
            max(0, math.floor(wild_food / food["expected_gather"])),
        )
        result = {}
        for quantity in (1, 2):
            if quantity > capacity:
                continue
            expected = min(wild_food, quantity * food["expected_gather"])
            coverage = min(expected, food["deficit"]) / max(
                food["deficit"], food["expected_gather"]
            )
            urgency = (0.65 * food["shortage"] + 0.35 * food["critical"])
            urgency *= 0.5 + 0.5 * coverage
            future = min(expected, food["deficit"]) / food["target"]
            cost = self._labor_cost(
                observation, self._sim_config["gather_food_work_days"], quantity
            )
            excess = max(0.0, food["stock"] + food["future_farm"] + expected
                         - food["target"] * p.food_overproduction_factor)
            overproduction = (excess / food["target"]
                              + food["pending_gather"]
                              / max(1, p.max_pending_gather_food))
            result[f"GATHER_FOOD_{quantity}"] = self._weighted(
                urgency, future, cost, overproduction
            )
        return result

    def _farm_scores(self, observation: dict, food: dict) -> dict:
        p = self.extended_parameters
        agriculture = observation.get("agriculture", {})
        tiles = _known_number(agriculture.get("tiles_total"))
        seeds = _known_number(agriculture.get("seeds_available"))
        stages = agriculture.get("tiles_by_stage", {})
        active_tiles = (sum(float(stages.get(name, 0) or 0)
                            for name in ("planting", "growing", "ready", "harvesting"))
                        if isinstance(stages, dict) else 0.0)
        if tiles is None or seeds is None or food["expected_tile_yield"] <= 0:
            return {}
        pending = self._pending(observation, "EXPAND_FARM")
        seed_supported_tiles = math.floor(seeds + active_tiles)
        desired = math.ceil(
            food["daily_demand"] * self._sim_config["crop_growth_days"]
            / food["expected_tile_yield"] * p.farm_capacity_margin
        )
        desired = min(desired, seed_supported_tiles, self._sim_config["max_farm_tiles"])
        gap = max(0, desired - math.floor(tiles) - pending)
        capacity = min(gap, p.max_pending_expand_farm - pending)
        if capacity <= 0:
            return {}
        result = {}
        for quantity in (1, 2):
            if quantity > capacity:
                continue
            expected_cycle_output = quantity * food["expected_tile_yield"]
            gap_coverage = quantity / max(1, desired - math.floor(tiles))
            urgency = food["shortage"] * (0.45 + 0.55 * gap_coverage)
            future = min(expected_cycle_output, food["deficit"]) / food["target"]
            cost = self._labor_cost(
                observation, self._sim_config["build_days"], quantity
            )
            extra = max(0.0, tiles + pending + quantity - desired)
            overproduction = (extra / max(1, desired)
                              + pending / max(1, p.max_pending_expand_farm))
            result[f"EXPAND_FARM_{quantity}"] = self._weighted(
                urgency, future, cost, overproduction
            )
        return result

    def _wood_scores(self, observation: dict) -> dict:
        p = self.extended_parameters
        wood = _available(observation, "WOOD")
        plants = _available(observation, "PLANT")
        population = self._population(observation)
        storage = observation.get("storage", {})
        drinks = _known_number(storage.get("drink_units_total"))
        empty = _known_number(storage.get("empty_available"))
        reserves = observation.get("environment", {}).get("natural_reserves", {})
        trees = _known_number(reserves.get("trees"))
        pending = self._pending(observation, "GATHER_WOOD")
        if any(value is None for value in (wood, plants, population, drinks, empty, trees)):
            return {}
        if trees <= 0 or pending >= p.max_pending_gather_wood:
            return {}
        daily_drink = population * self.parameters.drink_units_per_person_day
        target = max(self.parameters.expected_drinks_per_brew,
                     daily_drink * self.parameters.target_reserve_days)
        deficit = max(0.0, target - drinks)
        possible_brews = math.floor(max(0.0, plants - self.parameters.plant_safety_reserve)
                                    / self.parameters.plants_per_brew)
        needed_barrels = min(possible_brews,
                             math.ceil(deficit / self.parameters.expected_drinks_per_brew))
        barrel_gap = max(0, needed_barrels - math.floor(empty)
                         - self._pending(observation, "MAKE_BARREL"))
        desired_wood = barrel_gap + p.wood_safety_stock
        wood_gap = max(0.0, desired_wood - wood - pending)
        if wood_gap <= 0:
            return {}
        soil_wood = _known_number(
            observation.get("environment", {}).get("wood_factor")
        ) or 0.0
        expected = max(1.0, round(soil_wood * 2.0))
        urgency = _clamp(deficit / target) * min(1.0, wood_gap)
        future = min(expected, wood_gap) / max(1.0, desired_wood)
        cost = self._labor_cost(
            observation, self._sim_config["gather_wood_work_days"], 1
        )
        excess = max(0.0, wood + pending + expected
                     - desired_wood * self.extended_parameters.food_overproduction_factor)
        overproduction = excess / max(1.0, desired_wood)
        return {"GATHER_WOOD_1": self._weighted(
            urgency, future, cost, overproduction
        )}

    def score_actions(self, observation: dict) -> dict[str, dict]:
        portable = project_full_to_portable(observation)
        scores = super().score_actions(portable)
        food = self._food_features(observation)
        if food is None:
            return scores
        scores.update(self._gather_food_scores(observation, food))
        if self.variant == "V2B":
            scores.update(self._farm_scores(observation, food))
            scores.update(self._wood_scores(observation))
        return scores

    def act(self, observation):
        portable = project_full_to_portable(observation)
        self._reconcile_memory(portable)
        scores = self.score_actions(observation)
        action_order = self.VARIANT_ACTIONS[self.variant]
        winner = max(
            (name for name in action_order if name in scores),
            key=lambda name: (scores[name]["score"], -action_order.index(name)),
        )
        self.steps += 1
        self._last_registered = None
        if winner == "WAIT":
            return {"type": "WAIT"}
        kind, quantity_text = winner.rsplit("_", 1)
        quantity = int(quantity_text)
        if kind == "BREW":
            self._pending_brew.extend(
                [self.parameters.order_memory_days] * quantity
            )
            self._last_registered = (kind, quantity)
        elif kind == "MAKE_BARREL":
            self._pending_barrel.extend(
                [self.parameters.order_memory_days] * quantity
            )
            self._last_registered = (kind, quantity)
        return {"type": kind, "quantity": quantity}


class HeuristicV2A(ExtendedScorePolicy):
    """V1 drink/barrel logic plus simulator-observed ``GATHER_FOOD``."""

    def __init__(self, base_parameters=None, extended_parameters=None):
        super().__init__(base_parameters, extended_parameters, variant="V2A")


class HeuristicV2B(ExtendedScorePolicy):
    """V2A plus ``EXPAND_FARM`` and justified ``GATHER_WOOD`` support."""

    def __init__(self, base_parameters=None, extended_parameters=None):
        super().__init__(base_parameters, extended_parameters, variant="V2B")
