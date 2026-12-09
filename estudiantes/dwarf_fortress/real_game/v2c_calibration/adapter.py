"""Strict experimental adapter from measured DFHack fields to FinalHeuristicV2C.

This module never connects to DFHack. Missing real-game observations remain
missing and block a policy decision; unflagged item counts are not relabelled as
path-accessible stock. Unsupported actions are reported, never replaced by WAIT.
"""
from __future__ import annotations

from copy import deepcopy
import math

from strategies.heuristic.final_v2c import FinalHeuristicV2C, load_final_parameters


FOOD_TYPES = ("FOOD", "MEAT", "FISH", "EGG", "CHEESE", "PREPARED_FOOD")
INVENTORY_TYPES = FOOD_TYPES + ("PLANT", "SEEDS", "WOOD", "STONE")
V2C_ACTIONS = ("WAIT", "BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM", "GATHER_WOOD")
STAGES = ("empty", "planting", "growing", "ready", "harvesting")

ACTION_COMPATIBILITY = {
    "WAIT": {
        "status": "admitted",
        "real_semantics": "no order or designation",
        "completion_observable": True,
    },
    "BREW": {
        "status": "admitted_submission_only",
        "real_semantics": "manager work-order submission; completion not implied",
        "requires": "completed Still and observed production inputs",
    },
    "MAKE_BARREL": {
        "status": "admitted_submission_only",
        "real_semantics": "manager work-order submission; completion not implied",
        "requires": "completed Carpenter workshop and observed production inputs",
    },
    "GATHER_FOOD": {
        "status": "approximate_only",
        "real_semantics": "getplants designation with per-species limit, not completed gathering",
        "requires": "operator-approved site action configuration",
    },
    "GATHER_WOOD": {
        "status": "approximate_only",
        "real_semantics": "tree designation, not felled or hauled wood",
        "requires": "operator-approved site action configuration",
    },
    "EXPAND_FARM": {
        "status": "approximate_only",
        "real_semantics": "Quickfort blueprint designation, not completed farm capacity",
        "requires": "save-bound operator-approved blueprint and cursor",
    },
}


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) and value >= 0 else None


def _path(document: dict, *parts):
    value = document
    for part in parts:
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _require_number(document: dict, issues: list[dict], *parts) -> float | None:
    value = _number(_path(document, *parts))
    if value is None:
        issues.append({"field": ".".join(parts), "reason": "missing_verified_nonnegative_number"})
    return value


def measurement_from_portable(observation: dict, facilities: dict | None = None) -> dict:
    """Preserve a recorded portable observation without fabricating extended fields."""
    facilities = facilities or {}
    stock = _path(observation, "inventory", "by_type") or {}
    inventory = {}
    for kind, row in stock.items():
        if isinstance(row, dict):
            inventory[kind] = {
                "total": row.get("total_units"),
                "unflagged": row.get("unflagged_units"),
                "accessible": None,
                "accessibility_status": "unknown_not_measured",
            }
    population_ids = _path(observation, "population", "current_citizen_ids")
    storage = observation.get("storage", {}) if isinstance(observation.get("storage"), dict) else {}
    return {
        "schema": "real_v2c_measurement_v1",
        "source": observation.get("source", "real_dfhack_recorded"),
        "population": {
            "alive": len(population_ids) if isinstance(population_ids, list) else None,
            "ids": population_ids,
        },
        "inventory": inventory,
        "storage": {
            "drink_units_total": storage.get("drink_units_total"),
            "drink_units_accessible": storage.get("drink_units_accessible"),
            "barrels_total": storage.get("barrels_total"),
            "empty_unflagged_barrels": storage.get("empty_unflagged_barrels"),
            "empty_available": None,
            "containers": None,
        },
        "infrastructure": {
            "existing": None,
            "completed": {
                "STILL": facilities.get("still"),
                "CARPENTER": facilities.get("carpenter"),
                "FARM_TILES": facilities.get("farm_tiles"),
            },
            "pending": None,
        },
        "production": {
            "manager_orders": _path(observation, "production", "queued_orders"),
            "queued": None,
            "running": None,
            "jobs": None,
            "observation_complete": False,
        },
        "labor": None,
        "agriculture": None,
        "environment": None,
        "timing": None,
        "capabilities": {
            "WAIT": {"configured": True, "mode": "admitted"},
            "BREW": {"configured": bool(facilities.get("still")), "mode": "workorder_submission"},
            "MAKE_BARREL": {"configured": bool(facilities.get("carpenter")), "mode": "workorder_submission"},
            "GATHER_FOOD": {"configured": False, "mode": "approximate_designation"},
            "GATHER_WOOD": {"configured": False, "mode": "approximate_designation"},
            "EXPAND_FARM": {"configured": False, "mode": "approximate_designation"},
        },
    }


def adapt_measurement(measurement: dict) -> dict:
    """Create a full V2C observation only when every used value is explicit."""
    issues: list[dict] = []
    population = _require_number(measurement, issues, "population", "alive")

    inventory = measurement.get("inventory")
    if not isinstance(inventory, dict):
        issues.append({"field": "inventory", "reason": "missing_typed_inventory"})
        inventory = {}

    food_total = 0.0
    food_available = 0.0
    food_seen = False
    normalized_inventory = {}
    for kind in INVENTORY_TYPES:
        row = inventory.get(kind)
        if kind in FOOD_TYPES and row is None:
            continue
        if not isinstance(row, dict):
            if kind in ("PLANT", "SEEDS", "WOOD", "STONE"):
                issues.append({"field": f"inventory.{kind}", "reason": "missing_typed_stock"})
            continue
        total = _number(row.get("total"))
        accessible = _number(row.get("accessible"))
        if total is None:
            issues.append({"field": f"inventory.{kind}.total", "reason": "missing_observed_total"})
        if accessible is None:
            issues.append({
                "field": f"inventory.{kind}.accessible",
                "reason": "path_accessibility_not_measured",
            })
        if total is not None and accessible is not None and accessible > total:
            issues.append({"field": f"inventory.{kind}.accessible", "reason": "accessible_exceeds_total"})
        if total is not None and accessible is not None:
            normalized_inventory[kind] = {"total": total, "available": accessible}
            if kind in FOOD_TYPES:
                food_seen = True
                food_total += total
                food_available += accessible
    if not food_seen:
        issues.append({"field": "inventory.FOOD_TYPES", "reason": "no_measured_food_category"})
    else:
        normalized_inventory["FOOD"] = {"total": food_total, "available": food_available}

    drinks_total = _require_number(measurement, issues, "storage", "drink_units_total")
    drinks_accessible = _require_number(measurement, issues, "storage", "drink_units_accessible")
    barrels_total = _require_number(measurement, issues, "storage", "barrels_total")
    empty_available = _require_number(measurement, issues, "storage", "empty_available")
    containers = _path(measurement, "storage", "containers")
    if not isinstance(containers, list):
        issues.append({"field": "storage.containers", "reason": "container_access_and_reservation_not_measured"})

    completed = _path(measurement, "infrastructure", "completed")
    pending = _path(measurement, "infrastructure", "pending")
    if not isinstance(completed, dict):
        issues.append({"field": "infrastructure.completed", "reason": "workshop_completion_not_measured"})
        completed = {}
    if not isinstance(pending, dict):
        issues.append({"field": "infrastructure.pending", "reason": "pending_construction_not_measured"})
        pending = {}
    for kind in ("STILL", "CARPENTER", "FARM_TILES"):
        _require_number({"x": completed}, issues, "x", kind)

    labor = measurement.get("labor")
    if not isinstance(labor, dict):
        issues.append({"field": "labor", "reason": "worker_availability_not_measured"})
        labor = {}
    available_workers = _require_number({"x": labor}, issues, "x", "available_workers")
    working = _require_number({"x": labor}, issues, "x", "working")

    production = measurement.get("production")
    if not isinstance(production, dict):
        issues.append({"field": "production", "reason": "orders_and_jobs_not_measured"})
        production = {}
    if production.get("observation_complete") is not True:
        issues.append({"field": "production.observation_complete", "reason": "pending_suspended_completed_state_incomplete"})
    for field in ("queued", "running"):
        if not isinstance(production.get(field), dict):
            issues.append({"field": f"production.{field}", "reason": "missing_order_aggregate"})
    if not isinstance(production.get("jobs"), list):
        issues.append({"field": "production.jobs", "reason": "job_statuses_not_measured"})

    agriculture = measurement.get("agriculture")
    if not isinstance(agriculture, dict):
        issues.append({"field": "agriculture", "reason": "farm_state_not_measured"})
        agriculture = {}
    _require_number({"x": agriculture}, issues, "x", "tiles_total")
    _require_number({"x": agriculture}, issues, "x", "seeds_available")
    stages = agriculture.get("tiles_by_stage")
    if not isinstance(stages, dict):
        issues.append({"field": "agriculture.tiles_by_stage", "reason": "crop_stages_not_measured"})
        stages = {}
    for stage in STAGES:
        _require_number({"x": stages}, issues, "x", stage)

    environment = measurement.get("environment")
    if not isinstance(environment, dict):
        issues.append({"field": "environment", "reason": "simulator_environment_factors_unavailable"})
        environment = {}
    if environment.get("economy") not in ("abundant", "normal", "scarce"):
        issues.append({"field": "environment.economy", "reason": "no_verified_real_to_sim_mapping"})
    _require_number({"x": environment}, issues, "x", "soil_factor")
    _require_number({"x": environment}, issues, "x", "wood_factor")
    reserves = environment.get("natural_reserves")
    if not isinstance(reserves, dict):
        issues.append({"field": "environment.natural_reserves", "reason": "natural_reserves_not_measured"})
        reserves = {}
    for kind in ("wild_food", "trees"):
        _require_number({"x": reserves}, issues, "x", kind)

    timing = measurement.get("timing")
    if not isinstance(timing, dict):
        issues.append({"field": "timing", "reason": "real_production_times_not_calibrated"})
        timing = {}
    timing_fields = (
        "brew_days", "harvest_days", "harvest_yield_min", "harvest_yield_max",
        "crop_growth_days", "build_days", "max_farm_tiles", "max_pending_jobs",
    )
    for field in timing_fields:
        _require_number({"x": timing}, issues, "x", field)

    if issues:
        return {
            "status": "insufficient_observation",
            "observation": None,
            "policy_config": None,
            "issues": issues,
        }

    ids = _path(measurement, "population", "ids")
    all_population = ([{"id": value, "alive": True} for value in ids]
                      if isinstance(ids, list) else
                      [{"id": index, "alive": True} for index in range(int(population))])
    observation = {
        "schema_version": "real_v2c_experimental_v1",
        "source": measurement.get("source", "explicit_measurements"),
        "population": {"alive": population, "all": all_population},
        "inventory": normalized_inventory,
        "storage": {
            "drink_units_total": drinks_total,
            "drink_units_accessible": drinks_accessible,
            "total": barrels_total,
            "empty_available": empty_available,
            "containers": deepcopy(containers),
        },
        "infrastructure": {
            "completed": deepcopy(completed),
            "pending": deepcopy(pending),
        },
        "labor": {
            "available_workers": available_workers,
            "working": working,
        },
        "production": {
            "queued": deepcopy(production["queued"]),
            "running": deepcopy(production["running"]),
            "jobs": deepcopy(production["jobs"]),
        },
        "agriculture": {
            "tiles_total": agriculture["tiles_total"],
            "seeds_available": agriculture["seeds_available"],
            "tiles_by_stage": deepcopy(stages),
        },
        "environment": {
            "economy": environment["economy"],
            "difficulty": environment.get("difficulty"),
            "soil_factor": environment["soil_factor"],
            "wood_factor": environment["wood_factor"],
            "natural_reserves": deepcopy(reserves),
        },
        "_real_measurement_metadata": {
            "unflagged_is_not_accessible": True,
            "source_categories": sorted(inventory),
        },
    }
    policy_config = {key: timing[key] for key in timing_fields}
    return {"status": "compatible", "observation": observation,
            "policy_config": policy_config, "issues": []}


def assess_action(action: dict | None, measurement: dict) -> dict:
    if action is None:
        return {"status": "not_selected", "executable": False}
    kind = action.get("type")
    if kind not in ACTION_COMPATIBILITY:
        return {"status": "not_admitted", "executable": False,
                "reason": "action_not_in_real_interface", "selected_action": deepcopy(action)}
    if kind == "WAIT":
        return {**ACTION_COMPATIBILITY[kind], "executable": True,
                "selected_action": deepcopy(action)}
    capability = _path(measurement, "capabilities", kind)
    configured = isinstance(capability, dict) and capability.get("configured") is True
    if not configured:
        return {**ACTION_COMPATIBILITY[kind], "status": "not_admitted",
                "executable": False, "reason": "real_action_not_configured_or_workshop_incomplete",
                "selected_action": deepcopy(action)}
    base = ACTION_COMPATIBILITY[kind]
    if base["status"] == "approximate_only":
        return {**base, "executable": False,
                "reason": "designation_semantics_not_equivalent_to_simulator_action",
                "selected_action": deepcopy(action)}
    return {**base, "executable": True, "completed": False,
            "selected_action": deepcopy(action)}


def estimate_needs(measurement: dict) -> dict:
    """Report model-based reserve estimates with an explicit evidence basis."""
    parameters = load_final_parameters()
    base = parameters["base"]
    extended = parameters["extended"]
    population = _number(_path(measurement, "population", "alive"))
    if not population:
        return {"status": "unknown", "reason": "population_not_measured"}

    drinks_accessible = _number(_path(measurement, "storage", "drink_units_accessible"))
    drinks_total = _number(_path(measurement, "storage", "drink_units_total"))
    drinks = drinks_accessible if drinks_accessible is not None else drinks_total
    drink_basis = "accessible_measured" if drinks_accessible is not None else "visible_total_not_accessibility"
    drink_daily = population * base["drink_units_per_person_day"]
    hydration_days = drinks / drink_daily if drinks is not None and drink_daily else None

    inventory = measurement.get("inventory") if isinstance(measurement.get("inventory"), dict) else {}
    accessible_food = []
    visible_food = []
    all_access_known = True
    for kind in FOOD_TYPES + ("PLANT",):
        row = inventory.get(kind)
        if not isinstance(row, dict):
            continue
        total = _number(row.get("total"))
        accessible = _number(row.get("accessible"))
        if total is not None:
            visible_food.append(total)
        if accessible is None:
            all_access_known = False
        else:
            accessible_food.append(accessible)
    food = sum(accessible_food) if all_access_known else sum(visible_food) if visible_food else None
    food_basis = "accessible_measured" if all_access_known else "visible_total_not_accessibility"
    food_daily = population * extended["food_units_per_person_day"]
    food_days = food / food_daily if food is not None and food_daily else None
    return {
        "status": "estimated_from_fixed_policy_consumption",
        "hydration": {
            "reserve_days": hydration_days,
            "critical": hydration_days is not None and hydration_days < base["critical_reserve_days"],
            "basis": drink_basis,
        },
        "food": {
            "reserve_days": food_days,
            "critical": food_days is not None and food_days < extended["food_critical_reserve_days"],
            "basis": food_basis,
        },
        "warning": "Consumption rates are frozen simulator-policy parameters, not measured DF rates.",
    }


def evaluate_adapted(measurement: dict) -> dict:
    adapted = adapt_measurement(measurement)
    result = {
        "adapter_status": adapted["status"],
        "issues": adapted["issues"],
        "needs": estimate_needs(measurement),
        "action": None,
        "scores": None,
        "feasibility": {"status": "not_selected", "executable": False},
    }
    if adapted["status"] != "compatible":
        return result
    policy = FinalHeuristicV2C()
    policy.reset(adapted["observation"], adapted["policy_config"])
    result["scores"] = policy.score_actions(adapted["observation"])
    result["action"] = policy.act(adapted["observation"])
    result["feasibility"] = assess_action(result["action"], measurement)
    return result
