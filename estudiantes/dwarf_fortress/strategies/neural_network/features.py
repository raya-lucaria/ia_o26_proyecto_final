"""Portable feature extraction, normalization, and action masking."""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

import numpy as np

from .config import ACTION_NAMES


FEATURE_NAMES = (
    "population",
    "population_missing",
    "drink_units_total",
    "drink_units_total_missing",
    "plant_units_unflagged",
    "plant_units_unflagged_missing",
    "wood_units_unflagged",
    "wood_units_unflagged_missing",
    "barrels_total",
    "barrels_total_missing",
    "empty_unflagged_barrels",
    "empty_unflagged_barrels_missing",
    "elapsed_days",
    "supports_wait",
    "supports_brew",
    "supports_make_barrel",
    "supported_actions_missing",
)


def _known_nonnegative(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _value_and_missing(value) -> tuple[float, float]:
    known = _known_nonnegative(value)
    return (0.0, 1.0) if known is None else (known, 0.0)


def _inventory_units(observation: dict, kind: str):
    inventory = observation.get("inventory", {}).get("by_type")
    if not isinstance(inventory, dict):
        return None
    row = inventory.get(kind)
    if row is None:
        return 0.0
    if not isinstance(row, dict):
        return None
    return _known_nonnegative(row.get("unflagged_units"))


def portable_values(observation: dict) -> dict[str, float | None]:
    population_ids = observation.get("population", {}).get("current_citizen_ids")
    population = float(len(population_ids)) if isinstance(population_ids, list) else None
    storage = observation.get("storage", {})
    return {
        "population": population,
        "drink_units_total": _known_nonnegative(storage.get("drink_units_total")),
        "plant_units_unflagged": _inventory_units(observation, "PLANT"),
        "wood_units_unflagged": _inventory_units(observation, "WOOD"),
        "barrels_total": _known_nonnegative(storage.get("barrels_total")),
        "empty_unflagged_barrels": _known_nonnegative(
            storage.get("empty_unflagged_barrels")
        ),
    }


def extract_features(observation: dict, elapsed_days: float) -> np.ndarray:
    """Return raw features; zero placeholders are paired with missing flags."""
    if not isinstance(observation, dict):
        raise TypeError("observation must be a dictionary")
    elapsed = _known_nonnegative(elapsed_days)
    if elapsed is None:
        raise ValueError("elapsed_days must be a known nonnegative number")
    values = portable_values(observation)
    result: list[float] = []
    for name in (
        "population",
        "drink_units_total",
        "plant_units_unflagged",
        "wood_units_unflagged",
        "barrels_total",
        "empty_unflagged_barrels",
    ):
        result.extend(_value_and_missing(values[name]))
    supported = observation.get("supported_actions")
    supported_missing = not isinstance(supported, dict)
    supported = supported if isinstance(supported, dict) else {}
    result.extend([
        elapsed,
        float(supported.get("WAIT") is True),
        float(supported.get("BREW") is True),
        float(supported.get("MAKE_BARREL") is True),
        float(supported_missing),
    ])
    array = np.asarray(result, dtype=np.float32)
    if array.shape != (len(FEATURE_NAMES),):
        raise AssertionError("feature vector and feature names disagree")
    return array


def action_mask(observation: dict) -> np.ndarray:
    """Mask actions strictly from adapter capabilities.

    The portable contract permits orders to queue before inputs exist.  Resource
    quantities remain features, not hand-written action-selection rules.
    """
    supported = observation.get("supported_actions")
    if not isinstance(supported, dict):
        return np.asarray([True, False, False, False, False], dtype=np.bool_)
    wait = supported.get("WAIT") is True
    brew = supported.get("BREW") is True
    barrel = supported.get("MAKE_BARREL") is True
    mask = np.asarray([wait, brew, brew, barrel, barrel], dtype=np.bool_)
    if not mask.any():
        # Malformed/fully unsupported observations get the safest no-op.
        mask[0] = True
    return mask


@dataclass(frozen=True)
class NormalizationStats:
    feature_names: tuple[str, ...]
    mean: np.ndarray
    scale: np.ndarray
    fitted_examples: int

    def transform(self, features) -> np.ndarray:
        array = np.asarray(features, dtype=np.float32)
        if array.shape[-1] != len(self.feature_names):
            raise ValueError("feature dimension does not match normalization")
        return (array - self.mean) / self.scale

    def as_dict(self) -> dict:
        return {
            "schema_version": 1,
            "feature_names": list(self.feature_names),
            "mean": self.mean.tolist(),
            "scale": self.scale.tolist(),
            "fitted_examples": self.fitted_examples,
            "unknown_value_policy": "numeric zero placeholder plus explicit missing flag",
        }

    @classmethod
    def from_dict(cls, payload: dict):
        names = tuple(payload["feature_names"])
        if names != FEATURE_NAMES:
            raise ValueError("normalization feature order is incompatible")
        mean = np.asarray(payload["mean"], dtype=np.float32)
        scale = np.asarray(payload["scale"], dtype=np.float32)
        if mean.shape != (len(names),) or scale.shape != (len(names),):
            raise ValueError("invalid normalization vector dimensions")
        if not np.isfinite(mean).all() or not np.isfinite(scale).all():
            raise ValueError("normalization contains non-finite values")
        if (scale <= 0).any():
            raise ValueError("normalization scales must be positive")
        return cls(names, mean, scale, int(payload["fitted_examples"]))

    @classmethod
    def load(cls, path: Path):
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


def fit_normalization(training_features) -> NormalizationStats:
    array = np.asarray(training_features, dtype=np.float32)
    if array.ndim != 2 or array.shape[1] != len(FEATURE_NAMES) or len(array) == 0:
        raise ValueError("training features must be a nonempty feature matrix")
    mean = array.mean(axis=0, dtype=np.float64).astype(np.float32)
    scale = array.std(axis=0, dtype=np.float64).astype(np.float32)
    scale[scale < 1e-6] = 1.0
    return NormalizationStats(FEATURE_NAMES, mean, scale, len(array))


def save_normalization(path: Path, stats: NormalizationStats, metadata=None) -> None:
    payload = stats.as_dict()
    payload["metadata"] = metadata or {}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    temporary.replace(path)
