"""Un episodio, una sola implementacion. Entrenamiento y evaluacion comparten
este codigo para que no puedan divergir.
"""
from __future__ import annotations
from typing import Optional

import random

from actions import SINGLE
from simlink import DAYS_PER_YEAR, SurvivalSimulator, make_config


def sim_config(scenario: str = "dry_site", difficulty: str = "normal",
               years: float = 5.0, decision_days: int = 7,
               enemies: str = "off", **extra):
    """Config de entrenamiento. Apaga los logs: `step()` ya construye dos
    observaciones completas por paso y eso es el cuello de botella real.
    """
    return make_config(scenario=scenario, difficulty=difficulty, enemies=enemies,
                       years=years, decision_days=decision_days,
                       record_events=False, record_daily=False,
                       record_transitions=False, record_actions=False, **extra)


class EpisodeResult:
    __slots__ = ("days", "years_survived", "raw_return", "shaped_return", "reason",
                 "cause", "mean_drink_days", "mean_food_days", "steps")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))

    def __repr__(self):
        return (f"<Episode {self.days}d ({self.years_survived:.2f}a) "
                f"{self.reason}{'/' + self.cause if self.cause else ''}>")


def run_agent_episode(cfg, seed: int, agent, disc, shaper=None,
                      explore: bool = True, learn: bool = True,
                      guide=None, space=None) -> EpisodeResult:
    """`guide`: politica heuristica opcional cuya propuesta usa el agente al
    explorar. Nunca se usa en evaluacion (explore=False)."""
    from shaping import _buffer_days

    space = space or SINGLE
    if agent.n_actions != space.n:
        raise ValueError(f"el agente tiene {agent.n_actions} acciones pero el "
                         f"espacio '{space.name}' tiene {space.n}")
    sim = SurvivalSimulator(cfg)
    obs, _ = sim.reset(seed=seed)
    use_guide = guide is not None and explore
    grng = random.Random(seed ^ 0x5EED)
    if use_guide:
        guide.reset(obs, cfg)

    def propose(o):
        return space.from_sim(guide.act(o), grng) if use_guide else None

    state = disc(obs)
    action = agent.act(state, explore, propose(obs))
    shaped_total = 0.0
    raw_total = 0.0
    steps = 0
    drink_acc = food_acc = 0.0

    while not (sim.terminated or sim.truncated):
        nxt, reward, term, trunc, _ = sim.step(space.to_sim(action))
        nstate = disc(nxt)
        # a2 se calcula siempre que NO haya muerte: en truncacion SARSA debe
        # bootstrapear igual que Q-learning, no tratar el tope como muerte.
        naction = None if term else agent.act(nstate, explore, propose(nxt))
        r_train = shaper(obs, reward, nxt, term, trunc) if shaper else float(reward)
        if learn:
            agent.update(state, action, r_train, nstate, naction, term, trunc)
        shaped_total += r_train
        raw_total += float(reward)
        steps += 1
        drink_acc += _buffer_days(nxt)
        food_acc += nxt["inventory"]["FOOD"]["available"] + nxt["inventory"]["PLANT"]["available"]
        obs, state = nxt, nstate
        if naction is not None:
            action = naction

    if learn:
        agent.end_episode()
    rep = sim.report()["outcome"]
    denom = max(1, steps)
    return EpisodeResult(days=sim.day, years_survived=sim.day / DAYS_PER_YEAR,
                         raw_return=raw_total, shaped_return=shaped_total,
                         reason=rep["reason"],
                         cause=rep["first_death_cause"] or "",
                         mean_drink_days=drink_acc / denom,
                         mean_food_days=food_acc / denom, steps=steps)


def run_policy_episode(cfg, seed: int, policy) -> EpisodeResult:
    """Baselines heuristicos, con el contrato de politica del simulador."""
    sim = SurvivalSimulator(cfg)
    obs, _ = sim.reset(seed=seed)
    policy.reset(obs, cfg)
    steps = 0
    while not (sim.terminated or sim.truncated):
        obs, _r, _t, _tr, _i = sim.step(policy.act(obs))
        steps += 1
    rep = sim.report()["outcome"]
    return EpisodeResult(days=sim.day, years_survived=sim.day / DAYS_PER_YEAR,
                         raw_return=float(sim.day), shaped_return=float(sim.day),
                         reason=rep["reason"],
                         cause=rep["first_death_cause"] or "",
                         mean_drink_days=0.0, mean_food_days=0.0, steps=steps)
