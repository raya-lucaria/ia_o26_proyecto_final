"""Portable observation-only policy/value student. PyTorch is optional to simulator."""
from __future__ import annotations
import math
from pathlib import Path

ACTIONS = ({"type": "WAIT"}, {"type": "BREW", "quantity": 1},
           {"type": "BREW", "quantity": 2}, {"type": "MAKE_BARREL", "quantity": 1},
           {"type": "MAKE_BARREL", "quantity": 2})
FEATURES = ("year_tick", "citizens", "food", "plant", "seeds", "wood",
            "drink", "barrels", "empty_barrels", "food_missing", "plant_missing",
            "seeds_missing", "wood_missing", "drink_missing", "barrels_missing",
            "empty_barrels_missing", "inventory_missing", "original_ids_missing")


def mask(obs):
    supported = obs["supported_actions"]
    stock = obs["inventory"]["by_type"] or {}
    units = lambda kind: (stock.get(kind) or {}).get("unflagged_units") or 0
    barrels = obs["storage"]["barrels_total"] or 0
    return [bool(supported.get("WAIT")),
            bool(supported.get("BREW") and units("PLANT") and barrels),
            bool(supported.get("BREW") and units("PLANT") >= 2 and barrels),
            bool(supported.get("MAKE_BARREL") and units("WOOD")),
            bool(supported.get("MAKE_BARREL") and units("WOOD") >= 2)]


def encode(obs):
    if obs.get("schema_version") != 1:
        raise ValueError("Unsupported portable observation schema")
    stock = obs["inventory"]["by_type"]
    def amount(kind):
        return None if stock is None else (stock.get(kind) or {}).get("unflagged_units")
    vals = [amount(k) for k in ("FOOD", "PLANT", "SEEDS", "WOOD")]
    vals += [obs["storage"].get(k) for k in
             ("drink_units_total", "barrels_total", "empty_unflagged_barrels")]
    xs = [obs["time"]["year_tick"] / 403200,
          len(obs["population"]["current_citizen_ids"]) / 20]
    xs += [min(10.0, max(0.0, (v or 0) / 50)) for v in vals]
    xs += [float(v is None) for v in vals]
    xs += [float(stock is None), float(obs["population"].get("original_ids") is None)]
    if len(xs) != len(FEATURES) or not all(math.isfinite(x) for x in xs):
        raise ValueError("Invalid features")
    return xs


def build_model(hidden=64):
    import torch
    from torch import nn
    class Network(nn.Module):
        def __init__(self):
            super().__init__()
            self.trunk = nn.Sequential(nn.Linear(len(FEATURES), hidden), nn.ReLU(),
                                       nn.Linear(hidden, hidden), nn.ReLU())
            self.policy = nn.Linear(hidden, len(ACTIONS))
            self.value = nn.Sequential(nn.Linear(hidden, 1), nn.Sigmoid())
        def forward(self, x):
            z = self.trunk(x)
            return self.policy(z), self.value(z).squeeze(-1)
    return Network()


class PolicyValuePolicy:
    def __init__(self, checkpoint):
        import torch
        self.torch = torch
        torch.set_num_threads(1)
        data = torch.load(Path(checkpoint), map_location="cpu", weights_only=False)
        if data["features"] != FEATURES or data["actions"] != ACTIONS:
            raise ValueError("Checkpoint feature/action version mismatch")
        self.model = build_model(data["hidden"])
        self.model.load_state_dict(data["model"])
        self.model.eval()

    def reset(self, observation, config):
        pass

    def act(self, observation):
        with self.torch.no_grad():
            logits, _ = self.model(self.torch.tensor([encode(observation)], dtype=self.torch.float32))
        legal = mask(observation)
        index = max((i for i, ok in enumerate(legal) if ok), key=lambda i: logits[0, i].item())
        return dict(ACTIONS[index])
