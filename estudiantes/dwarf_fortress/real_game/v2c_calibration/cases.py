"""Recorded and explicitly synthetic cases for offline V2C calibration."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

from real_game.v2c_calibration.adapter import adapt_measurement, measurement_from_portable


HERE = Path(__file__).resolve().parent
RECORDED_FIXTURE = HERE / "fixtures" / "alondra_region3_readonly.json"


def _base_measurement() -> dict:
    return {
        "schema": "real_v2c_measurement_v1",
        "source": "synthetic_control_from_recorded_inventory_shape",
        "population": {"alive": 7, "ids": [80, 81, 82, 83, 84, 85, 86]},
        "inventory": {
            "MEAT": {"total": 15, "unflagged": 15, "accessible": 15},
            "FISH": {"total": 15, "unflagged": 15, "accessible": 15},
            "PLANT": {"total": 30, "unflagged": 30, "accessible": 30},
            "SEEDS": {"total": 30, "unflagged": 30, "accessible": 30},
            "WOOD": {"total": 3, "unflagged": 3, "accessible": 3},
            "STONE": {"total": 2, "unflagged": 2, "accessible": 2},
        },
        "storage": {
            "drink_units_total": 60,
            "drink_units_accessible": 60,
            "barrels_total": 15,
            "empty_unflagged_barrels": 1,
            "empty_available": 1,
            "containers": [],
        },
        "infrastructure": {
            "existing": {"STILL": 1, "CARPENTER": 1, "FARM_TILES": 6},
            "completed": {"STILL": 1, "CARPENTER": 1, "FARM_TILES": 6},
            "pending": {"FARM": 0, "STILL": 0, "CARPENTER": 0},
        },
        "labor": {"available_workers": 7, "working": 0},
        "production": {
            "manager_orders": [],
            "queued": {},
            "running": {},
            "jobs": [],
            "observation_complete": True,
        },
        "agriculture": {
            "tiles_total": 6,
            "seeds_available": 30,
            "tiles_by_stage": {
                "empty": 0, "planting": 0, "growing": 6,
                "ready": 0, "harvesting": 0,
            },
        },
        "environment": {
            "economy": "normal",
            "difficulty": "normal",
            "soil_factor": 1,
            "wood_factor": 1,
            "natural_reserves": {"wild_food": 12, "trees": 5},
        },
        "timing": {
            "brew_days": 2,
            "harvest_days": 1,
            "harvest_yield_min": 1,
            "harvest_yield_max": 6,
            "crop_growth_days": 24,
            "build_days": 4,
            "max_farm_tiles": 120,
            "max_pending_jobs": 120,
        },
        "capabilities": {
            "WAIT": {"configured": True, "mode": "admitted"},
            "BREW": {"configured": True, "mode": "workorder_submission"},
            "MAKE_BARREL": {"configured": True, "mode": "workorder_submission"},
            "GATHER_FOOD": {"configured": False, "mode": "approximate_designation"},
            "GATHER_WOOD": {"configured": False, "mode": "approximate_designation"},
            "EXPAND_FARM": {"configured": False, "mode": "approximate_designation"},
        },
    }


def _synthetic_case(case_id: str, title: str, update) -> dict:
    measurement = _base_measurement()
    update(measurement)
    adapted = adapt_measurement(measurement)
    if adapted["status"] != "compatible":
        raise AssertionError(f"invalid synthetic case {case_id}: {adapted['issues']}")
    return {
        "case_id": case_id,
        "title": title,
        "classification": "synthetic_control",
        "provenance": {
            "basis": "controlled mutation of the recorded Hermy inventory shape",
            "not_real_snapshot": True,
        },
        "measurement": measurement,
        "direct_full_observation": deepcopy(adapted["observation"]),
        "policy_config": deepcopy(adapted["policy_config"]),
    }


def _set_accessible(measurement: dict, kind: str, value: int) -> None:
    measurement["inventory"][kind]["accessible"] = value


def load_cases() -> list[dict]:
    trial = json.loads(RECORDED_FIXTURE.read_text(encoding="utf-8"))
    entry = trial["results"][0]
    recorded_measurement = measurement_from_portable(
        entry["observation"], entry.get("before_facilities")
    )
    recorded = {
        "case_id": "real_alondra_region3_readonly",
        "title": "Estado real registrado por Alondra, solo lectura",
        "classification": "real_recorded",
        "provenance": {
            "file": "heuristic_readonly_20261207_final.json",
            "source_commit": "ca633717",
            "save": trial.get("save"),
            "time": entry.get("time"),
            "verified_real_survival": False,
        },
        "measurement": recorded_measurement,
        "portable_observation": deepcopy(entry["observation"]),
        "direct_full_observation": None,
        "policy_config": None,
    }

    def scarce_food(m):
        m["inventory"]["MEAT"].update(total=1, unflagged=1, accessible=1)
        m["inventory"]["FISH"].update(total=0, unflagged=0, accessible=0)
        m["inventory"]["PLANT"].update(total=1, unflagged=1, accessible=1)
        m["agriculture"]["tiles_by_stage"].update(growing=0, ready=0, harvesting=0)

    def scarce_drinks(m):
        m["storage"].update(drink_units_total=2, drink_units_accessible=2)
        m["inventory"]["PLANT"].update(total=10, unflagged=10, accessible=10)

    def container_shortage(m):
        m["storage"].update(
            drink_units_total=2, drink_units_accessible=2,
            empty_unflagged_barrels=0, empty_available=0, containers=[],
        )
        m["inventory"]["PLANT"].update(total=10, unflagged=10, accessible=10)

    def inaccessible(m):
        for kind in m["inventory"]:
            _set_accessible(m, kind, 0)
        m["storage"].update(drink_units_accessible=0, empty_available=0)
        m["environment"]["natural_reserves"].update(wild_food=0, trees=0)

    def incomplete_workshops(m):
        m["storage"].update(drink_units_total=2, drink_units_accessible=2)
        m["inventory"]["PLANT"].update(total=10, unflagged=10, accessible=10)
        m["infrastructure"]["completed"].update(STILL=0, CARPENTER=0)
        m["infrastructure"]["pending"].update(STILL=1, CARPENTER=1)
        m["capabilities"]["BREW"]["configured"] = False
        m["capabilities"]["MAKE_BARREL"]["configured"] = False
        m["environment"]["natural_reserves"].update(wild_food=0, trees=0)

    def blocked_order(m):
        m["storage"].update(drink_units_total=2, drink_units_accessible=2)
        m["inventory"]["PLANT"].update(total=10, unflagged=10, accessible=10)
        m["production"]["queued"] = {"BREW": 1}
        m["production"]["jobs"] = [
            {"kind": "BREW", "status": "suspended", "blocker": "material_or_worker_unknown"}
        ]

    cases = [
        recorded,
        _synthetic_case("synthetic_scarce_food", "Escasez alimentaria controlada", scarce_food),
        _synthetic_case("synthetic_scarce_drinks", "Escasez de bebidas controlada", scarce_drinks),
        _synthetic_case("synthetic_container_shortage", "Falta de contenedores controlada", container_shortage),
        _synthetic_case("synthetic_inaccessible_resources", "Recursos observados pero inaccesibles", inaccessible),
        _synthetic_case("synthetic_incomplete_workshops", "Talleres existentes pero incompletos", incomplete_workshops),
        _synthetic_case("synthetic_blocked_pending_order", "Orden pendiente y bloqueada", blocked_order),
    ]
    if len({case["case_id"] for case in cases}) != len(cases):
        raise AssertionError("duplicate case identifier")
    return cases


def portable_for_case(case: dict) -> dict:
    if case.get("portable_observation") is not None:
        return deepcopy(case["portable_observation"])
    full = case["direct_full_observation"]
    measurement = case["measurement"]
    inventory = {
        kind: {"total_units": row.get("total"), "unflagged_units": row.get("available")}
        for kind, row in full["inventory"].items() if isinstance(row, dict)
    }
    completed = full["infrastructure"]["completed"]
    capabilities = measurement["capabilities"]
    return {
        "schema_version": 1,
        "source": "synthetic_control_portable_projection",
        "population": {
            "current_citizen_ids": [row["id"] for row in full["population"]["all"]]
        },
        "inventory": {"by_type": inventory, "accessible_units": None},
        "storage": {
            "drink_units_total": full["storage"]["drink_units_total"],
            "barrels_total": full["storage"]["total"],
            "empty_unflagged_barrels": full["storage"]["empty_available"],
            "drink_units_accessible": full["storage"]["drink_units_accessible"],
        },
        "production": {"queued_orders": measurement["production"]["manager_orders"]},
        "infrastructure": {"workshops": completed},
        "supported_actions": {
            "WAIT": True,
            "BREW": capabilities["BREW"]["configured"] is True and completed["STILL"] > 0,
            "MAKE_BARREL": capabilities["MAKE_BARREL"]["configured"] is True and completed["CARPENTER"] > 0,
        },
        "unavailable": ["path_accessibility_in_portable_contract"],
    }
