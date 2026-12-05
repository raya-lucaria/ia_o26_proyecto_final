"""Shared policy contract and stdlib-only example policies.

External policies: `--policy package.module:ClassName` from the project root.
They may have any algorithm internally, but must implement `act(observation)`.
"""
from __future__ import annotations
from importlib import import_module
import random


class Policy:
    def reset(self, observation, config): pass
    def act(self, observation): raise NotImplementedError
    def observe_transition(self, observation, action, reward, next_observation, terminated, truncated, info): pass


def available(obs, kind):return obs["inventory"].get(kind,{}).get("available",0)

class WaitPolicy(Policy):
    def act(self,observation):return {"type":"WAIT"}

class ThresholdPolicy(Policy):
    """Basic threshold policy; does not attempt to optimize long-term investments."""
    def act(self,o):
        acts=[]
        inv=o["inventory"];storage=o["storage"];infra=o["infrastructure"]
        jobs=o["production"]
        pending=lambda k:jobs["queued"].get(k,0)+jobs["running"].get(k,0)
        if storage["drink_units_accessible"]<45 and available(o,"PLANT")>0 and storage["empty_available"]>0:
            need=max(1,(45-storage["drink_units_accessible"]+24)//25)
            acts.append({"type":"BREW","quantity":min(3,need,max(0,storage["empty_available"]-pending("BREW")))})
        if storage["empty_available"]<2 and available(o,"WOOD")>=1 and pending("MAKE_BARREL")<3:
            acts.append({"type":"MAKE_BARREL","quantity":1})
        if available(o,"WOOD")<2 and pending("GATHER_WOOD")<2:acts.append({"type":"GATHER_WOOD"})
        if available(o,"STONE")<2 and pending("MINE_STONE")<1:acts.append({"type":"MINE_STONE"})
        if (available(o,"FOOD")+available(o,"PLANT"))<14 and pending("GATHER_FOOD")<2:
            acts.append({"type":"GATHER_FOOD"})
        acts=[x for x in acts if x.get("quantity",1)>0]
        return acts or {"type":"WAIT"}

class InvestorPolicy(ThresholdPolicy):
    """Demand-agnostic investment heuristic (example, not a trained agent)."""
    def act(self,o):
        acts=super().act(o)
        if not isinstance(acts,list):acts=[acts]
        existing=o["infrastructure"]["completed"]
        pending=o["infrastructure"]["pending"]
        day=o["time"]["day"]
        if day>14 and existing["FARM_TILES"]<8 and pending["FARM"]==0:
            acts.append({"type":"EXPAND_FARM","quantity":2})
        if day>40 and existing["STILL"]<2 and pending["STILL"]==0 and available(o,"STONE")>=1:
            acts.append({"type":"BUILD_STILL"})
        return acts[:5]

class RandomPolicy(Policy):
    def __init__(self,seed=0):self.seed=seed;self.rng=random.Random(seed)
    def reset(self,observation,config):self.rng.seed(self.seed)
    def act(self,observation):
        kind=self.rng.choice(["WAIT","BREW","MAKE_BARREL","GATHER_WOOD","MINE_STONE","EXPAND_FARM","GATHER_FOOD"])
        return {"type":kind}

BUILTINS={"wait":WaitPolicy,"threshold":ThresholdPolicy,"investor":InvestorPolicy,"random":RandomPolicy}


def load_policy(name,kwargs=None):
    kwargs=kwargs or {}
    if name in BUILTINS:
        return BUILTINS[name](**kwargs)
    if ":" not in name:raise ValueError("Policy must be a built-in name or module.path:ClassName")
    mod,cls=name.rsplit(":",1)
    if not mod or not cls:raise ValueError("Policy must be module.path:ClassName")
    obj=getattr(import_module(mod),cls)(**kwargs)
    if not callable(getattr(obj,"act",None)):raise TypeError("Custom policy must implement act(observation)")
    return obj
