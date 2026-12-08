"""MLP architecture and observed-action regression loss."""
from __future__ import annotations

import torch
from torch import nn

from .config import ACTION_NAMES
from .features import FEATURE_NAMES


class ValueMLP(nn.Module):
    def __init__(self, input_dim: int = len(FEATURE_NAMES)):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, len(ACTION_NAMES)),
        )

    def forward(self, features):
        return self.network(features)


def observed_action_mse(predictions, actions, targets):
    """MSE only for the output corresponding to each observed action."""
    if predictions.ndim != 2 or predictions.shape[1] != len(ACTION_NAMES):
        raise ValueError("predictions must have one column per action")
    selected = predictions.gather(1, actions.reshape(-1, 1)).squeeze(1)
    return torch.mean((selected - targets) ** 2)
