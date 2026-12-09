"""Stable entry point for the definitively selected V2C heuristic."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from strategies.heuristic.extended_policy import ExtendedHeuristicParameters
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.v2c_policy import HeuristicV2C, V2CHydrationParameters


FINAL_CANDIDATE_ID = "cfg_9038ea8ed0d9"
FINAL_PARAMETER_SHA256 = (
    "9038ea8ed0d96282988f455b7726db9fb38824dc0ff0da66221a45c584d13823"
)
FINAL_PARAMETERS_FILE = Path(__file__).with_name("v2c_final_parameters.json")


def _canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load_final_parameters() -> dict:
    """Load and validate the versioned, self-contained final configuration."""
    document = json.loads(FINAL_PARAMETERS_FILE.read_text(encoding="utf-8"))
    if document.get("selected_candidate_id") != FINAL_CANDIDATE_ID:
        raise ValueError("unexpected final V2C candidate ID")
    parameters = document.get("parameters")
    digest = hashlib.sha256(_canonical_json(parameters).encode("utf-8")).hexdigest()
    if digest != FINAL_PARAMETER_SHA256 or document.get("parameter_sha256") != digest:
        raise ValueError("final V2C parameter integrity check failed")
    HeuristicParameters.from_dict(parameters["base"])
    ExtendedHeuristicParameters.from_dict(parameters["extended"])
    V2CHydrationParameters.from_dict(parameters["hydration"])
    return parameters


class FinalHeuristicV2C(HeuristicV2C):
    """V2C fixed to the selected parameters; it exposes no tuning arguments."""

    def __init__(self):
        parameters = load_final_parameters()
        super().__init__(
            HeuristicParameters.from_dict(parameters["base"]),
            ExtendedHeuristicParameters.from_dict(parameters["extended"]),
            V2CHydrationParameters.from_dict(parameters["hydration"]),
        )


def make_final_v2c() -> FinalHeuristicV2C:
    """Return a fresh deterministic instance of the selected policy."""
    return FinalHeuristicV2C()
