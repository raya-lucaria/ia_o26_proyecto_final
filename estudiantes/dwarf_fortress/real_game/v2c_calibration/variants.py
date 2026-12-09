"""Experimental partial and hybrid policies over explicitly measured real inputs."""
from __future__ import annotations

from copy import deepcopy
import json
import math
from pathlib import Path

from real_game.v2c_calibration.adapter import (
    FOOD_TYPES,
    adapt_measurement,
    assess_action,
    estimate_needs,
    evaluate_adapted,
)
from strategies.heuristic.final_v2c import FinalHeuristicV2C
from strategies.heuristic.policy import AdaptiveScorePolicy


ACTION_FAMILIES = ("BREW", "MAKE_BARREL", "GATHER_FOOD", "EXPAND_FARM", "GATHER_WOOD")


def _v1_policy() -> AdaptiveScorePolicy:
    parameter_file = Path(__file__).resolve().parents[2] / "strategies" / "heuristic" / "selected_parameters_v1.json"
    return AdaptiveScorePolicy(json.loads(parameter_file.read_text(encoding="utf-8")))


def _path(document: dict, *parts):
    value = document
    for part in parts:
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) and value >= 0 else None


def observation_contradictions(measurement: dict) -> list[dict]:
    contradictions = []
    inventory = measurement.get("inventory")
    if isinstance(inventory, dict):
        for kind, row in inventory.items():
            if not isinstance(row, dict):
                continue
            total = _number(row.get("total"))
            accessible = _number(row.get("accessible"))
            if total is not None and accessible is not None and accessible > total:
                contradictions.append({"field": f"inventory.{kind}", "reason": "accessible_exceeds_total"})
    barrels = _number(_path(measurement, "storage", "barrels_total"))
    empty = _number(_path(measurement, "storage", "empty_available"))
    if barrels is not None and empty is not None and empty > barrels:
        contradictions.append({"field": "storage.empty_available", "reason": "empty_exceeds_barrels"})
    existing = _path(measurement, "infrastructure", "existing")
    completed = _path(measurement, "infrastructure", "completed")
    if isinstance(existing, dict) and isinstance(completed, dict):
        for kind in ("STILL", "CARPENTER", "FARM_TILES"):
            left, right = _number(existing.get(kind)), _number(completed.get(kind))
            if left is not None and right is not None and right > left:
                contradictions.append({"field": f"infrastructure.completed.{kind}",
                                       "reason": "completed_exceeds_existing"})
    return contradictions


def _known(measurement: dict, *paths: tuple[str, ...]) -> tuple[bool, list[str]]:
    missing = []
    for parts in paths:
        value = _path(measurement, *parts)
        if _number(value) is None:
            missing.append(".".join(parts))
    return not missing, missing


def _food_access_known(measurement: dict) -> tuple[bool, list[str]]:
    inventory = measurement.get("inventory")
    if not isinstance(inventory, dict):
        return False, ["inventory"]
    seen = False
    missing = []
    for kind in FOOD_TYPES:
        row = inventory.get(kind)
        if row is None:
            continue
        seen = True
        if not isinstance(row, dict) or _number(row.get("accessible")) is None:
            missing.append(f"inventory.{kind}.accessible")
    if not seen:
        missing.append("inventory.FOOD_TYPES")
    return not missing, missing


def _production_known(measurement: dict) -> tuple[bool, list[str]]:
    production = measurement.get("production")
    missing = []
    if not isinstance(production, dict):
        return False, ["production"]
    if production.get("observation_complete") is not True:
        missing.append("production.observation_complete")
    for field, typ in (("queued", dict), ("running", dict), ("jobs", list)):
        if not isinstance(production.get(field), typ):
            missing.append(f"production.{field}")
    return not missing, missing


def pending_order(measurement: dict, kind: str) -> bool | None:
    complete, _ = _production_known(measurement)
    if not complete:
        return None
    production = measurement["production"]
    if _number(production["queued"].get(kind)) not in (None, 0):
        return True
    if _number(production["running"].get(kind)) not in (None, 0):
        return True
    return any(
        isinstance(row, dict) and row.get("kind") == kind
        and row.get("status") in {
            "queued", "running", "waiting_worker", "suspended", "blocked",
        }
        for row in production["jobs"]
    )


def partial_full_observation(measurement: dict) -> dict:
    """Preserve known values; placeholders only keep unrelated code paths inert."""
    inventory = {}
    source_inventory = measurement.get("inventory")
    if isinstance(source_inventory, dict):
        food_total = food_available = 0.0
        food_seen = food_complete = False
        for kind, row in source_inventory.items():
            if not isinstance(row, dict):
                continue
            total, available = _number(row.get("total")), _number(row.get("accessible"))
            inventory[kind] = {"total": total, "available": available}
            if kind in FOOD_TYPES:
                food_seen = True
                if total is None or available is None:
                    food_complete = False
                elif not food_complete and food_total == 0 and food_available == 0:
                    food_complete = True
                if total is not None:
                    food_total += total
                if available is not None:
                    food_available += available
        if food_seen and _food_access_known(measurement)[0]:
            inventory["FOOD"] = {"total": food_total, "available": food_available}
    population = measurement.get("population") if isinstance(measurement.get("population"), dict) else {}
    alive = _number(population.get("alive"))
    ids = population.get("ids")
    all_rows = ([{"id": value, "alive": True} for value in ids]
                if isinstance(ids, list) else [])
    storage = measurement.get("storage") if isinstance(measurement.get("storage"), dict) else {}
    infrastructure = (measurement.get("infrastructure")
                      if isinstance(measurement.get("infrastructure"), dict) else {})
    production = measurement.get("production") if isinstance(measurement.get("production"), dict) else {}
    agriculture = measurement.get("agriculture") if isinstance(measurement.get("agriculture"), dict) else {}
    environment = measurement.get("environment") if isinstance(measurement.get("environment"), dict) else {}
    labor = measurement.get("labor") if isinstance(measurement.get("labor"), dict) else {}
    return {
        "schema_version": "real_v2c_partial_v1",
        "source": measurement.get("source", "partial_measurement"),
        "population": {"alive": alive, "all": all_rows},
        "inventory": inventory,
        "storage": {
            "drink_units_total": _number(storage.get("drink_units_total")),
            "drink_units_accessible": _number(storage.get("drink_units_accessible")),
            "total": _number(storage.get("barrels_total")),
            "empty_available": _number(storage.get("empty_available")),
            "containers": deepcopy(storage.get("containers")) if isinstance(storage.get("containers"), list) else [],
        },
        "infrastructure": {
            "completed": deepcopy(infrastructure.get("completed")) if isinstance(infrastructure.get("completed"), dict) else {},
            "pending": deepcopy(infrastructure.get("pending")) if isinstance(infrastructure.get("pending"), dict) else {},
        },
        "labor": deepcopy(labor),
        "production": {
            "queued": deepcopy(production.get("queued")) if isinstance(production.get("queued"), dict) else {},
            "running": deepcopy(production.get("running")) if isinstance(production.get("running"), dict) else {},
            "jobs": deepcopy(production.get("jobs")) if isinstance(production.get("jobs"), list) else [],
        },
        "agriculture": {
            "tiles_total": _number(agriculture.get("tiles_total")),
            "seeds_available": _number(agriculture.get("seeds_available")),
            "tiles_by_stage": deepcopy(agriculture.get("tiles_by_stage")) if isinstance(agriculture.get("tiles_by_stage"), dict) else {},
        },
        "environment": {
            "economy": environment.get("economy"),
            "difficulty": environment.get("difficulty"),
            "soil_factor": _number(environment.get("soil_factor")),
            "wood_factor": _number(environment.get("wood_factor")),
            "natural_reserves": deepcopy(environment.get("natural_reserves")) if isinstance(environment.get("natural_reserves"), dict) else {},
        },
    }


def portable_from_measurement(measurement: dict) -> tuple[dict | None, list[str]]:
    population = measurement.get("population") if isinstance(measurement.get("population"), dict) else {}
    ids = population.get("ids")
    alive = _number(population.get("alive"))
    missing = []
    if not isinstance(ids, list):
        if alive is None:
            missing.append("population.ids_or_alive")
            ids = None
        else:
            ids = list(range(int(alive)))
    storage = measurement.get("storage") if isinstance(measurement.get("storage"), dict) else {}
    drinks = _number(storage.get("drink_units_total"))
    barrels = _number(storage.get("barrels_total"))
    empty = _number(storage.get("empty_unflagged_barrels"))
    if drinks is None:
        missing.append("storage.drink_units_total")
    if barrels is None:
        missing.append("storage.barrels_total")
    if empty is None:
        missing.append("storage.empty_unflagged_barrels")
    inventory = measurement.get("inventory") if isinstance(measurement.get("inventory"), dict) else {}
    by_type = {}
    for kind, row in inventory.items():
        if not isinstance(row, dict):
            continue
        total = _number(row.get("total"))
        unflagged = _number(row.get("unflagged"))
        if total is not None and unflagged is not None:
            by_type[kind] = {"total_units": total, "unflagged_units": unflagged}
    for kind in ("PLANT", "WOOD"):
        if kind not in by_type:
            missing.append(f"inventory.{kind}.unflagged")
    completed = _path(measurement, "infrastructure", "completed") or {}
    capabilities = measurement.get("capabilities") if isinstance(measurement.get("capabilities"), dict) else {}
    supported = {
        "WAIT": True,
        "BREW": bool(_number(completed.get("STILL"))) and bool(_path(capabilities, "BREW", "configured")),
        "MAKE_BARREL": bool(_number(completed.get("CARPENTER"))) and bool(_path(capabilities, "MAKE_BARREL", "configured")),
    }
    if missing:
        return None, missing
    return {
        "schema_version": 1,
        "source": "explicit_v1_fallback_using_unflagged_not_accessible",
        "population": {"current_citizen_ids": ids},
        "inventory": {"by_type": by_type, "accessible_units": None},
        "storage": {
            "drink_units_total": drinks,
            "barrels_total": barrels,
            "empty_unflagged_barrels": empty,
            "drink_units_accessible": None,
        },
        "production": {"queued_orders": _path(measurement, "production", "manager_orders")},
        "supported_actions": supported,
        "unavailable": ["path_accessibility", "extended_v2c_fields"],
    }, []


def _requirements(measurement: dict, family: str) -> list[str]:
    common, missing = _known(measurement, ("population", "alive"))
    _ = common
    production_ok, production_missing = _production_known(measurement)
    if family != "MAKE_BARREL" or not production_ok:
        missing.extend(production_missing)
    if family in ("BREW", "GATHER_FOOD", "EXPAND_FARM"):
        food_ok, food_missing = _food_access_known(measurement)
        if not food_ok:
            missing.extend(food_missing)
    paths = {
        "BREW": (
            ("inventory", "PLANT", "accessible"),
            ("storage", "drink_units_accessible"), ("storage", "empty_available"),
            ("infrastructure", "completed", "STILL"),
            ("labor", "available_workers"), ("labor", "working"),
            ("agriculture", "tiles_total"), ("agriculture", "seeds_available"),
            ("environment", "soil_factor"),
        ),
        "MAKE_BARREL": (
            ("inventory", "PLANT", "accessible"), ("inventory", "WOOD", "accessible"),
            ("storage", "drink_units_total"), ("storage", "barrels_total"),
            ("storage", "empty_available"), ("infrastructure", "completed", "CARPENTER"),
        ),
        "GATHER_FOOD": (
            ("inventory", "PLANT", "accessible"),
            ("labor", "available_workers"), ("labor", "working"),
            ("environment", "soil_factor"), ("environment", "natural_reserves", "wild_food"),
            ("agriculture", "tiles_total"), ("agriculture", "seeds_available"),
        ),
        "EXPAND_FARM": (
            ("inventory", "PLANT", "accessible"),
            ("labor", "available_workers"), ("labor", "working"),
            ("environment", "soil_factor"),
            ("agriculture", "tiles_total"), ("agriculture", "seeds_available"),
        ),
        "GATHER_WOOD": (
            ("inventory", "PLANT", "accessible"), ("inventory", "WOOD", "accessible"),
            ("storage", "drink_units_total"), ("storage", "empty_available"),
            ("labor", "available_workers"), ("labor", "working"),
            ("environment", "wood_factor"), ("environment", "natural_reserves", "trees"),
        ),
    }[family]
    _, path_missing = _known(measurement, *paths)
    missing.extend(path_missing)
    if family in ("BREW", "GATHER_FOOD", "EXPAND_FARM"):
        stages = _path(measurement, "agriculture", "tiles_by_stage")
        if not isinstance(stages, dict) or any(_number(stages.get(name)) is None
                                               for name in ("empty", "planting", "growing", "ready", "harvesting")):
            missing.append("agriculture.tiles_by_stage")
        economy = _path(measurement, "environment", "economy")
        if economy not in ("abundant", "normal", "scarce"):
            missing.append("environment.economy")
    timing_needed = {
        "BREW": ("brew_days", "harvest_days", "harvest_yield_min", "harvest_yield_max"),
        "GATHER_FOOD": ("harvest_yield_min", "harvest_yield_max"),
        "EXPAND_FARM": ("harvest_yield_min", "harvest_yield_max", "crop_growth_days", "build_days", "max_farm_tiles"),
    }.get(family, ())
    for field in timing_needed:
        if _number(_path(measurement, "timing", field)) is None:
            missing.append(f"timing.{field}")
    if family == "BREW" and not isinstance(_path(measurement, "storage", "containers"), list):
        missing.append("storage.containers")
    capability = _path(measurement, "capabilities", family, "configured")
    if capability is not True:
        missing.append(f"capabilities.{family}.configured")
    return sorted(set(missing))


def _timing(measurement: dict) -> dict:
    timing = measurement.get("timing") if isinstance(measurement.get("timing"), dict) else {}
    return {key: value for key, value in timing.items() if _number(value) is not None}


class V2CPartial:
    name = "v2c_partial"

    def decide(self, measurement: dict) -> dict:
        contradictions = observation_contradictions(measurement)
        needs = estimate_needs(measurement)
        if contradictions:
            return self._result("contradictory_observation", None, None, {}, {},
                                contradictions, needs)
        observation = partial_full_observation(measurement)
        policy = FinalHeuristicV2C()
        policy.reset(observation, _timing(measurement))
        scores = {"WAIT": {"urgency": 0.0, "future_benefit": 0.0,
                           "resource_cost": 0.0, "overproduction": 0.0,
                           "score": policy.parameters.wait_bias}}
        excluded = {}
        complete = {}
        for family in ACTION_FAMILIES:
            missing = _requirements(measurement, family)
            if missing:
                excluded[family] = missing
                complete[family] = False
                continue
            complete[family] = True
            if family in ("BREW", "MAKE_BARREL") and pending_order(measurement, family):
                excluded[family] = [f"observed_pending_{family.lower()}_order"]
                continue
            if family == "BREW":
                scores.update(policy._partial_brew_scores(observation))
            elif family == "MAKE_BARREL":
                portable, _ = portable_from_measurement(measurement)
                base = AdaptiveScorePolicy(policy.parameters)
                scores.update({key: value for key, value in base.score_actions(portable).items()
                               if key.startswith("MAKE_BARREL_")})
            elif family in ("GATHER_FOOD", "EXPAND_FARM"):
                food = policy._food_features(observation)
                if food is None:
                    excluded[family] = ["food_components_not_computable"]
                elif family == "GATHER_FOOD":
                    scores.update(policy._gather_food_scores(observation, food))
                else:
                    scores.update(policy._farm_scores(observation, food))
            elif family == "GATHER_WOOD":
                scores.update(policy._wood_scores(observation))
        order = policy.VARIANT_ACTIONS[policy.variant]
        winner = max((name for name in order if name in scores),
                     key=lambda name: (scores[name]["score"], -order.index(name)))
        action = {"type": "WAIT"} if winner == "WAIT" else {
            "type": winner.rsplit("_", 1)[0], "quantity": int(winner.rsplit("_", 1)[1])}
        critical = any((needs.get(kind) or {}).get("critical") is True
                       for kind in ("hydration", "food"))
        if action["type"] == "WAIT" and excluded:
            status = "insufficient_information" if critical or not all(complete.values()) else "deliberate_wait"
            if status == "insufficient_information":
                action = None
        else:
            status = "partial_decision"
        feasibility = assess_action(action, measurement)
        if action is not None and feasibility.get("status") == "not_admitted":
            status = "action_incompatible"
            proposed = action
            action = None
        else:
            proposed = None
        result = self._result(status, action, "v2c_partial", scores, excluded,
                              contradictions, needs, feasibility)
        if proposed is not None:
            result["proposed_action"] = proposed
        return result

    @staticmethod
    def _result(status, action, source, scores, excluded, contradictions, needs,
                feasibility=None):
        return {
            "variant": "v2c_partial", "decision_status": status,
            "decision_source": source, "action": action, "scores": scores,
            "excluded_actions": excluded,
            "available_score_scope": "only complete four-component scores; excluded families are not ranked",
            "global_optimality_claimed": False,
            "contradictions": contradictions, "needs": needs,
            "feasibility": feasibility or {"status": "not_selected", "executable": False},
        }


class V2CHybrid:
    name = "v2c_hybrid"

    def decide(self, measurement: dict) -> dict:
        contradictions = observation_contradictions(measurement)
        needs = estimate_needs(measurement)
        if contradictions:
            return {"variant": self.name, "decision_status": "contradictory_observation",
                    "decision_source": None, "action": None, "excluded_actions": {},
                    "contradictions": contradictions, "needs": needs,
                    "feasibility": {"status": "not_selected", "executable": False}}
        strict = evaluate_adapted(measurement)
        if strict["adapter_status"] == "compatible":
            return {"variant": self.name, "decision_status": "v2c_strict_decision",
                    "decision_source": "v2c_strict", "action": strict["action"],
                    "excluded_actions": {}, "strict_issues": [], "contradictions": [],
                    "needs": strict["needs"], "feasibility": strict["feasibility"]}
        portable, missing = portable_from_measurement(measurement)
        if portable is None:
            return {"variant": self.name, "decision_status": "insufficient_information",
                    "decision_source": None, "action": None,
                    "excluded_actions": {"V1_FALLBACK": missing},
                    "strict_issues": strict["issues"], "contradictions": [],
                    "needs": needs,
                    "feasibility": {"status": "not_selected", "executable": False}}
        policy = _v1_policy()
        policy.reset(portable, {"decision_days": 1})
        action = policy.act(portable)
        return {"variant": self.name, "decision_status": "v1_fallback_decision",
                "decision_source": "v1_fallback_explicit", "action": action,
                "fallback_semantics": "portable unflagged counts; accessibility remains unknown",
                "excluded_actions": {"V2C_STRICT": [row["field"] for row in strict["issues"]]},
                "strict_issues": strict["issues"], "contradictions": [],
                "needs": needs, "feasibility": assess_action(action, measurement)}


class V2CHybridProtected:
    name = "v2c_hybrid_protected"

    def decide(self, measurement: dict) -> dict:
        contradictions = observation_contradictions(measurement)
        needs = estimate_needs(measurement)
        if contradictions:
            return self._blocked("contradictory_observation", None, contradictions,
                                 needs, {}, None)
        strict = evaluate_adapted(measurement)
        if strict["adapter_status"] == "compatible":
            return self._protect(strict["action"], "v2c_strict", measurement,
                                 needs, {}, strict["issues"])
        partial = V2CPartial().decide(measurement)
        if partial["action"] is not None and partial["action"].get("type") != "WAIT":
            protected = self._protect(partial["action"], "v2c_partial", measurement,
                                      needs, partial["excluded_actions"], strict["issues"])
            if protected["decision_status"] == "protected_action":
                return protected
        portable, missing = portable_from_measurement(measurement)
        if portable is None:
            return self._blocked("insufficient_information", None, [], needs,
                                 {"V1_FALLBACK": missing, **partial["excluded_actions"]},
                                 strict["issues"])
        policy = _v1_policy()
        policy.reset(portable, {"decision_days": 1})
        fallback = policy.act(portable)
        return self._protect(fallback, "v1_fallback_protected", measurement,
                             needs, partial["excluded_actions"], strict["issues"])

    def _protect(self, action, source, measurement, needs, excluded, strict_issues):
        feasibility = assess_action(action, measurement)
        kind = action.get("type") if isinstance(action, dict) else None
        if kind in ("BREW", "MAKE_BARREL"):
            if pending_order(measurement, kind) is not False:
                return self._blocked("external_intervention_required", action, [], needs,
                                     {**excluded, kind: ["pending_or_unknown_order"]}, strict_issues,
                                     feasibility)
            resource = "PLANT" if kind == "BREW" else "WOOD"
            available = _number(_path(measurement, "inventory", resource, "accessible"))
            if available is None or available < action.get("quantity", 1):
                return self._blocked("insufficient_information", action, [], needs,
                                     {**excluded, kind: [f"inventory.{resource}.accessible"]},
                                     strict_issues, feasibility)
            if kind == "BREW" and not (_number(_path(measurement, "storage", "empty_available")) or 0) >= 1:
                return self._blocked("external_intervention_required", action, [], needs,
                                     {**excluded, kind: ["no_verified_empty_container"]},
                                     strict_issues, feasibility)
            if kind == "BREW" and not isinstance(_path(measurement, "storage", "containers"), list):
                return self._blocked("insufficient_information", action, [], needs,
                                     {**excluded, kind: ["container_reservation_state_unknown"]},
                                     strict_issues, feasibility)
        if feasibility.get("status") in ("not_admitted", "approximate_only") or feasibility.get("executable") is False:
            return self._blocked("action_incompatible", action, [], needs, excluded,
                                 strict_issues, feasibility)
        if kind == "WAIT":
            critical = any((needs.get(key) or {}).get("critical") is True
                           for key in ("hydration", "food"))
            bases_known = all((needs.get(key) or {}).get("basis") == "accessible_measured"
                              for key in ("hydration", "food"))
            blocked = any(pending_order(measurement, kind2) is True
                          for kind2 in ("BREW", "MAKE_BARREL"))
            incomplete = ((_number(_path(measurement, "infrastructure", "existing", "STILL")) or 0) >
                          (_number(_path(measurement, "infrastructure", "completed", "STILL")) or 0))
            if critical and (blocked or incomplete):
                return self._blocked("external_intervention_required", action, [], needs,
                                     excluded, strict_issues, feasibility)
            if not bases_known:
                return self._blocked("insufficient_information", None, [], needs,
                                     excluded, strict_issues, feasibility)
            status = "deliberate_wait"
        else:
            status = "protected_action"
        return {"variant": self.name, "decision_status": status,
                "decision_source": source, "action": action,
                "excluded_actions": excluded, "strict_issues": strict_issues,
                "contradictions": [], "needs": needs, "feasibility": feasibility,
                "execution_authorized": feasibility.get("executable") is True}

    def _blocked(self, status, proposed, contradictions, needs, excluded,
                 strict_issues, feasibility=None):
        return {"variant": self.name, "decision_status": status,
                "decision_source": None, "action": None,
                "proposed_action": proposed, "excluded_actions": excluded,
                "strict_issues": strict_issues or [],
                "contradictions": contradictions, "needs": needs,
                "feasibility": feasibility or {"status": "not_selected", "executable": False},
                "execution_authorized": False}
