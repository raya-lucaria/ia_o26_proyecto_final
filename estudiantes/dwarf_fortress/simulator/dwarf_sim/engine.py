"""Fast, approximate Dwarf Fortress survival-economy simulator.

NOT a reimplementation of the game engine. All non-documented costs, delays,
raid rules, and death thresholds are tunable *hypotheses* until calibrated.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, field
from typing import Optional
from copy import deepcopy
import json
import math
import random
from pathlib import Path

from .config import SimulationConfig, make_config, DIFFICULTIES, EMBARKS, ECONOMIES, ENEMIES
from .constants import (TICKS_PER_DAY, DAYS_PER_MONTH, DAYS_PER_YEAR, DAYS_PER_SEASON,
                        TICKS_PER_YEAR, SKILLS, INVESTMENT_KINDS, JOB_KINDS)


@dataclass
class ItemBatch:
    id: str
    type: str
    material: str
    quantity: int
    accessible: bool = True
    forbidden: bool = False
    rotten: bool = False
    reserved: int = 0
    location: str = "stockpile"


@dataclass
class Container:
    id: str
    kind: str = "BARREL"
    material: str = "WOOD"
    capacity: int = 30
    content_type: str = ""
    content_material: str = ""
    amount: int = 0
    accessible: bool = True
    forbidden: bool = False
    reserved_job: str = ""

    @property
    def available(self):
        return self.accessible and not self.forbidden and not self.reserved_job and self.amount == 0


@dataclass
class Dwarf:
    id: int
    name: str
    original: bool = True
    alive: bool = True
    cause_of_death: str = ""
    hunger_days: int = 0
    thirst_days: int = 0
    hunger_clock: float = 0.0
    drink_clock: float = 0.0
    fatigue: float = 0.0
    stress: float = 0.0
    health: float = 1.0
    injury_days: int = 0
    current_job: str = ""
    skills: dict = field(default_factory=dict)
    last_meal_day: int = -1
    last_drink_day: int = -1
    water_only_days: int = 0


@dataclass
class FarmTile:
    id: str
    crop: str = "MUSHROOM_HELMET_PLUMP"
    stage: str = "empty"  # empty, planting, growing, ready, harvesting
    days_to_harvest: int = 0
    job_id: str = ""
    yield_last: int = 0


@dataclass
class Job:
    id: str
    kind: str
    quantity: int = 1
    status: str = "queued"  # queued, running, completed, cancelled
    priority: int = 5
    created_day: int = 0
    started_day: Optional[int] = None
    completed_day: Optional[int] = None
    worker_id: Optional[int] = None
    remaining_work: float = 0.0
    tile_id: str = ""
    container_id: str = ""
    input_units: int = 0
    failure_reason: str = ""


DEFAULT_METRICS = {
    "dwarf_days_alive":0, "food_consumed":0, "drinks_consumed":0,
    "water_consumed":0,"food_need_events":0,"drink_need_events":0,
    "food_unmet_dwarf_days":0,"hydration_unmet_dwarf_days":0,
    "food_produced":0,"drinks_produced":0,"plants_harvested":0,
    "seeds_recovered":0,"seeds_planted":0,"wood_gathered":0,"stone_mined":0,
    "barrels_made":0,"plants_brewed":0,"raw_food_spoiled":0,
    "material_spent":{},"jobs_completed":{},"jobs_started":{},
    "investments_completed":{},"actions_rejected":0,"actions_accepted":0,
    "raids":0,"hazards":0,"dead_original":0,"first_death_day":None,
    "deaths_by_cause":{},"worker_days":0,"idle_worker_days":0,
}


class SurvivalSimulator:
    """Gymnasium-compatible interface (uses no dependency on Gymnasium).

    `reset(seed, options)` -> (observation, info)
    `step(action)` -> (observation, reward, terminated, truncated, info)
    Actions can be dicts, strings or a list of <= max_actions_per_step actions.
    One step advances `config.decision_days` whole in-game days, unless ended.
    """
    def __init__(self, config: SimulationConfig | None = None):
        self.config = (config or make_config()).validate()
        self.rng = random.Random(self.config.seed)
        self.reset(seed=self.config.seed)

    def reset(self, *, seed=None, options=None):
        if options is not None:
            raw = self.config.as_dict()
            raw.update(options)
            self.config = SimulationConfig.from_dict(raw)
        if seed is None: seed = self.config.seed
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        c = self.config
        self.day = 0
        self.ticks = 0
        self.paused = True
        self.terminated = False
        self.truncated = False
        self.next_id = 1
        self.items: list[ItemBatch] = []
        self.containers: list[Container] = []
        self.dwarves: list[Dwarf] = []
        self.jobs: list[Job] = []
        self.farm: list[FarmTile] = []
        self.infrastructure = {"STILL":c.start_stills,"CARPENTER":c.start_carpenters,
                               "FOOD_STORAGE":c.start_food_storage_capacity,
                               "WATER_ACCESS":c.water_mode()!="none"}
        self.metrics = deepcopy(DEFAULT_METRICS)
        self.events = []
        self.daily = []
        self.action_log = []
        self.transitions = []
        self.land = deepcopy(EMBARKS[c.embark])
        self.land_reserves = {"trees":max(0,round(25*self.land["wood"]*ECONOMIES[c.economy])),
                              "stone":max(0,round(100*self.land["stone"])),
                              "wild_food":max(0,round(25*self.land["soil"]*ECONOMIES[c.economy]))}
        self.hazard_status = {"raids_seen":0,"recent_raid_day":None,"blight_days":0,"water_outage_days":0}
        self.first_death_cause = ""
        self._initialize_fort()
        self._record_daily()  # day 0 snapshot
        return self.observe(), {"seed":self.seed,"config":c.as_dict(),"model":"approximate_v0.2"}

    def _uid(self, prefix):
        u = f"{prefix}-{self.next_id:06d}"
        self.next_id += 1
        return u

    def _initialize_fort(self):
        c=self.config
        mult=ECONOMIES[c.economy]
        default={"FOOD":30,"PLANT":18,"SEEDS":14,"WOOD":8,"STONE":10,"drinks":60,"barrels":9}
        base=deepcopy(default)
        base.update(c.initial)
        if c.randomized_start:
            for key in default:
                if key not in c.initial:
                    base[key] = max(0, round(default[key]*mult*self.rng.uniform(0.55,1.45)))
        else:
            for key in default:
                if key not in c.initial: base[key] = max(0,round(default[key]*mult))
        base["WOOD"] = round(base["WOOD"] * self.land["wood"])
        base["STONE"] = round(base["STONE"] * self.land["stone"])
        self.add_item("FOOD","MEAT_OR_FISH",base["FOOD"])
        self.add_item("PLANT","MUSHROOM_HELMET_PLUMP",base["PLANT"])
        self.add_item("SEEDS","MUSHROOM_HELMET_PLUMP",base["SEEDS"])
        self.add_item("WOOD","WOOD",base["WOOD"])
        self.add_item("STONE","STONE",base["STONE"])
        # A brewable plant is also edible; raw food is disjoint.
        n_barrels=max(0,int(base["barrels"]))
        drink_left=max(0,int(base["drinks"]))
        for _ in range(n_barrels):
            amount=min(c.barrel_capacity,drink_left)
            drink_left-=amount
            self.containers.append(Container(id=self._uid("barrel"),capacity=c.barrel_capacity,
                                             content_type="DRINK" if amount else "",
                                             content_material="PLUMP_HELMET_WINE" if amount else "",amount=amount))
        if drink_left:
            # Never conjure drinks without physical capacity: overflow is dropped and logged.
            self._event("initial_drinks_unstored",units=drink_left)
        for i in range(c.population):
            sk={s:self.rng.randint(0,2) for s in SKILLS}
            sk[SKILLS[i%len(SKILLS)]] = 3+self.rng.randint(0,2)
            self.dwarves.append(Dwarf(id=90+i,name=f"Dwarf_{90+i}",skills=sk,
                                    hunger_clock=self.rng.uniform(0,0.9),
                                    drink_clock=self.rng.uniform(0,0.9)))
        for _ in range(c.start_farm_tiles):
            self.farm.append(FarmTile(id=self._uid("tile")))

    def _event(self, event_type, **data):
        if self.config.record_events:
            self.events.append({"day":self.day,"tick":self.ticks,"type":event_type,**data})

    def add_item(self, kind, material, quantity, *, accessible=True, forbidden=False, location="stockpile"):
        quantity=int(quantity)
        if quantity<0: raise ValueError("Cannot add negative items")
        if quantity==0: return
        # Merge stocks only if their accessibility/material/storage status matches.
        for b in self.items:
            if (b.type,b.material,b.accessible,b.forbidden,b.rotten,b.location,b.reserved)==(kind,material,accessible,forbidden,False,location,0):
                b.quantity+=quantity;return
        self.items.append(ItemBatch(id=self._uid("item"),type=kind,material=material,quantity=quantity,
                                    accessible=accessible,forbidden=forbidden,location=location))

    def stock(self, kind, material=None, *, usable=True):
        return sum(max(0,b.quantity-b.reserved) if usable else b.quantity for b in self.items
                   if b.type==kind and (material is None or b.material==material)
                   and (not usable or (b.accessible and not b.forbidden and not b.rotten)))

    def _take(self, kind, amount, material=None):
        amount=int(amount)
        if amount<0 or self.stock(kind,material)<amount: return False
        remaining=amount
        for b in self.items:
            if b.type!=kind or (material is not None and b.material!=material): continue
            if not b.accessible or b.forbidden or b.rotten: continue
            use=min(remaining,b.quantity-b.reserved)
            b.quantity-=use;remaining-=use
            if remaining==0:break
        self.items=[b for b in self.items if b.quantity>0]
        return True

    def drinks(self):
        return sum(x.amount for x in self.containers if x.accessible and not x.forbidden and x.content_type=="DRINK")

    def total_drinks(self):
        return sum(x.amount for x in self.containers if x.content_type=="DRINK")

    def empty_barrels(self):
        return sum(1 for x in self.containers if x.available)

    def _take_drink(self):
        candidates=[x for x in self.containers if x.amount>0 and x.accessible and not x.forbidden and x.content_type=="DRINK"]
        if not candidates:return False
        x=min(candidates,key=lambda y:y.amount)
        x.amount-=1
        if not x.amount:
            x.content_type="";x.content_material=""
            self._event("container_emptied",container_id=x.id)
        return True

    def _available_dwarves(self):
        a=[d for d in self.dwarves if d.alive and d.injury_days==0 and not d.current_job and d.fatigue<0.95]
        n=self.config.available_workers
        if n: a=[d for d in a if d.id<90+n]
        return a

    def _new_job(self, kind, *, quantity=1, priority=5, tile_id=""):
        j=Job(id=self._uid("job"),kind=kind,quantity=quantity,priority=priority,
              created_day=self.day,tile_id=tile_id)
        self.jobs.append(j)
        return j

    def _queued_jobs(self):return [j for j in self.jobs if j.status=="queued"]
    def _running_jobs(self):return [j for j in self.jobs if j.status=="running"]

    def apply_action(self, action):
        """Queue legal requests only. No time passes. Invalid actions are explicit."""
        if isinstance(action,str): action={"type":action}
        if not isinstance(action,dict):
            return self._reject("bad_action",action=repr(action))
        kind=str(action.get("type","")).upper()
        if kind=="WAIT":
            self.metrics["actions_accepted"]+=1;return {"accepted":True,"type":"WAIT"}
        if kind not in JOB_KINDS or kind in ("PLANT","HARVEST"):
            return self._reject("unknown_or_automatic_action",action=kind)
        try: quantity=int(action.get("quantity",1))
        except (TypeError, ValueError):return self._reject("invalid_quantity",action=kind)
        if quantity<1 or quantity>self.config.max_order_quantity:
            return self._reject("quantity_out_of_range",action=kind)
        if len(self._queued_jobs())+len(self._running_jobs())+quantity>self.config.max_pending_jobs:
            return self._reject("queue_full",action=kind)
        # Enforce bounded investment capacities including pending orders.
        if kind in ("BUILD_STILL","BUILD_CARPENTER"):
            name="STILL" if kind=="BUILD_STILL" else "CARPENTER"
            pending=sum(1 for j in self.jobs if j.status in ("queued","running") and j.kind==kind)
            if self.infrastructure[name]+pending+quantity>self.config.max_infrastructure:
                return self._reject("investment_capacity_limit",action=kind)
        if kind=="EXPAND_FARM":
            pending=sum(1 for j in self.jobs if j.status in ("queued","running") and j.kind==kind)
            if len(self.farm)+pending+quantity>self.config.max_farm_tiles:
                return self._reject("farm_capacity_limit",action=kind)
        # All actions explicitly enqueue jobs, even if resources later become available.
        for _ in range(quantity):
            pri={"BREW":2,"MAKE_BARREL":3,"EXPAND_FARM":5,"BUILD_STILL":4,
                 "BUILD_CARPENTER":4,"BUILD_STORAGE":5,"GATHER_WOOD":5,
                 "MINE_STONE":5,"GATHER_FOOD":6}[kind]
            self._new_job(kind,priority=pri)
        self.metrics["actions_accepted"]+=1
        return {"accepted":True,"type":kind,"orders_created":quantity}

    def _reject(self,reason,**kw):
        self.metrics["actions_rejected"]+=1
        self._event("invalid_action",reason=reason,**kw)
        return {"accepted":False,"reason":reason,**kw}

    def _auto_farm(self):
        if not self.config.farm_auto_plant:return
        for tile in self.farm:
            if tile.stage=="empty" and not tile.job_id and self.stock("SEEDS","MUSHROOM_HELMET_PLUMP")>0:
                tile.job_id=self._new_job("PLANT",priority=1,tile_id=tile.id).id
            if tile.stage=="ready" and not tile.job_id:
                tile.job_id=self._new_job("HARVEST",priority=0,tile_id=tile.id).id

    def _skill_for(self,kind):
        return {"PLANT":"grower","HARVEST":"grower","BREW":"brewer",
                "MAKE_BARREL":"carpenter","BUILD_STILL":"builder","BUILD_CARPENTER":"builder",
                "EXPAND_FARM":"builder","BUILD_STORAGE":"builder","GATHER_WOOD":"woodcutter",
                "MINE_STONE":"miner","GATHER_FOOD":"gatherer"}[kind]

    def _work_requirement(self,kind):
        c=self.config
        return {"PLANT":c.plant_days,"HARVEST":c.harvest_days,"BREW":c.brew_days,
                "MAKE_BARREL":c.barrel_days,"BUILD_STILL":c.build_days,
                "BUILD_CARPENTER":c.build_days,"EXPAND_FARM":c.build_days,
                "BUILD_STORAGE":c.build_days,"GATHER_WOOD":2.0,"MINE_STONE":2.5,
                "GATHER_FOOD":1.5}[kind]

    def _free_workshop_slots(self,kind):
        if kind=="BREW":workshop="STILL"
        elif kind=="MAKE_BARREL":workshop="CARPENTER"
        else:return 999
        running=sum(1 for j in self.jobs if j.status=="running" and j.kind==kind)
        return max(0,self.infrastructure[workshop]-running)

    def _start_job(self,j:Job,d:Dwarf):
        kind=j.kind;c=self.config
        if kind=="BREW":
            if self._free_workshop_slots(kind)<=0 or self.stock("PLANT","MUSHROOM_HELMET_PLUMP")<1:return False
            barrel=next((b for b in self.containers if b.available and b.capacity>=5),None)
            if barrel is None:return False
            units=min(5,self.stock("PLANT","MUSHROOM_HELMET_PLUMP"),barrel.capacity//5)
            if units<1:return False
            if not self._take("PLANT",units,"MUSHROOM_HELMET_PLUMP"):return False
            barrel.reserved_job=j.id;j.container_id=barrel.id;j.input_units=units
            self._spend("PLANT",units)
        elif kind=="MAKE_BARREL":
            if self._free_workshop_slots(kind)<=0 or not self._take("WOOD",1):return False
            self._spend("WOOD",1)
        elif kind in ("BUILD_STILL","BUILD_CARPENTER","BUILD_STORAGE"):
            cost={"BUILD_STILL":c.still_stone_cost,"BUILD_CARPENTER":c.carpenter_stone_cost,
                  "BUILD_STORAGE":c.storage_stone_cost}[kind]
            if not self._take("STONE",cost):return False
            self._spend("STONE",cost)
        elif kind=="EXPAND_FARM":
            if len(self.farm)>=c.max_farm_tiles or self.land["soil"]<=0:return False
            if not self._take("STONE",c.farm_stone_cost):return False
            self._spend("STONE",c.farm_stone_cost)
        elif kind=="PLANT":
            tile=next((t for t in self.farm if t.id==j.tile_id),None)
            if tile is None or tile.stage!="empty" or not self._take("SEEDS",1,"MUSHROOM_HELMET_PLUMP"):
                return False
            tile.stage="planting";self.metrics["seeds_planted"]+=1;self._spend("SEEDS",1)
        elif kind=="HARVEST":
            tile=next((t for t in self.farm if t.id==j.tile_id),None)
            if tile is None or tile.stage!="ready":return False
            tile.stage="harvesting"
        elif kind=="GATHER_WOOD":
            if self.land_reserves["trees"]<=0:return False
        elif kind=="MINE_STONE":
            if self.land_reserves["stone"]<=0:return False
        elif kind=="GATHER_FOOD":
            if self.land_reserves["wild_food"]<=0:return False
        else:return False
        j.status="running";j.worker_id=d.id;j.started_day=self.day
        j.remaining_work=self._work_requirement(kind)
        d.current_job=j.id
        self.metrics["jobs_started"][kind]=self.metrics["jobs_started"].get(kind,0)+1
        self._event("job_started",job_id=j.id,kind=kind,worker_id=d.id,input_units=j.input_units)
        return True

    def _spend(self,res,units):
        if units:
            m=self.metrics["material_spent"]
            m[res]=m.get(res,0)+units

    def _schedule(self):
        pending=sorted(self._queued_jobs(),key=lambda j:(j.priority,j.created_day,j.id))
        workers=self._available_dwarves()
        for j in pending:
            if not workers:break
            skill=self._skill_for(j.kind)
            ordered=sorted(workers,key=lambda d:(-d.skills.get(skill,0),d.fatigue,d.id))
            for d in ordered:
                if self._start_job(j,d):
                    workers.remove(d)
                    break

    def _finish_job(self,j,d):
        c=self.config;kind=j.kind
        j.status="completed";j.completed_day=self.day+1
        d.current_job="";j.worker_id=None
        self.metrics["jobs_completed"][kind]=self.metrics["jobs_completed"].get(kind,0)+1
        units=0
        if kind=="BREW":
            barrel=next(b for b in self.containers if b.id==j.container_id)
            if barrel.reserved_job !=j.id or barrel.amount:
                raise RuntimeError("Container reservation invariant violated")
            units=5*j.input_units
            barrel.amount=units
            barrel.content_type="DRINK";barrel.content_material="PLUMP_HELMET_WINE"
            barrel.reserved_job=""
            self.add_item("SEEDS","MUSHROOM_HELMET_PLUMP",j.input_units)
            self.metrics["drinks_produced"]+=units
            self.metrics["plants_brewed"]+=j.input_units
            self.metrics["seeds_recovered"]+=j.input_units
        elif kind=="MAKE_BARREL":
            self.containers.append(Container(id=self._uid("barrel"),capacity=c.barrel_capacity))
            self.metrics["barrels_made"]+=1;units=1
        elif kind=="PLANT":
            tile=next(t for t in self.farm if t.id==j.tile_id)
            tile.stage="growing";tile.job_id=""
            soil=max(.25,self.land["soil"])
            tile.days_to_harvest=max(1,round(c.crop_growth_days/soil))
            units=1
        elif kind=="HARVEST":
            tile=next(t for t in self.farm if t.id==j.tile_id)
            skill=d.skills.get("grower",0)
            lo=c.harvest_yield_min;hi=c.harvest_yield_max
            factor=ECONOMIES[c.economy]*max(.25,self.land["soil"])
            units=max(0,round((self.rng.randint(lo,hi)+skill*.2)*factor))
            if self.hazard_status["blight_days"]>0:units=max(0,units//2)
            self.add_item("PLANT","MUSHROOM_HELMET_PLUMP",units)
            tile.stage="empty";tile.job_id="";tile.yield_last=units
            self.metrics["plants_harvested"]+=units
            self.metrics["food_produced"]+=units
        elif kind=="BUILD_STILL":
            self.infrastructure["STILL"]+=1;units=1
        elif kind=="BUILD_CARPENTER":
            self.infrastructure["CARPENTER"]+=1;units=1
        elif kind=="BUILD_STORAGE":
            self.infrastructure["FOOD_STORAGE"]+=75;units=75
        elif kind=="EXPAND_FARM":
            self.farm.append(FarmTile(id=self._uid("tile")));units=1
        elif kind=="GATHER_WOOD":
            units=min(self.land_reserves["trees"],max(1,round(self.land["wood"]*self.rng.uniform(1,3))))
            self.land_reserves["trees"]-=units
            self.add_item("WOOD","WOOD",units)
            self.metrics["wood_gathered"]+=units
        elif kind=="MINE_STONE":
            units=min(self.land_reserves["stone"],max(1,round(self.land["stone"]*self.rng.uniform(1,3))))
            self.land_reserves["stone"]-=units
            self.add_item("STONE","STONE",units)
            self.metrics["stone_mined"]+=units
        elif kind=="GATHER_FOOD":
            units=min(self.land_reserves["wild_food"],max(1,round(self.land["soil"]*self.rng.uniform(1,3))))
            self.land_reserves["wild_food"]-=units
            self.add_item("FOOD","FORAGED",units)
            self.metrics["food_produced"]+=units
        if kind in INVESTMENT_KINDS:
            v=self.metrics["investments_completed"]
            v[kind]=v.get(kind,0)+1
        self._event("job_completed",job_id=j.id,kind=kind,worker_id=d.id,output_units=units)

    def _work_day(self):
        diff=DIFFICULTIES[self.config.difficulty]
        # Every dwarf can do at most one job per day; workshops also have slot limits.
        self._auto_farm()
        self._schedule()
        for d in self.dwarves:
            if not d.alive:continue
            if d.injury_days>0:d.injury_days-=1
            if not d.current_job:
                d.fatigue=max(0.,d.fatigue-.16)
                self.metrics["idle_worker_days"]+=1
                continue
            j=next((j for j in self.jobs if j.id==d.current_job),None)
            if j is None or j.status!="running":
                d.current_job="";continue
            skill=d.skills.get(self._skill_for(j.kind),0)
            efficiency=diff["labor"]*(1.0+.12*skill)*(1-.35*d.fatigue)*(1-.2*d.stress)
            if d.water_only_days>0: efficiency*=max(0.6,1-self.config.hydration_water_work_penalty)
            j.remaining_work-=max(.10,efficiency)
            self.metrics["worker_days"]+=1
            d.fatigue=min(1.,d.fatigue+.08)
            if j.remaining_work<=0:self._finish_job(j,d)

    def _grow_day(self):
        for t in self.farm:
            if t.stage=="growing":
                t.days_to_harvest-=1
                if t.days_to_harvest<=0:
                    t.stage="ready"
                    self._event("crop_ready",tile_id=t.id)

    def _take_food(self):
        if self._take("FOOD",1):return "FOOD"
        if self._take("PLANT",1,"MUSHROOM_HELMET_PLUMP"):
            self.add_item("SEEDS","MUSHROOM_HELMET_PLUMP",1)
            self.metrics["seeds_recovered"]+=1
            return "PLANT"
        return ""

    def _kill(self,d,cause):
        if not d.alive:return
        d.alive=False;d.cause_of_death=cause;d.health=0.0
        if d.current_job:
            j=next((j for j in self.jobs if j.id==d.current_job),None)
            if j and j.status=="running":
                # A running job is requeued with its material reservation retained.
                # A replacement worker can finish it without duplicating inputs.
                j.status="waiting_worker";j.worker_id=None
            d.current_job=""
        self.metrics["dead_original"]+=int(d.original)
        causes=self.metrics["deaths_by_cause"]
        causes[cause]=causes.get(cause,0)+1
        if d.original and self.metrics["first_death_day"] is None:
            self.metrics["first_death_day"]=self.day+1
            self.first_death_cause=cause
        self._event("dwarf_died",dwarf_id=d.id,cause=cause)

    def _water_capacity(self):
        mode=self.config.water_mode()
        if mode=="none" or self.hazard_status["water_outage_days"]>0:return 0
        if mode=="abundant":return 10000
        return self.config.starting_water_capacity_per_day

    def _consume_day(self):
        c=self.config; demand=7/DAYS_PER_SEASON*DIFFICULTIES[c.difficulty]["demand"]
        water_left=self._water_capacity()
        survivors=list(d for d in self.dwarves if d.alive)
        self.metrics["dwarf_days_alive"]+=sum(1 for d in survivors if d.original)
        for d in survivors:
            d.hunger_clock+=demand;d.drink_clock+=demand
            if d.hunger_clock>=1:
                self.metrics["food_need_events"]+=1
                meal=self._take_food()
                if meal:
                    self.metrics["food_consumed"]+=1
                    self._event("food_consumed",dwarf_id=d.id,resource=meal,units=1)
                    d.hunger_clock=max(0,d.hunger_clock-1)
                    d.hunger_days=0;d.last_meal_day=self.day
                else:
                    d.hunger_days+=1;self.metrics["food_unmet_dwarf_days"]+=1
                    self._event("food_unmet",dwarf_id=d.id)
                    d.stress=min(1,d.stress+.025)
                    d.health=max(0.05,d.health-.012)
            if d.drink_clock>=1:
                self.metrics["drink_need_events"]+=1
                if self._take_drink():
                    self.metrics["drinks_consumed"]+=1
                    self._event("drink_consumed",dwarf_id=d.id,source="alcohol",units=1)
                    d.drink_clock=max(0,d.drink_clock-1)
                    d.thirst_days=0;d.last_drink_day=self.day;d.water_only_days=max(0,d.water_only_days-1)
                elif water_left>0:
                    water_left-=1
                    self.metrics["water_consumed"]+=1
                    self._event("drink_consumed",dwarf_id=d.id,source="water",units=1)
                    d.drink_clock=max(0,d.drink_clock-1)
                    d.thirst_days=0;d.last_drink_day=self.day;d.water_only_days+=1
                    d.stress=min(1,d.stress+.007)
                else:
                    d.thirst_days+=1
                    self.metrics["hydration_unmet_dwarf_days"]+=1
                    self._event("hydration_unmet",dwarf_id=d.id)
                    d.stress=min(1,d.stress+.05)
                    d.health=max(0.05,d.health-.025)
            else:
                d.stress=max(0,d.stress-.0015)
            if not d.hunger_days and not d.thirst_days:
                d.health=min(1.0,d.health+.004)
            death_scale=DIFFICULTIES[c.difficulty]["survival"]
            if d.thirst_days>=math.ceil(c.thirst_death_days*death_scale):self._kill(d,"dehydration")
            elif d.hunger_days>=math.ceil(c.hunger_death_days*death_scale):self._kill(d,"starvation")

    def _spoil_day(self):
        c=self.config
        stock=self.stock("FOOD",usable=False)+self.stock("PLANT",usable=False)
        over_capacity=stock>self.infrastructure["FOOD_STORAGE"]
        p=c.raw_spoilage_probability_per_day*(3 if over_capacity else 1)
        if not p:return
        for b in self.items:
            if b.type not in ("FOOD","PLANT") or b.quantity<=0 or b.rotten or not b.accessible:continue
            lost=sum(1 for _ in range(b.quantity) if self.rng.random()<p)
            if lost:
                b.quantity-=lost
                self.metrics["raw_food_spoiled"]+=lost
                self._event("food_spoiled",resource=b.type,material=b.material,units=lost)
        self.items=[b for b in self.items if b.quantity>0]

    def _hazards_day(self):
        c=self.config
        # Very simple finite site regeneration; not detailed ecosystem simulation.
        if self.day>0 and self.day%DAYS_PER_SEASON==0:
            self.land_reserves["wild_food"]+=max(0,round(8*self.land["soil"]*ECONOMIES[c.economy]))
            self.land_reserves["trees"]+=max(0,round(2*self.land["wood"]))
            self._event("natural_resources_regenerated",reserves=deepcopy(self.land_reserves))
        if self.hazard_status["blight_days"]>0:self.hazard_status["blight_days"]-=1
        if self.hazard_status["water_outage_days"]>0:self.hazard_status["water_outage_days"]-=1
        diff=DIFFICULTIES[c.difficulty]
        # Small weather risk: intentional approximation; no detailed climate physics.
        if c.embark!="convenient" and self.rng.random()<.25/ DAYS_PER_YEAR*diff["hazard"]:
            self.metrics["hazards"]+=1
            if self.rng.random()<.6:
                self.hazard_status["blight_days"]=self.rng.randint(5,16)
                self._event("crop_blight",days=self.hazard_status["blight_days"])
            else:
                self.hazard_status["water_outage_days"]=self.rng.randint(2,10)
                self._event("water_outage",days=self.hazard_status["water_outage_days"])
        raid_rate=ENEMIES[c.enemies]*self.land["hazard"]*diff["hazard"]/DAYS_PER_YEAR
        if self.rng.random()<min(1,raid_rate):
            self.metrics["raids"]+=1
            self.hazard_status["raids_seen"]+=1
            self.hazard_status["recent_raid_day"]=self.day
            self._event("enemy_raid",enemies=c.enemies)
            alive=[d for d in self.dwarves if d.alive]
            if alive:
                target=self.rng.choice(alive)
                if self.rng.random()<min(.85,c.raids_fatality_base*diff["hazard"]):
                    self._kill(target,"enemy_attack")
                else:
                    target.injury_days=max(target.injury_days,self.rng.randint(3,12))
                    if target.current_job:
                        interrupted=next((j for j in self.jobs if j.id==target.current_job),None)
                        if interrupted and interrupted.status=="running":
                            interrupted.status="waiting_worker";interrupted.worker_id=None
                        target.current_job=""
                    target.stress=min(1,target.stress+.22)
                    target.health=max(.05,target.health-.3)
                    self._event("dwarf_injured",dwarf_id=target.id)
            if self.rng.random()<.30 and self.stock("FOOD")>0:
                lost=min(self.stock("FOOD"),self.rng.randint(1,4))
                self._take("FOOD",lost);self._event("raid_food_loss",units=lost)

    def _recover_unstaffed_jobs(self):
        # Death/injury must not leak an occupied slot or resource reservation.
        for j in self.jobs:
            if j.status!="waiting_worker":continue
            workers=self._available_dwarves()
            if not workers:continue
            skill=self._skill_for(j.kind)
            d=max(workers,key=lambda d:d.skills.get(skill,0))
            j.status="running";j.worker_id=d.id;d.current_job=j.id
            self._event("job_resumed",job_id=j.id,worker_id=d.id)

    def _day(self):
        if self.terminated or self.truncated:return 0
        self._recover_unstaffed_jobs()
        self._work_day()
        self._grow_day()
        self._consume_day()
        self._spoil_day()
        self._hazards_day()
        self.day+=1
        # Keep the recent job list bounded; audit history is in events/metrics.
        if self.day%28==0:
            self.jobs=[j for j in self.jobs if j.status!="completed" or (j.completed_day is not None and self.day-j.completed_day<28)]
        self.ticks=self.day*TICKS_PER_DAY
        self.terminated=any(not d.alive and d.original for d in self.dwarves)
        self.truncated=self.day>=self.config.horizon_days and not self.terminated
        self._record_daily()
        return int(not self.terminated)

    def step(self,action):
        if self.terminated or self.truncated:raise RuntimeError("Episode ended; call reset()")
        before=self.observe()
        if not isinstance(action,list):actions=[action]
        else:actions=action
        feedback=[]
        if len(actions)>self.config.max_actions_per_step:
            feedback=[self._reject("too_many_actions",amount=len(actions))]
        else:
            for a in actions:feedback.append(self.apply_action(a))
        if self.config.record_actions:
            self.action_log.append({"day":self.day,"ticks":self.ticks,"actions":deepcopy(actions),"responses":feedback})
        reward=0
        for _ in range(self.config.decision_days):
            if self.terminated or self.truncated:break
            reward+=self._day()
        after=self.observe()
        info={"action_results":feedback,"simulated_days":self.day,"tick":self.ticks}
        if self.config.record_transitions:
            self.transitions.append({"observation":before,"action":deepcopy(actions),"reward":float(reward),
                                     "next_observation":after,"terminated":self.terminated,
                                     "truncated":self.truncated,"info":deepcopy(info)})
        return after,float(reward),self.terminated,self.truncated,info

    def advance_ticks(self,n):
        """Compatibility utility: advances *whole days only*; exact sub-day emulation unsupported."""
        if not isinstance(n,int) or n<0 or n%TICKS_PER_DAY:
            raise ValueError("Only nonnegative multiples of 1200 ticks supported by the day-level simulator")
        reward=0
        for _ in range(n//TICKS_PER_DAY):
            if self.terminated or self.truncated:break
            reward+=self._day()
        return reward

    def observe(self):
        original=[d for d in self.dwarves if d.original]
        living=[d for d in self.dwarves if d.alive]
        item_types=sorted({b.type for b in self.items}|set(("FOOD","PLANT","SEEDS","WOOD","STONE")))
        inv={typ:{"total":self.stock(typ,usable=False),"available":self.stock(typ),
                  "reserved":sum(b.reserved for b in self.items if b.type==typ),
                  "inaccessible":sum(b.quantity for b in self.items if b.type==typ and not b.accessible),
                  "forbidden":sum(b.quantity for b in self.items if b.type==typ and b.forbidden),
                  "rotten":sum(b.quantity for b in self.items if b.type==typ and b.rotten),
                  "materials":{m:sum(b.quantity for b in self.items if b.type==typ and b.material==m)
                               for m in sorted({b.material for b in self.items if b.type==typ})}}
             for typ in item_types}
        containers={"total":len(self.containers),"occupied":sum(x.amount>0 for x in self.containers),
                    "empty_available":self.empty_barrels(),
                    "reserved":sum(bool(x.reserved_job) for x in self.containers),
                    "inaccessible":sum(not x.accessible or x.forbidden for x in self.containers),
                    "drink_units_total":self.total_drinks(),"drink_units_accessible":self.drinks(),
                    "capacity_total":sum(x.capacity for x in self.containers),
                    "capacity_occupied":sum(x.amount for x in self.containers),
                    "containers":[{"id":x.id,"kind":x.kind,"material":x.material,"capacity":x.capacity,
                                   "content_type":x.content_type,"content_material":x.content_material,
                                   "amount":x.amount,"accessible":x.accessible,"forbidden":x.forbidden,
                                   "reserved_job":x.reserved_job} for x in self.containers]}
        queued=self._queued_jobs();running=self._running_jobs()
        counts=lambda group:{kind:sum(j.kind==kind for j in group) for kind in JOB_KINDS if any(j.kind==kind for j in group)}
        pending={"STILL":sum(j.kind=="BUILD_STILL" and j.status in ("queued","running","waiting_worker") for j in self.jobs),
                 "CARPENTER":sum(j.kind=="BUILD_CARPENTER" and j.status in ("queued","running","waiting_worker") for j in self.jobs),
                 "FARM":sum(j.kind=="EXPAND_FARM" and j.status in ("queued","running","waiting_worker") for j in self.jobs)}
        return {
            "time":{"absolute_ticks":self.ticks,"day":self.day,"year":1+self.ticks//TICKS_PER_YEAR,
                    "year_tick":self.ticks%TICKS_PER_YEAR,"day_of_year":self.day%DAYS_PER_YEAR,
                    "month":1+(self.day%DAYS_PER_YEAR)//DAYS_PER_MONTH,
                    "season":1+(self.day%DAYS_PER_YEAR)//DAYS_PER_SEASON},
            "population":{"original_ids":[d.id for d in original],"original_alive":sum(d.alive for d in original),
                          "alive":len(living),"all":[{"id":d.id,"name":d.name,"alive":d.alive,
                            "original":d.original,"cause_of_death":d.cause_of_death} for d in self.dwarves]},
            "needs":{"dwarves":[{"id":d.id,"hunger_days":d.hunger_days,"thirst_days":d.thirst_days,
                   "hunger_clock":round(d.hunger_clock,4),"drink_clock":round(d.drink_clock,4),
                   "fatigue":round(d.fatigue,3),"stress":round(d.stress,3),"health":round(d.health,3),
                   "injury_days":d.injury_days,"water_only_days":d.water_only_days} for d in self.dwarves],
                   "food_unmet_dwarf_days":self.metrics["food_unmet_dwarf_days"],
                   "hydration_unmet_dwarf_days":self.metrics["hydration_unmet_dwarf_days"]},
            "inventory":inv,
            "storage":{**containers,"food_stockpile_capacity":self.infrastructure["FOOD_STORAGE"],
                       "food_units_stored":self.stock("FOOD",usable=False)+self.stock("PLANT",usable=False)},
            "infrastructure":{"completed":{"STILL":self.infrastructure["STILL"],
                               "CARPENTER":self.infrastructure["CARPENTER"],"FARM_TILES":len(self.farm)},
                              "pending":pending,"food_stockpile_capacity":self.infrastructure["FOOD_STORAGE"]},
            "labor":{"available_workers":len(self._available_dwarves()),"working":sum(bool(d.current_job) for d in living),
                     "injured":sum(d.injury_days>0 for d in living),
                     "workers":[{"id":d.id,"job":d.current_job,"skills":d.skills,
                                "fatigue":round(d.fatigue,3),"injury_days":d.injury_days} for d in living]},
            "production":{"queued":counts(queued),"running":counts(running),
                          "completed_cumulative":deepcopy(self.metrics["jobs_completed"]),
                          "jobs":[{"id":j.id,"kind":j.kind,"status":j.status,"worker_id":j.worker_id,
                                   "work_remaining":round(j.remaining_work,3),"quantity":j.quantity,
                                   "created_day":j.created_day} for j in self.jobs if j.status!="completed"]},
            "agriculture":{"tiles_total":len(self.farm),
                           "tiles_by_stage":{st:sum(t.stage==st for t in self.farm)
                                              for st in ("empty","planting","growing","ready","harvesting")},
                           "crop":"MUSHROOM_HELMET_PLUMP","seeds_available":self.stock("SEEDS"),
                           "harvested_cumulative":self.metrics["plants_harvested"],
                           "tiles":[{"id":t.id,"stage":t.stage,"days_to_harvest":t.days_to_harvest,
                                     "yield_last":t.yield_last} for t in self.farm]},
            "environment":{"embark":self.config.embark,"difficulty":self.config.difficulty,
                           "economy":self.config.economy,"enemies":self.config.enemies,
                           "soil_factor":self.land["soil"],"wood_factor":self.land["wood"],
                           "stone_factor":self.land["stone"],"water_mode":self.config.water_mode(),
                           "water_accessible":self._water_capacity()>0,
                           "water_capacity_per_day":self._water_capacity(),
                           "hazards":deepcopy(self.hazard_status),
                           "natural_reserves":deepcopy(self.land_reserves)},
            "status":{"paused":self.paused,"terminated":self.terminated,"truncated":self.truncated,
                      "first_death_day":self.metrics["first_death_day"]},
        }

    def _record_daily(self):
        if not self.config.record_daily:return
        self.daily.append({"day":self.day,"absolute_ticks":self.ticks,
                           "year":1+self.ticks//TICKS_PER_YEAR,"year_tick":self.ticks%TICKS_PER_YEAR,
                           "original_alive":sum(d.alive and d.original for d in self.dwarves),
                           "population_alive":sum(d.alive for d in self.dwarves),
                           "food":self.stock("FOOD")+self.stock("PLANT"),"raw_food":self.stock("FOOD"),
                           "plants":self.stock("PLANT"),"seeds":self.stock("SEEDS"),
                           "drinks":self.drinks(),"wood":self.stock("WOOD"),"stone":self.stock("STONE"),
                           "empty_barrels":self.empty_barrels(),"barrels_total":len(self.containers),
                           "stills":self.infrastructure["STILL"],"carpenters":self.infrastructure["CARPENTER"],
                           "farm_tiles":len(self.farm),"jobs_queued":len(self._queued_jobs()),
                           "jobs_running":len(self._running_jobs()),
                           "food_consumed_total":self.metrics["food_consumed"],
                           "drink_consumed_total":self.metrics["drinks_consumed"],
                           "water_consumed_total":self.metrics["water_consumed"],
                           "food_unmet_total":self.metrics["food_unmet_dwarf_days"],
                           "hydration_unmet_total":self.metrics["hydration_unmet_dwarf_days"],
                           "dwarf_days_alive":self.metrics["dwarf_days_alive"]})

    def report(self):
        m=deepcopy(self.metrics)
        initial=len([d for d in self.dwarves if d.original])
        denom=max(1,m["dwarf_days_alive"])
        m["empirical_food_per_dwarf_day"]=m["food_consumed"]/denom
        m["requested_food_events_per_dwarf_day"]=m["food_need_events"]/denom
        m["requested_drink_events_per_dwarf_day"]=m["drink_need_events"]/denom
        m["empirical_drink_per_dwarf_day"]=m["drinks_consumed"]/denom
        m["empirical_hydration_per_dwarf_day"]=(m["drinks_consumed"]+m["water_consumed"])/denom
        m["survival_fraction_end"]=sum(d.alive and d.original for d in self.dwarves)/initial
        m["first_death_or_horizon_days"]=m["first_death_day"] or self.day
        m["survival_objective_days"]=m["first_death_or_horizon_days"]
        m["alive_at_end"]=sum(d.alive and d.original for d in self.dwarves)
        m["food_unmet_rate"]=m["food_unmet_dwarf_days"]/denom
        m["hydration_unmet_rate"]=m["hydration_unmet_dwarf_days"]/denom
        m["all_original_alive_at_horizon"]=bool(self.truncated and m["alive_at_end"]==initial)
        return {"meta":{"model":"survival_economy_approximation","version":"0.2.0",
                         "not_dwarf_fortress":"This is not actual Dwarf Fortress or a validated substitute.",
                         "assumptions":{"tick_clock":"documented 1200 ticks/day, 336 days/year",
                                        "demand":"approximate 7 food and 7 drink per dwarf per season (84 days)",
                                        "brewing":"5 drink units per plant unit; one container per batch",
                                        "other":"uncalibrated construction/labor/health/raid/spoilage rules"},
                         "seed":self.seed,"config":self.config.as_dict()},
                "outcome":{"reason":"first_death" if self.terminated else "horizon" if self.truncated else "partial",
                           "completed_days":self.day,"absolute_ticks":self.ticks,
                           "first_death_cause":self.first_death_cause},
                "metrics":m,"final_state":self.observe(),
                "event_counts":{k:sum(e["type"]==k for e in self.events)
                                for k in sorted({e["type"] for e in self.events})},
                "run_artifacts":{"daily_rows":len(self.daily),"event_rows":len(self.events),
                                 "tracking_enabled":{"events":self.config.record_events,
                                    "daily":self.config.record_daily,"transitions":self.config.record_transitions,
                                    "actions":self.config.record_actions},
                                 "actions":len(self.action_log),"transitions":len(self.transitions)}}

    def snapshot(self):
        return {"format_version":1,"config":self.config.as_dict(),"seed":self.seed,
                "rng":[self.rng.getstate()[0],list(self.rng.getstate()[1]),self.rng.getstate()[2]],
                "day":self.day,"ticks":self.ticks,"paused":self.paused,
                "terminated":self.terminated,"truncated":self.truncated,"next_id":self.next_id,
                "land":deepcopy(self.land),"land_reserves":deepcopy(self.land_reserves),
                "infrastructure":deepcopy(self.infrastructure),
                "items":[asdict(x) for x in self.items],
                "containers":[asdict(x) for x in self.containers],
                "dwarves":[asdict(x) for x in self.dwarves],
                "jobs":[asdict(x) for x in self.jobs],"farm":[asdict(x) for x in self.farm],
                "metrics":deepcopy(self.metrics),"events":deepcopy(self.events),
                "daily":deepcopy(self.daily),"action_log":deepcopy(self.action_log),
                "transitions":deepcopy(self.transitions),
                "hazard_status":deepcopy(self.hazard_status),"first_death_cause":self.first_death_cause}

    @classmethod
    def from_snapshot(cls,data):
        if data.get("format_version")!=1:raise ValueError("unsupported simulation snapshot format")
        self=cls.__new__(cls)
        self.config=SimulationConfig.from_dict(data["config"])
        self.seed=data["seed"]
        self.rng=random.Random()
        s=data["rng"]
        self.rng.setstate((s[0],tuple(s[1]),s[2]))
        for k in ("day","ticks","paused","terminated","truncated","next_id","land","land_reserves",
                  "infrastructure","metrics","events","daily","action_log","transitions","hazard_status","first_death_cause"):
            setattr(self,k,deepcopy(data[k]))
        for name,cl in (("items",ItemBatch),( "containers",Container),("dwarves",Dwarf),
                        ("jobs",Job),("farm",FarmTile)):
            setattr(self,name,[cl(**x) for x in data[name]])
        return self

    def save(self,path):
        p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(self.snapshot(),indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

    @classmethod
    def load(cls,path):
        return cls.from_snapshot(json.loads(Path(path).read_text(encoding="utf-8")))
