"""Oracle PUCT using A's tree/clone core and B's public-only student."""
from __future__ import annotations
import math
import sys
from pathlib import Path

STRATEGIES = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STRATEGIES))
from mcts.policy import ACTIONS, Node, PureMCTSPolicy, action_mask
from policy_value.policy import PolicyValuePolicy, encode
from dwarf_sim.portable import from_simulator


def select_puct(node, mask, priors, exploration, value_scale=1.0):
    legal = [i for i, ok in enumerate(mask) if ok]
    if not legal: raise ValueError("No legal action")
    unvisited = [i for i in legal if node.counts[i] == 0]
    if unvisited:
        return max(unvisited, key=lambda i: priors[i])
    return max(legal, key=lambda i:
               node.totals[i] / node.counts[i] / value_scale
               + exploration * priors[i] * math.sqrt(node.visits + 1) / (1 + node.counts[i]))


class NeuralGuidedMCTSPolicy(PureMCTSPolicy):
    def __init__(self, checkpoint, environment=None, simulations=24, depth=12,
                 seed=0, exploration=1.5):
        super().__init__(environment, simulations, depth, seed, exploration)
        self.student = PolicyValuePolicy(checkpoint)
        self.oracle_search = environment is not None

    def _predict(self, obs):
        torch = self.student.torch
        with torch.no_grad():
            logits, value = self.student.model(torch.tensor([encode(obs)], dtype=torch.float32))
        legal = action_mask(obs)
        logits[0, ~torch.tensor(legal)] = -1e9
        priors = torch.softmax(logits[0], dim=-1).tolist()
        return priors, value.item()

    def act(self, observation):
        if self.environment is None:
            return self.student.act(observation)
        return super().act(observation)

    def _simulate(self, node, sim, depth):
        if sim.terminated or sim.truncated:
            return 0.0
        obs = from_simulator(sim)
        priors, normalized_value = self._predict(obs)
        if depth >= self.depth:
            return normalized_value * max(0, sim.config.horizon_days - sim.day)
        legal = action_mask(obs)
        index = select_puct(node, legal, priors, self.exploration,
                            value_scale=max(1, sim.config.horizon_days - sim.day))
        _, reward, done, capped, _ = sim.step(dict(ACTIONS[index]))
        self.search_transitions += 1
        if done or capped:
            future = 0.0
        elif index in node.children:
            future = self._simulate(node.children[index], sim, depth + 1)
        else:
            node.children[index] = Node()
            next_obs = from_simulator(sim)
            _, v = self._predict(next_obs)
            future = v * max(0, sim.config.horizon_days - sim.day)
        result = reward + future
        node.visits += 1
        node.counts[index] += 1
        node.totals[index] += result
        return result
