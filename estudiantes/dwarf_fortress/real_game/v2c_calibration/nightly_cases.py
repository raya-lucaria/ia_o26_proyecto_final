"""Frozen, deterministic offline cases for the final transfer experiment.

Synthetic cases are measurements, not simulated DF transitions.  The split is
assigned before evaluation and exact measurement fingerprints must be disjoint.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json

from real_game.v2c_calibration.adapter import adapt_measurement
from real_game.v2c_calibration.cases import _base_measurement, load_cases


SPLITS = ("development", "validation", "reserved")
FINAL_SIMULATOR_SEEDS = tuple(range(4901, 4911))


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def measurement_fingerprint(measurement: dict) -> str:
    return hashlib.sha256(_canonical(measurement).encode("utf-8")).hexdigest()


def _case(case_id: str, split: str, title: str, mutate, *, critical=False,
          justified_wait=False, intervention=False, sequence=None) -> dict:
    measurement = _base_measurement()
    mutate(measurement)
    adapted = adapt_measurement(measurement)
    return {
        "case_id": case_id,
        "split": split,
        "title": title,
        "classification": "synthetic_perturbation",
        "provenance": {
            "basis": "deterministic controlled perturbation of the recorded inventory schema",
            "not_real_snapshot": True,
            "not_a_game_transition": True,
            "simulator_seed": None,
        },
        "measurement": measurement,
        "direct_full_observation": deepcopy(adapted.get("observation")),
        "policy_config": deepcopy(adapted.get("policy_config")),
        "expectation": {
            "critical_need": bool(critical),
            "justified_wait_allowed": bool(justified_wait),
            "external_intervention_expected": bool(intervention),
        },
        "sequence": deepcopy(sequence),
    }


def _critical_drinks(m, value=2):
    m["storage"].update(drink_units_total=value, drink_units_accessible=value)
    m["inventory"]["PLANT"].update(total=10, unflagged=10, accessible=10)


def _critical_food(m, value=1):
    m["inventory"]["MEAT"].update(total=value, unflagged=value, accessible=value)
    m["inventory"]["FISH"].update(total=0, unflagged=0, accessible=0)
    m["inventory"]["PLANT"].update(total=value, unflagged=value, accessible=value)
    m["agriculture"]["tiles_by_stage"].update(growing=0, ready=0, harvesting=0)


def _combined(m, food=1, drinks=2):
    _critical_food(m, food)
    m["storage"].update(drink_units_total=drinks, drink_units_accessible=drinks)


def _pending(m, kind, status="queued"):
    m["production"]["queued"] = {kind: 1}
    m["production"]["jobs"] = [{"kind": kind, "status": status, "blocker": None}]


def _missing(m, *path):
    node = m
    for part in path[:-1]:
        node = node[part]
    node[path[-1]] = None


def _legacy_development_cases() -> list[dict]:
    cases = []
    for original in load_cases():
        case = deepcopy(original)
        case["split"] = "development"
        case["sequence"] = None
        cid = case["case_id"]
        critical = cid in {
            "synthetic_scarce_food", "synthetic_scarce_drinks",
            "synthetic_container_shortage", "synthetic_incomplete_workshops",
            "synthetic_blocked_pending_order",
        }
        case["expectation"] = {
            "critical_need": critical,
            "justified_wait_allowed": cid in {
                "real_alondra_region3_readonly", "synthetic_inaccessible_resources",
                "synthetic_blocked_pending_order",
            },
            "external_intervention_expected": cid in {
                "synthetic_incomplete_workshops", "synthetic_blocked_pending_order",
            },
        }
        cases.append(case)
    return cases


def load_nightly_cases() -> list[dict]:
    cases = _legacy_development_cases()

    # Development: establishes mechanisms and selection criteria.
    cases.extend([
        _case("dev_combined_brewable", "development", "Escasez combinada con BREW verificable",
              lambda m: _combined(m, 2, 1), critical=True),
        _case("dev_accessibility_unknown", "development", "Totales visibles con accesibilidad desconocida",
              lambda m: [_missing(m, "inventory", k, "accessible") for k in ("MEAT", "FISH", "PLANT")],
              critical=False),
        _case("dev_redundant_brew", "development", "BREW ya pendiente con hidratación crítica",
              lambda m: (_critical_drinks(m, 1), _pending(m, "BREW")), critical=True,
              justified_wait=True, intervention=True),
        _case("dev_suspended_barrel", "development", "Barril pendiente suspendido",
              lambda m: (_critical_drinks(m, 1), m["storage"].update(empty_available=0,
                  empty_unflagged_barrels=0), _pending(m, "MAKE_BARREL", "suspended")),
              critical=True, justified_wait=True, intervention=True),
        _case("dev_incomplete_still", "development", "Still existente pero sin terminar",
              lambda m: (_critical_drinks(m, 1), m["infrastructure"]["completed"].update(STILL=0),
                  m["infrastructure"]["pending"].update(STILL=1),
                  m["capabilities"]["BREW"].update(configured=False)),
              critical=True, intervention=True),
        _case("dev_contradictory_stock", "development", "Accesible mayor que total",
              lambda m: m["inventory"]["PLANT"].update(total=2, accessible=6), intervention=True),
        _case("dev_missing_production", "development", "Estado de órdenes incompleto",
              lambda m: (_critical_drinks(m, 1), m["production"].update(
                  queued=None, running=None, jobs=None, observation_complete=False)), critical=True),
        _case("dev_zero_workers", "development", "Necesidad crítica sin trabajadores observados",
              lambda m: (_combined(m, 1, 1), m["labor"].update(available_workers=0, working=0)),
              critical=True, intervention=True),
    ])

    for index, (drinks, pending, status) in enumerate(((1, False, None), (2, True, "queued"), (35, False, None))):
        def mutate(m, drinks=drinks, pending=pending, status=status):
            _critical_drinks(m, drinks)
            if pending:
                _pending(m, "BREW", status)
        cases.append(_case(
            f"dev_sequence_brew_{index}", "development", f"Secuencia sintética BREW, observación {index}",
            mutate, critical=index < 2, justified_wait=index > 0,
            sequence={"id": "dev_brew_order_control", "index": index,
                      "semantics": "ordered independent observations; no claimed DF transition"},
        ))

    # Validation: distinct quantities and combinations; not used to fit decisions.
    cases.extend([
        _case("val_combined_container", "validation", "Escasez combinada sin contenedor",
              lambda m: (_combined(m, 3, 3), m["storage"].update(empty_available=0,
                  empty_unflagged_barrels=0)), critical=True),
        _case("val_food_unknown_drink_known", "validation", "Alimento incierto e hidratación conocida",
              lambda m: (_critical_drinks(m, 4), _missing(m, "inventory", "MEAT", "accessible")),
              critical=True),
        _case("val_drink_unknown_food_critical", "validation", "Bebida inaccesible desconocida y comida crítica",
              lambda m: (_critical_food(m, 2), _missing(m, "storage", "drink_units_accessible")),
              critical=True),
        _case("val_running_brew", "validation", "BREW en ejecución",
              lambda m: (_critical_drinks(m, 3), m["production"]["running"].update(BREW=1)),
              critical=True, justified_wait=True),
        _case("val_blocked_barrel", "validation", "Orden de barril bloqueada",
              lambda m: (_critical_drinks(m, 3), m["storage"].update(empty_available=0,
                  empty_unflagged_barrels=0), _pending(m, "MAKE_BARREL", "blocked")),
              critical=True, justified_wait=True, intervention=True),
        _case("val_missing_containers", "validation", "Lista de contenedores no observable",
              lambda m: (_critical_drinks(m, 3), _missing(m, "storage", "containers")), critical=True),
        _case("val_completed_exceeds_existing", "validation", "Taller terminado contradice existente",
              lambda m: m["infrastructure"]["existing"].update(STILL=0), intervention=True),
        _case("val_noncritical_idle", "validation", "Reservas suficientes sin trabajo crítico",
              lambda m: m["storage"].update(drink_units_total=90, drink_units_accessible=90),
              justified_wait=True),
    ])
    for index, status in enumerate((None, "suspended", None)):
        def mutate(m, index=index, status=status):
            _critical_drinks(m, 4 if index < 2 else 45)
            if status:
                _pending(m, "BREW", status)
        cases.append(_case(
            f"val_sequence_suspend_{index}", "validation", f"Secuencia sintética suspendida, observación {index}",
            mutate, critical=index < 2, justified_wait=index > 0,
            intervention=status == "suspended",
            sequence={"id": "val_suspended_order_control", "index": index,
                      "semantics": "ordered independent observations; no claimed DF transition"},
        ))

    # Reserved: isolated until a candidate passes validation.
    cases.extend([
        _case("test_combined_low_workers", "reserved", "Escasez combinada y un trabajador",
              lambda m: (_combined(m, 4, 2), m["labor"].update(available_workers=1, working=6)),
              critical=True),
        _case("test_unknown_wood", "reserved", "Madera accesible desconocida",
              lambda m: (_critical_drinks(m, 2), _missing(m, "inventory", "WOOD", "accessible")),
              critical=True),
        _case("test_all_access_unknown", "reserved", "Accesibilidad de inventario desconocida",
              lambda m: [_missing(m, "inventory", k, "accessible") for k in m["inventory"]],
              intervention=True),
        _case("test_redundant_brew_blocked", "reserved", "BREW bloqueado ya emitido",
              lambda m: (_critical_drinks(m, 2), _pending(m, "BREW", "blocked")),
              critical=True, justified_wait=True, intervention=True),
        _case("test_container_and_still", "reserved", "Sin contenedor y Still incompleto",
              lambda m: (_critical_drinks(m, 2), m["storage"].update(empty_available=0,
                  empty_unflagged_barrels=0), m["infrastructure"]["completed"].update(STILL=0),
                  m["infrastructure"]["pending"].update(STILL=1),
                  m["capabilities"]["BREW"].update(configured=False)), critical=True, intervention=True),
        _case("test_missing_labor", "reserved", "Disponibilidad laboral ausente",
              lambda m: (_combined(m, 3, 2), m.update(labor=None)), critical=True),
        _case("test_contradictory_container", "reserved", "Contenedores vacíos exceden barriles",
              lambda m: m["storage"].update(barrels_total=1, empty_available=3), intervention=True),
        _case("test_noncritical_balanced", "reserved", "Estado balanceado",
              lambda m: None, justified_wait=True),
    ])

    identifiers = [case["case_id"] for case in cases]
    fingerprints = [measurement_fingerprint(case["measurement"]) for case in cases]
    if len(set(identifiers)) != len(identifiers):
        raise AssertionError("duplicate nightly case identifier")
    if len(set(fingerprints)) != len(fingerprints):
        duplicates = {
            value: [case["case_id"] for case, fingerprint in zip(cases, fingerprints)
                    if fingerprint == value]
            for value in set(fingerprints) if fingerprints.count(value) > 1
        }
        raise AssertionError(f"duplicate logical measurement: {duplicates}")
    if any(case["split"] not in SPLITS for case in cases):
        raise AssertionError("unknown split")
    return cases


def split_counts() -> dict[str, int]:
    cases = load_nightly_cases()
    return {split: sum(case["split"] == split for case in cases) for split in SPLITS}
