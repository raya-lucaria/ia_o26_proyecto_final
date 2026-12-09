"""Frozen portable inference policy for the supervised MLP."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch

from .config import ACTION_NAMES, ACTION_PAYLOADS, DAYS_PER_YEAR, TICKS_PER_DAY
from .features import NormalizationStats, action_mask, extract_features
from .model import ValueMLP


def _default_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _observable_clock_days(observation: dict):
    time = observation.get("time", {})
    year = time.get("year")
    tick = time.get("year_tick")
    if type(year) is not int or year < 0:
        return None
    if not isinstance(tick, (int, float)) or isinstance(tick, bool) or tick < 0:
        return None
    return year * DAYS_PER_YEAR + float(tick) / TICKS_PER_DAY


class NeuralNetworkPolicy:
    """Load a frozen CPU model and greedily select the best allowed action."""

    def __init__(self, model_path=None, normalization_path=None):
        root = _default_root()
        self.model_path = Path(model_path) if model_path else (
            root / "modelos" / "neural_network" / "mlp_v1.pt"
        )
        self.normalization_path = Path(normalization_path) if normalization_path else (
            root / "modelos" / "neural_network" / "normalization_v1.json"
        )
        self.normalization = NormalizationStats.load(self.normalization_path)
        self.model = ValueMLP().cpu()
        try:
            state_dict = torch.load(
                self.model_path, map_location="cpu", weights_only=True
            )
        except TypeError:  # Compatibility with older supported PyTorch releases.
            state_dict = torch.load(self.model_path, map_location="cpu")
        self.model.load_state_dict(state_dict, strict=True)
        self.model.eval()
        self.reset({}, {})

    def reset(self, observation, config):
        self._start_clock_days = _observable_clock_days(observation)
        if isinstance(config, dict):
            decision_days = config.get("decision_days", 1)
        else:
            decision_days = getattr(config, "decision_days", 1)
        self._decision_days = float(decision_days) if decision_days else 1.0
        self._decision_count = 0
        self.last_values = None
        self.last_action_mask = None

    def _elapsed_days(self, observation):
        current = _observable_clock_days(observation)
        if (
            current is not None
            and self._start_clock_days is not None
            and current >= self._start_clock_days
        ):
            return current - self._start_clock_days
        return self._decision_count * self._decision_days

    def act(self, observation):
        raw = extract_features(observation, self._elapsed_days(observation))
        normalized = self.normalization.transform(raw)
        tensor = torch.from_numpy(normalized.astype(np.float32)).reshape(1, -1)
        with torch.inference_mode():
            values = self.model(tensor).squeeze(0).cpu().numpy()
        mask = action_mask(observation)
        masked_values = np.where(mask, values, -np.inf)
        selected = int(np.argmax(masked_values))
        self.last_values = {
            ACTION_NAMES[index]: float(values[index]) for index in range(len(ACTION_NAMES))
        }
        self.last_action_mask = {
            ACTION_NAMES[index]: bool(mask[index]) for index in range(len(ACTION_NAMES))
        }
        self._decision_count += 1
        return dict(ACTION_PAYLOADS[selected])

    def observe_transition(
        self, observation, action, reward, next_observation,
        terminated, truncated, info,
    ):
        # Frozen supervised policy: no online learning or Bellman update.
        return None


def _observable_pending_orders(observation):
    """Return portable pending-order counts, or None when unavailable."""
    queued = observation.get("production", {}).get("queued_orders")
    if queued is None:
        return None
    counts = {"BREW": 0, "MAKE_BARREL": 0}
    if isinstance(queued, dict):
        for kind in counts:
            value = queued.get(kind, 0)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                counts[kind] = max(0, int(value))
        return counts
    if isinstance(queued, list):
        for order in queued:
            if not isinstance(order, dict):
                continue
            job = str(order.get("job", "")).upper()
            reaction = str(order.get("reaction", "")).upper()
            if job == "CUSTOMREACTION" and reaction == "BREW_DRINK_FROM_PLANT":
                kind = "BREW"
            elif job == "MAKEBARREL":
                kind = "MAKE_BARREL"
            elif job:
                # The raw DFHack queue is known, but this order is unrelated to
                # either production action owned by this policy.
                continue
            else:
                kind = str(
                    order.get("type", order.get("kind", order.get("action", "")))
                ).upper()

            if kind not in counts:
                continue
            if job:
                # DFHack amount_left is the number of manager-order jobs still
                # pending.  amount_total must not be counted after partial work.
                quantity = order.get("amount_left")
                if type(quantity) is not int or quantity < 0:
                    return None
            else:
                quantity = order.get("quantity", 1)
                if type(quantity) is not int or quantity <= 0:
                    continue
            counts[kind] += quantity
        return counts
    return None


def _storage_value(observation, key):
    value = observation.get("storage", {}).get(key)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


class OrderControlledNeuralNetworkPolicy(NeuralNetworkPolicy):
    """Greedy MLP policy with a bounded portable pending-order gate.

    The network still ranks every action.  This class only masks submissions
    that would exceed the operational pending-order bounds.  If the portable
    adapter exposes queued orders, those counts are authoritative.  Otherwise,
    recently accepted orders are retained as an explicitly estimated count.
    """

    def __init__(
        self,
        model_path=None,
        normalization_path=None,
        *,
        max_pending_per_kind=2,
        max_pending_total=4,
        estimate_ttl_decisions=14,
    ):
        if (
            max_pending_per_kind < 1
            or max_pending_total < 1
            or estimate_ttl_decisions < 1
        ):
            raise ValueError("order-control limits must be positive")
        self.max_pending_per_kind = int(max_pending_per_kind)
        self.max_pending_total = int(max_pending_total)
        self.estimate_ttl_decisions = int(estimate_ttl_decisions)
        super().__init__(model_path, normalization_path)

    def reset(self, observation, config):
        super().reset(observation, config)
        self._estimated_orders = []
        self.last_operational_mask = None
        self.last_pending_orders = {"BREW": 0, "MAKE_BARREL": 0}
        self.last_pending_source = "observable" if (
            _observable_pending_orders(observation) is not None
        ) else "estimated"
        self.last_uncontrolled_action = None
        self.last_rejection_reasons = []

    def _remove_estimated(self, kind, quantity):
        retained = []
        remaining = max(0, int(quantity))
        for order_kind, expires_at in self._estimated_orders:
            if order_kind == kind and remaining:
                remaining -= 1
            else:
                retained.append((order_kind, expires_at))
        self._estimated_orders = retained

    def _pending_orders(self, observation):
        observable = _observable_pending_orders(observation)
        if observable is not None:
            self.last_pending_source = "observable"
            return observable
        self._estimated_orders = [
            item for item in self._estimated_orders
            if item[1] > self._decision_count
        ]
        self.last_pending_source = "estimated"
        return {
            kind: sum(order_kind == kind for order_kind, _ in self._estimated_orders)
            for kind in ("BREW", "MAKE_BARREL")
        }

    def act(self, observation):
        raw = extract_features(observation, self._elapsed_days(observation))
        normalized = self.normalization.transform(raw)
        tensor = torch.from_numpy(normalized.astype(np.float32)).reshape(1, -1)
        with torch.inference_mode():
            values = self.model(tensor).squeeze(0).cpu().numpy()

        supported = action_mask(observation)
        pending = self._pending_orders(observation)
        operational = supported.copy()
        total_pending = sum(pending.values())
        for index, payload in enumerate(ACTION_PAYLOADS):
            kind = payload["type"]
            if kind == "WAIT" or not operational[index]:
                continue
            quantity = int(payload.get("quantity", 1))
            operational[index] = (
                pending[kind] + quantity <= self.max_pending_per_kind
                and total_pending + quantity <= self.max_pending_total
            )

        uncontrolled = int(np.argmax(np.where(supported, values, -np.inf)))
        # A duplicate argmax is postponed rather than replaced with a different
        # production order that merely happened to have the second-best value.
        # WAIT remains an operational no-op, not a heuristic policy decision.
        if not operational[uncontrolled]:
            operational[:] = False
            operational[0] = bool(supported[0])
        selected = int(np.argmax(np.where(operational, values, -np.inf)))
        self.last_values = {
            ACTION_NAMES[index]: float(values[index]) for index in range(len(ACTION_NAMES))
        }
        self.last_action_mask = {
            ACTION_NAMES[index]: bool(supported[index])
            for index in range(len(ACTION_NAMES))
        }
        self.last_operational_mask = {
            ACTION_NAMES[index]: bool(operational[index])
            for index in range(len(ACTION_NAMES))
        }
        self.last_pending_orders = dict(pending)
        self.last_uncontrolled_action = ACTION_NAMES[uncontrolled]
        self._decision_count += 1
        return dict(ACTION_PAYLOADS[selected])

    def observe_transition(
        self, observation, action, reward, next_observation,
        terminated, truncated, info,
    ):
        previous_drinks = _storage_value(observation, "drink_units_total")
        current_drinks = _storage_value(next_observation, "drink_units_total")
        if (
            previous_drinks is not None and current_drinks is not None
            and current_drinks > previous_drinks
        ):
            self._remove_estimated("BREW", 1)
        previous_barrels = _storage_value(observation, "barrels_total")
        current_barrels = _storage_value(next_observation, "barrels_total")
        if previous_barrels is not None and current_barrels is not None:
            self._remove_estimated(
                "MAKE_BARREL", max(0, int(current_barrels - previous_barrels))
            )

        actions = action if isinstance(action, list) else [action]
        responses = info.get("action_results", []) if isinstance(info, dict) else []
        self.last_rejection_reasons = []
        for submitted, response in zip(actions, responses):
            if not isinstance(response, dict) or not response.get("accepted"):
                if isinstance(response, dict):
                    self.last_rejection_reasons.append(response.get("reason", "unknown"))
                continue
            kind = str(submitted.get("type", "")).upper()
            if kind not in ("BREW", "MAKE_BARREL"):
                continue
            quantity = int(response.get("orders_created", submitted.get("quantity", 1)))
            expires_at = self._decision_count + self.estimate_ttl_decisions
            self._estimated_orders.extend((kind, expires_at) for _ in range(quantity))
