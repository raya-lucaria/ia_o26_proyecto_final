"""Capability-aware V2C variants with separate simulator and DFHack contracts."""
from __future__ import annotations

from copy import deepcopy

from strategies.heuristic.extended_policy import _available
from strategies.heuristic.final_v2c import FinalHeuristicV2C
from strategies.heuristic.policy import _clamp, _known_number

from real_game.v2c_calibration.variants import (
    V2CHybridProtected, _v1_policy, portable_from_measurement,
)


SIMULATOR_EXACT_ACTIONS = (
    "WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM",
    "GATHER_WOOD", "BUILD_STILL", "BUILD_CARPENTER",
)
DFHACK_ADMITTED_ACTIONS = ("WAIT", "BREW", "MAKE_BARREL")
DFHACK_APPROXIMATE_ACTIONS = ("GATHER_FOOD", "GATHER_WOOD", "EXPAND_FARM")
DFHACK_UNAVAILABLE_ACTIONS = ("BUILD_STILL", "BUILD_CARPENTER")


def _pending(observation: dict, kind: str) -> int:
    production = observation.get("production", {})
    return int((production.get("queued", {}).get(kind, 0) or 0)
               + (production.get("running", {}).get(kind, 0) or 0))


class SimulatorCapabilityV2C(FinalHeuristicV2C):
    """Preserve final V2C and add scored bootstrap actions only when necessary."""

    VARIANT_ACTIONS = {
        **FinalHeuristicV2C.VARIANT_ACTIONS,
        "V2B": FinalHeuristicV2C.VARIANT_ACTIONS["V2B"]
        + ("BUILD_STILL_1", "BUILD_CARPENTER_1"),
    }

    def reset(self, observation, config):
        super().reset(observation, config)
        config = config if isinstance(config, dict) else {}
        self._bootstrap_config = {
            "build_days": float(config.get("build_days", 4.0)),
            "still_stone_cost": float(config.get("still_stone_cost", 1.0)),
            "carpenter_stone_cost": float(config.get("carpenter_stone_cost", 1.0)),
            "max_pending_jobs": int(config.get("max_pending_jobs", 120)),
        }

    def _hydration_features(self, observation: dict) -> dict | None:
        population = _known_number(observation.get("population", {}).get("alive"))
        drinks = _known_number(observation.get("storage", {}).get("drink_units_accessible"))
        if not population or drinks is None:
            return None
        daily = population * self.parameters.drink_units_per_person_day
        target = max(self.parameters.expected_drinks_per_brew,
                     daily * self.parameters.target_reserve_days)
        reserve_days = drinks / daily
        return {
            "shortage": _clamp((target - drinks) / target),
            "critical": _clamp((self.parameters.critical_reserve_days - reserve_days)
                               / self.parameters.critical_reserve_days),
            "target": target,
        }

    def _bootstrap_scores(self, observation: dict) -> dict[str, dict]:
        hydration = self._hydration_features(observation)
        if hydration is None:
            return {}
        infrastructure = observation.get("infrastructure", {}).get("completed", {})
        production = observation.get("production", {})
        queued_total = sum(int(value or 0) for value in production.get("queued", {}).values())
        running_total = sum(int(value or 0) for value in production.get("running", {}).values())
        if queued_total + running_total >= self._bootstrap_config["max_pending_jobs"]:
            return {}
        workers = _known_number(observation.get("labor", {}).get("available_workers"))
        working = _known_number(observation.get("labor", {}).get("working"))
        if workers is None or working is None or workers + working <= 0:
            return {}
        stone = _available(observation, "STONE")
        if stone is None:
            return {}
        urgency = (self.hydration_parameters.urgency_shortage_share * hydration["shortage"]
                   + self.hydration_parameters.urgency_critical_share * hydration["critical"])
        labor_cost = self._labor_cost(observation, self._bootstrap_config["build_days"], 1)
        result = {}

        stills = _known_number(infrastructure.get("STILL"))
        still_pending = _pending(observation, "BUILD_STILL")
        still_cost = self._bootstrap_config["still_stone_cost"]
        if stills == 0 and still_pending == 0 and stone >= still_cost:
            plants = _available(observation, "PLANT")
            stages = observation.get("agriculture", {}).get("tiles_by_stage", {})
            future_plants = int(stages.get("ready", 0) or 0) + int(stages.get("harvesting", 0) or 0)
            input_factor = 1.0 if (plants or 0) >= 1 or future_plants > 0 else 0.5
            future = hydration["shortage"] * input_factor
            material_cost = still_cost / max(stone, still_cost)
            resource_cost = 0.60 * material_cost + 0.40 * labor_cost
            row = self._weighted(urgency, future, resource_cost, 0.0)
            row.update({"investment": "STILL", "stone_cost": still_cost,
                        "basis": "enables frozen V2C BREW scoring"})
            result["BUILD_STILL_1"] = row

        carpenters = _known_number(infrastructure.get("CARPENTER"))
        carpenter_pending = _pending(observation, "BUILD_CARPENTER")
        carpenter_cost = self._bootstrap_config["carpenter_stone_cost"]
        empty = _known_number(observation.get("storage", {}).get("empty_available"))
        wood = _available(observation, "WOOD")
        trees = _known_number(observation.get("environment", {}).get(
            "natural_reserves", {}).get("trees"))
        barrel_need = (_clamp((self.parameters.target_empty_barrels - empty)
                              / max(1, self.parameters.target_empty_barrels))
                       if empty is not None else 0.0)
        if (carpenters == 0 and carpenter_pending == 0 and stone >= carpenter_cost
                and barrel_need > 0 and ((wood or 0) >= 1 or (trees or 0) > 0)):
            future = max(barrel_need, hydration["shortage"] * 0.5)
            material_cost = carpenter_cost / max(stone, carpenter_cost)
            resource_cost = 0.60 * material_cost + 0.40 * labor_cost
            row = self._weighted(max(urgency, barrel_need), future,
                                 resource_cost, 0.0)
            row.update({"investment": "CARPENTER", "stone_cost": carpenter_cost,
                        "basis": "enables frozen V2C MAKE_BARREL scoring"})
            result["BUILD_CARPENTER_1"] = row
        return result

    def score_actions(self, observation: dict) -> dict[str, dict]:
        scores = super().score_actions(observation)
        scores.update(self._bootstrap_scores(observation))
        return scores


class CapabilityAwareHybrid:
    """Select a contract explicitly; never relabel simulator support as DFHack support."""

    def __init__(self, capability_mode: str = "dfhack_protected"):
        if capability_mode not in {"dfhack_protected", "simulator_complete"}:
            raise ValueError("unknown capability mode")
        self.capability_mode = capability_mode
        self.simulator_policy = SimulatorCapabilityV2C() if capability_mode == "simulator_complete" else None

    def reset(self, observation, config):
        self.config = deepcopy(config) if isinstance(config, dict) else {}
        if self.simulator_policy is not None:
            self.simulator_policy.reset(observation, config)

    def act(self, observation):
        if self.simulator_policy is None:
            raise TypeError("DFHack protected mode requires decide_measurement")
        return self.simulator_policy.act(observation)

    def observe_transition(self, *args):
        if self.simulator_policy is not None:
            self.simulator_policy.observe_transition(*args)

    def decide_measurement(self, measurement: dict) -> dict:
        if self.capability_mode != "dfhack_protected":
            raise TypeError("simulator mode consumes full simulator observations")
        primary = V2CHybridProtected().decide(measurement)
        if primary.get("action") is not None:
            return primary
        portable, missing = portable_from_measurement(measurement)
        if portable is None:
            return primary
        v1 = _v1_policy()
        v1.reset(portable, {"decision_days": 1})
        alternative = v1.act(portable)
        protected = V2CHybridProtected()._protect(
            alternative, "v1_verified_alternative", measurement,
            primary.get("needs", {}), primary.get("excluded_actions", {}),
            primary.get("strict_issues", []),
        )
        if protected.get("action") is not None:
            protected["primary_rejection"] = {
                "status": primary.get("decision_status"),
                "proposed_action": primary.get("proposed_action"),
            }
            return protected
        return primary
