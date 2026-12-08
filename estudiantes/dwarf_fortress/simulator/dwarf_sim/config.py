"""Documented assumptions and configurable scenario presets. Stdlib-only."""
from dataclasses import dataclass, asdict, field
from pathlib import Path
import json
from .constants import DAYS_PER_YEAR

EMBARKS = {
    "convenient": {"soil":1.0,"wood":1.0,"stone":1.0,"water": "limited", "hazard":0.5},
    "forest": {"soil":1.0,"wood":1.6,"stone":0.6,"water": "abundant", "hazard":0.8},
    "mountain": {"soil":0.60,"wood":0.4,"stone":1.7,"water": "limited", "hazard":1.0},
    "dry": {"soil":0.65,"wood":0.65,"stone":1.0,"water": "none", "hazard":1.2},
    "hostile": {"soil":0.85,"wood":1.0,"stone":1.0,"water": "limited", "hazard":2.0},
}
DIFFICULTIES = {
    "easy": {"demand":0.82,"labor":1.15,"survival":1.4,"hazard":0.4},
    "normal": {"demand":1.0,"labor":1.0,"survival":1.0,"hazard":1.0},
    "hard": {"demand":1.18,"labor":0.88,"survival":0.85,"hazard":1.4},
    "brutal": {"demand":1.35,"labor":0.75,"survival":0.70,"hazard":2.1},
}
ECONOMIES = {"abundant":1.6,"normal":1.0,"scarce":0.48}
ENEMIES = {"off":0.0,"low":0.4,"normal":1.2,"high":3.2} # expected raid opportunities / game year
SCENARIOS = {
    "convenient": {},
    "scarce_food": {"initial":{"FOOD":4,"PLANT":3,"SEEDS":5},"start_farm_tiles":2,"crop_growth_days":30},
    "scarce_drinks": {"initial":{"drinks":5,"PLANT":6,"SEEDS":8},"water":"none"},
    "container_shortage": {"initial":{"barrels":3,"drinks":35,"PLANT":12},"water":"none"},
    "labor_shortage": {"available_workers":3,"start_farm_tiles":3,"water":"none","initial":{"drinks":45,"PLANT":10}},
    "dry_site": {"embark":"dry","water":"none"},
    "hostile_site": {"embark":"hostile","enemies":"high"},
    "combined_scarcity": {"initial":{"FOOD":5,"PLANT":4,"SEEDS":4,"WOOD":1,"drinks":9,"barrels":2},"economy":"scarce","water":"none"},
}

@dataclass
class SimulationConfig:
    scenario: str = "convenient"
    embark: str = "convenient"
    difficulty: str = "normal"
    enemies: str = "off"
    economy: str = "normal"
    water: str = "auto"  # auto, abundant, limited, none
    years: float = 1.0
    population: int = 7
    seed: int = 42
    randomized_start: bool = False
    decision_days: int = 1
    max_actions_per_step: int = 6
    initial: dict = field(default_factory=dict)
    available_workers: int = 0   # 0: all current dwarves can work
    # Mechanic calibration — all provisional unless stated otherwise.
    crop_growth_days: int = 24
    harvest_yield_min: int = 1
    harvest_yield_max: int = 6
    brew_days: float = 2.0
    barrel_days: float = 2.0
    build_days: float = 4.0
    plant_days: float = 1.0
    harvest_days: float = 1.0
    barrel_capacity: int = 30
    still_stone_cost: int = 1
    carpenter_stone_cost: int = 1
    farm_stone_cost: int = 0
    storage_stone_cost: int = 1
    hunger_death_days: int = 16
    thirst_death_days: int = 8
    starting_water_capacity_per_day: int = 3
    hydration_water_work_penalty: float = 0.12
    raw_spoilage_probability_per_day: float = 0.0006
    raids_fatality_base: float = 0.13
    farm_auto_plant: bool = True
    # convenience start: intentionally easy; scenario challenge difficulty adjustable
    start_farm_tiles: int = 6
    start_stills: int = 1
    start_carpenters: int = 1
    start_food_storage_capacity: int = 200
    max_farm_tiles: int = 120
    max_infrastructure: int = 20
    max_pending_jobs: int = 120
    max_order_quantity: int = 30
    max_days_hard_cap: int = 10 * DAYS_PER_YEAR
    record_events: bool = True
    record_daily: bool = True
    record_transitions: bool = True
    record_actions: bool = True

    def validate(self):
        if self.scenario not in SCENARIOS: raise ValueError(f"Unknown scenario {self.scenario}; choose {list(SCENARIOS)}")
        if self.embark not in EMBARKS: raise ValueError(f"Unknown embark {self.embark}; choose {list(EMBARKS)}")
        if self.difficulty not in DIFFICULTIES: raise ValueError(f"Unknown difficulty {self.difficulty}")
        if self.economy not in ECONOMIES: raise ValueError(f"Unknown economy {self.economy}")
        if self.enemies not in ENEMIES: raise ValueError(f"Unknown enemies {self.enemies}")
        if self.water not in ("auto", "abundant", "limited", "none"): raise ValueError("water must be auto/abundant/limited/none")
        if not (0 < self.years <= self.max_days_hard_cap/DAYS_PER_YEAR): raise ValueError("years must be >0 and within hard cap")
        if not (1 <= self.population <= 100): raise ValueError("population must be 1..100")
        if not (1 <= self.decision_days <= 28): raise ValueError("decision_days must be 1..28")
        if self.decision_days * DAYS_PER_YEAR > self.max_days_hard_cap*28: raise ValueError("too many steps")
        if self.available_workers < 0 or self.available_workers > self.population: raise ValueError("invalid available_workers")
        if any(v < 0 for v in self.initial.values()): raise ValueError("initial amounts must be nonnegative")
        for k in ("crop_growth_days", "brew_days", "barrel_days", "build_days", "plant_days", "harvest_days", "barrel_capacity", "hunger_death_days", "thirst_death_days"):
            if getattr(self,k) <= 0: raise ValueError(f"{k} must be >0")
        if self.harvest_yield_min > self.harvest_yield_max or self.harvest_yield_min < 0: raise ValueError("invalid harvest yield range")
        if not (0 <= self.raw_spoilage_probability_per_day <= 1): raise ValueError("invalid spoilage probability")
        if self.max_order_quantity < 1: raise ValueError("invalid max order quantity")
        if self.max_actions_per_step < 1: raise ValueError("invalid max actions per step")
        for key in self.initial:
            if key not in ("FOOD","PLANT","SEEDS","WOOD","STONE","drinks","barrels"):
                raise ValueError(f"Unknown initial inventory field: {key}")
        return self

    @property
    def horizon_days(self): return min(self.max_days_hard_cap, max(1,round(self.years*DAYS_PER_YEAR)))

    def water_mode(self): return EMBARKS[self.embark]["water"] if self.water=="auto" else self.water

    def as_dict(self): return asdict(self)

    @classmethod
    def from_dict(cls, data):
        unknown=set(data)-set(cls.__dataclass_fields__)
        if unknown: raise ValueError(f"Unknown config keys: {sorted(unknown)}")
        return cls(**data).validate()


def make_config(scenario="convenient", **overrides):
    if scenario not in SCENARIOS: raise ValueError(f"Unknown scenario {scenario}")
    d={"scenario":scenario}
    d.update(SCENARIOS[scenario])
    if "initial" in overrides:
        d["initial"]={**d.get("initial",{}),**overrides.pop("initial")}
    d.update({k:v for k,v in overrides.items() if v is not None})
    return SimulationConfig.from_dict(d)


def load_config(path):
    return SimulationConfig.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
