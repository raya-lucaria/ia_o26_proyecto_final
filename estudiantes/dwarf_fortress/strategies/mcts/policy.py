"""Open-loop, single-agent UCT over stochastic oracle simulator clones."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import math
import random
import time

from dwarf_sim.portable import from_simulator

ACTIONS = ({"type": "WAIT"}, {"type": "BREW", "quantity": 1},
           {"type": "BREW", "quantity": 2}, {"type": "MAKE_BARREL", "quantity": 1},
           {"type": "MAKE_BARREL", "quantity": 2})
ACTION_VERSION = "portable-five-v1"


def action_mask(obs):
    supported = obs["supported_actions"]
    stock = obs["inventory"]["by_type"] or {}
    units = lambda kind: (stock.get(kind) or {}).get("unflagged_units") or 0
    barrels = obs["storage"]["barrels_total"] or 0
    return [bool(supported.get("WAIT")),
            bool(supported.get("BREW") and units("PLANT") and barrels),
            bool(supported.get("BREW") and units("PLANT") >= 2 and barrels),
            bool(supported.get("MAKE_BARREL") and units("WOOD")),
            bool(supported.get("MAKE_BARREL") and units("WOOD") >= 2)]


@dataclass
class Node:
    visits: int = 0
    counts: list[int] = field(default_factory=lambda: [0] * len(ACTIONS))
    totals: list[float] = field(default_factory=lambda: [0.0] * len(ACTIONS))
    children: dict[int, "Node"] = field(default_factory=dict)


def select_uct(node, mask, exploration, rng):
    legal = [i for i, allowed in enumerate(mask) if allowed]
    if not legal:
        raise ValueError("No legal action")
    unused = [i for i in legal if node.counts[i] == 0]
    if unused:
        return rng.choice(unused)
    scale = math.log(max(2, node.visits))
    return max(legal, key=lambda i: node.totals[i] / node.counts[i]
               + exploration * math.sqrt(scale / node.counts[i]))


def clone_for_search(sim, seed):
    clone = deepcopy(sim)
    clone.rng.seed(seed)
    clone.config.record_events = False
    clone.config.record_daily = False
    clone.config.record_actions = False
    clone.config.record_transitions = False
    clone.events.clear()
    clone.daily.clear()
    clone.action_log.clear()
    clone.transitions.clear()
    return clone


class PureMCTSPolicy:
    """Oracle UCT: bind a simulator for search; act still receives only public obs.

    The private binding makes this policy an oracle benchmark, not a deployable
    Dwarf Fortress policy. Network features never receive this binding.
    """
    def __init__(self, environment=None, simulations=16, depth=6, seed=0,
                 exploration=1.4):
        self.environment = environment
        self.simulations = simulations
        self.depth = depth
        self.seed = seed
        self.exploration = exploration
        self.rng = random.Random(seed)
        self.search_transitions = 0
        self.search_seconds = 0.0
        self.last_counts = [0] * len(ACTIONS)

    def reset(self, observation, config):
        self.rng.seed(self.seed)
        self.search_transitions = 0
        self.search_seconds = 0.0

    def act(self, observation):
        if self.environment is None:
            raise RuntimeError("Oracle search requires a bound simulator")
        started = time.perf_counter()
        root = Node()
        for _ in range(self.simulations):
            sim = clone_for_search(self.environment, self.rng.getrandbits(64))
            self._simulate(root, sim, 0)
        self.search_seconds += time.perf_counter() - started
        self.last_counts = root.counts[:]
        mask = action_mask(observation)
        return dict(ACTIONS[max((i for i, ok in enumerate(mask) if ok),
                                key=lambda i: (root.counts[i], root.totals[i]))])

    def _simulate(self, node, sim, depth):
        if sim.terminated or sim.truncated or depth >= self.depth:
            return 0.0
        mask = action_mask(from_simulator(sim))
        index = select_uct(node, mask, self.exploration, self.rng)
        _, reward, done, capped, _ = sim.step(dict(ACTIONS[index]))
        self.search_transitions += 1
        if done or capped:
            future = 0.0
        elif index in node.children:
            future = self._simulate(node.children[index], sim, depth + 1)
        else:
            node.children[index] = Node()
            future = self._rollout(sim, depth + 1)
        value = reward + future
        node.visits += 1
        node.counts[index] += 1
        node.totals[index] += value
        return value

    def _rollout(self, sim, depth):
        value = 0.0
        while not sim.terminated and not sim.truncated and depth < self.depth:
            obs = from_simulator(sim)
            mask = action_mask(obs)
            # Portable threshold supplies the default continuation; explore
            # legal alternatives so the teacher does not mirror one heuristic.
            if self.rng.random() < 0.25:
                index = self.rng.choice([i for i, ok in enumerate(mask) if ok])
            else:
                from dwarf_sim.portable import PortableThresholdPolicy
                action = PortableThresholdPolicy().act(obs)
                index = next((i for i, a in enumerate(ACTIONS) if a == action and mask[i]), 0)
            _, reward, _, _, _ = sim.step(dict(ACTIONS[index]))
            self.search_transitions += 1
            value += reward
            depth += 1
        return value
