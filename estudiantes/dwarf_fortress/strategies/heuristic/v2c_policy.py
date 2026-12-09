"""V2C: hydration-aware partial brewing on top of the unchanged V2B policy.

This variant is deliberately simulator-only.  It uses the audited v0.2 rule
that one BREW job consumes between one and five available plump helmets and
produces five drink units per plant.  The simulator accepts (prequeues) a BREW
order before inputs are available; V2C does so only when an observable ready or
harvesting crop can satisfy the input soon, to avoid indefinitely blocked jobs.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import math

from strategies.heuristic.extended_policy import HeuristicV2B, _available
from strategies.heuristic.policy import HeuristicParameters, _clamp, _known_number


@dataclass(frozen=True)
class V2CHydrationParameters:
    """Fixed hydration parameters for the bounded V2C pilot."""

    drinks_per_plant: float = 5.0
    max_plants_per_brew: int = 5
    max_pending_brew: int = 1
    food_safety_reserve_days: float = 14.0
    prequeue_max_resource_wait_days: float = 4.0
    urgency_shortage_share: float = 0.55
    urgency_critical_share: float = 0.45

    def __post_init__(self):
        positive = (
            "drinks_per_plant", "max_plants_per_brew",
            "food_safety_reserve_days", "prequeue_max_resource_wait_days",
            "urgency_shortage_share", "urgency_critical_share",
        )
        if any(getattr(self, name) <= 0 for name in positive):
            raise ValueError("positive V2C parameters must be greater than zero")
        if self.max_pending_brew < 1:
            raise ValueError("max_pending_brew must be at least one")
        if not math.isclose(
            self.urgency_shortage_share + self.urgency_critical_share, 1.0
        ):
            raise ValueError("hydration urgency shares must add to one")

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, values: dict):
        if not isinstance(values, dict):
            raise TypeError("V2C hydration parameters must be a JSON object")
        known = {field.name for field in fields(cls)}
        unknown = set(values) - known
        if unknown:
            raise ValueError(f"unknown V2C parameters: {sorted(unknown)}")
        return cls(**values)


class HeuristicV2C(HeuristicV2B):
    """Preserve V2B food decisions and replace only BREW candidate scoring."""

    def __init__(
        self,
        base_parameters: HeuristicParameters | dict | None = None,
        extended_parameters=None,
        hydration_parameters: V2CHydrationParameters | dict | None = None,
    ):
        if hydration_parameters is None:
            self.hydration_parameters = V2CHydrationParameters()
        elif isinstance(hydration_parameters, V2CHydrationParameters):
            self.hydration_parameters = hydration_parameters
        else:
            self.hydration_parameters = V2CHydrationParameters.from_dict(
                hydration_parameters
            )
        super().__init__(base_parameters, extended_parameters)

    def reset(self, observation, config):
        super().reset(observation, config)
        config = config if isinstance(config, dict) else {}
        self._v2c_config = {
            "brew_days": float(config.get("brew_days", 2.0)),
            "harvest_days": float(config.get("harvest_days", 1.0)),
        }

    @staticmethod
    def _automatic_high_priority_jobs(observation: dict) -> int:
        """Count visible/inevitable PLANT and HARVEST work ahead of BREW."""
        queued = observation.get("production", {}).get("queued", {})
        explicit = 0
        if isinstance(queued, dict):
            explicit = int(queued.get("PLANT", 0) or 0) + int(
                queued.get("HARVEST", 0) or 0
            )
        agriculture = observation.get("agriculture", {})
        stages = agriculture.get("tiles_by_stage", {})
        if not isinstance(stages, dict):
            return explicit
        empty = int(stages.get("empty", 0) or 0)
        ready = int(stages.get("ready", 0) or 0)
        seeds = int(agriculture.get("seeds_available", 0) or 0)
        return explicit + min(empty, seeds) + ready

    def _estimated_brew_wait(self, observation: dict, resource_wait: float) -> float:
        labor = observation.get("labor", {})
        available = _known_number(labor.get("available_workers")) or 0.0
        working = _known_number(labor.get("working")) or 0.0
        workforce = max(1.0, available + working)
        higher = self._automatic_high_priority_jobs(observation)
        # Higher-priority jobs run in parallel when free workers exist.
        labor_delay = max(0.0, higher - available) / workforce
        return resource_wait + labor_delay + self._v2c_config["brew_days"]

    def _container_wait(self, observation: dict, daily_demand: float) -> float | None:
        storage = observation.get("storage", {})
        empty = _known_number(storage.get("empty_available"))
        if empty is not None and empty >= 1:
            return 0.0
        containers = storage.get("containers", [])
        waits = []
        if isinstance(containers, list) and daily_demand > 0:
            for row in containers:
                if (not isinstance(row, dict) or not row.get("accessible", False)
                        or row.get("forbidden", False)
                        or row.get("reserved_job")
                        or row.get("content_type") != "DRINK"):
                    continue
                amount = _known_number(row.get("amount"))
                if amount is not None and amount > 0:
                    waits.append(amount / daily_demand)
        return min(waits) if waits else None

    def _plant_input(self, observation: dict, drink_deficit: float) -> tuple[float, float, bool] | None:
        """Return expected input, resource wait, and whether this is prequeued."""
        h = self.hydration_parameters
        plants = _available(observation, "PLANT")
        if plants is None:
            return None
        needed = max(1, math.ceil(drink_deficit / h.drinks_per_plant))
        if plants >= 1:
            return min(h.max_plants_per_brew, math.floor(plants), needed), 0.0, False
        agriculture = observation.get("agriculture", {})
        stages = agriculture.get("tiles_by_stage", {})
        ready_soon = 0
        if isinstance(stages, dict):
            ready_soon = int(stages.get("ready", 0) or 0) + int(
                stages.get("harvesting", 0) or 0
            )
        if ready_soon <= 0:
            return None
        food = self._food_features(observation)
        if food is None or food["expected_tile_yield"] <= 0:
            return None
        expected = min(
            h.max_plants_per_brew,
            max(1, math.floor(ready_soon * food["expected_tile_yield"])),
            needed,
        )
        resource_wait = self._v2c_config["harvest_days"]
        if resource_wait > h.prequeue_max_resource_wait_days:
            return None
        return float(expected), resource_wait, True

    def _partial_brew_scores(self, observation: dict) -> dict:
        h = self.hydration_parameters
        population = _known_number(observation.get("population", {}).get("alive"))
        drinks = _known_number(
            observation.get("storage", {}).get("drink_units_accessible")
        )
        if drinks is None:
            drinks = _known_number(
                observation.get("storage", {}).get("drink_units_total")
            )
        if population is None or population <= 0 or drinks is None:
            return {}
        infrastructure = observation.get("infrastructure", {}).get("completed", {})
        stills = _known_number(infrastructure.get("STILL"))
        if stills is None or stills < 1:
            return {}
        labor = observation.get("labor", {})
        available = _known_number(labor.get("available_workers")) or 0.0
        working = _known_number(labor.get("working")) or 0.0
        if available + working <= 0:
            return {}
        pending = self._pending(observation, "BREW")
        if pending >= h.max_pending_brew:
            return {}

        base = self.parameters
        daily_demand = population * base.drink_units_per_person_day
        target = max(base.expected_drinks_per_brew,
                     daily_demand * base.target_reserve_days)
        deficit = max(0.0, target - drinks)
        if deficit <= 0:
            return {}
        plant_plan = self._plant_input(observation, deficit)
        if plant_plan is None:
            return {}
        input_units, plant_wait, prequeued = plant_plan
        container_wait = self._container_wait(observation, daily_demand)
        if container_wait is None:
            return {}
        resource_wait = max(plant_wait, container_wait)
        if resource_wait > h.prequeue_max_resource_wait_days:
            return {}
        wait_days = self._estimated_brew_wait(observation, resource_wait)
        expected_drinks = input_units * h.drinks_per_plant
        projected_drinks = max(0.0, drinks - daily_demand * wait_days)
        projected_reserve_days = projected_drinks / daily_demand
        shortage = _clamp(deficit / target)
        critical = _clamp(
            (base.critical_reserve_days - projected_reserve_days)
            / base.critical_reserve_days
        )
        coverage = min(expected_drinks, deficit) / max(
            deficit, h.drinks_per_plant
        )
        urgency = (h.urgency_shortage_share * shortage
                   + h.urgency_critical_share * critical)
        urgency *= 0.5 + 0.5 * coverage
        future = min(expected_drinks, deficit) / target

        food = _available(observation, "FOOD")
        plants = _available(observation, "PLANT")
        if food is None or plants is None:
            return {}
        food_features = self._food_features(observation)
        pending_food = 0.0
        future_farm = 0.0
        if food_features is not None:
            pending_food = (food_features["pending_gather"]
                            * food_features["expected_gather"])
            future_farm = food_features["future_farm"]
        post_brew_food = max(0.0, food + plants - input_units) + pending_food + future_farm
        food_safety = population * self.extended_parameters.food_units_per_person_day \
            * h.food_safety_reserve_days
        food_risk = _clamp((food_safety - post_brew_food) / max(1.0, food_safety))
        plant_fraction = input_units / max(1.0, plants if plants > 0 else input_units)
        labor_cost = self._labor_cost(
            observation, self._v2c_config["brew_days"] + resource_wait, 1
        )
        resource_cost = 0.45 * plant_fraction + 0.35 * food_risk + 0.20 * labor_cost
        excess = max(0.0, drinks + expected_drinks
                     - target * base.overproduction_factor)
        overproduction = excess / target + pending / h.max_pending_brew
        row = self._weighted(urgency, future, resource_cost, overproduction)
        row.update({
            "expected_input_plants": input_units,
            "expected_drinks": expected_drinks,
            "estimated_wait_days": wait_days,
            "projected_reserve_days": projected_reserve_days,
            "food_risk": food_risk,
            "prequeued": prequeued or resource_wait > 0,
        })
        return {"BREW_1": row}

    def score_actions(self, observation: dict) -> dict[str, dict]:
        scores = super().score_actions(observation)
        # Remove V1's conservative full-batch candidates and replace them with
        # the exact partial-brew candidate.  V2B food/farm/wood scores remain.
        scores.pop("BREW_1", None)
        scores.pop("BREW_2", None)
        scores.update(self._partial_brew_scores(observation))
        return scores
