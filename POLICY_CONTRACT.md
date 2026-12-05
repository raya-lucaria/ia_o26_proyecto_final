# Shared policy contract v0.2

This specification is shared by all AI strategy tracks. No policy may import private simulator internals or change scoring/initial state during evaluation.

## Environment

```python
from dwarf_sim import make_config, SurvivalSimulator
cfg = make_config("convenient", years=1, seed=42)
env = SurvivalSimulator(cfg)
observation, info = env.reset(seed=42)
next_observation, reward, terminated, truncated, info = env.step(action)
```

`reward` is the number of whole simulated days in the step during which **all original dwarves survive to the end of that day**. The primary objective is the time until first death, capped at the horizon. The independent final report contains `survival_objective_days`, `first_death_day`, `dwarf_days_alive` and shortage metrics. An agent must not modify the primary reward to suit its algorithm.

`terminated`: a tracked original dwarf died. `truncated`: scenario's duration reached without first death. The step is forbidden once either is true until `reset` is called. One step advances `decision_days` days (default 1). The simulator's internal day is a multiple of 1200 *simulated ticks*; sub-day interaction isn't implemented.

## Observation keys

```text
observation
├── time: absolute_ticks, day, year, year_tick, day_of_year, month, season
├── population: original_ids, original_alive, alive, all [{id,name,alive,cause_of_death,...}]
├── needs: dwarves [{id,hunger_days,thirst_days,hunger_clock,drink_clock,
│                   fatigue,stress,health,injury_days,water_only_days}], shortage counters
├── inventory: item_type -> {total,available,reserved,inaccessible,forbidden,rotten,
│                          materials:{material:quantity}}
├── storage: total, occupied, empty_available, reserved, inaccessible,
│            drink_units_total, drink_units_accessible, capacity_total,
│            capacity_occupied, containers:[{id,kind,material,capacity,...}],
│            food_stockpile_capacity, food_units_stored
├── infrastructure: completed {STILL,CARPENTER,FARM_TILES}, pending {STILL,CARPENTER,FARM},
│                   food_stockpile_capacity
├── labor: available_workers, working, injured, workers:[{id,job,skills,fatigue,...}]
├── production: queued, running, completed_cumulative, jobs:[{id,kind,status,worker_id,...}]
├── agriculture: tiles_total, tiles_by_stage, crop, seeds_available, harvested_cumulative, tiles
├── environment: embark,difficulty,economy,enemies,soil_factor,wood_factor,stone_factor,
│                water_mode,water_accessible,water_capacity_per_day,hazards,natural_reserves
└── status: paused,terminated,truncated,first_death_day
```

Each policy should use ONLY fields the real-game adapter can eventually expose. The complete simulator observation has some internal information (e.g. crop timers) that may not be observable in actual DF; hide or coarsen those fields before serious sim-to-game transfer studies.

## Action schema

The `act` method returns a dict or a list of dicts. Bounded list length = `max_actions_per_step` (default 6).

| Type | Quantity | Outcome |
|---|---:|---|
| `WAIT` | N/A | Time advances normally |
| `BREW` | Number of work orders | Reserve suitable container and use plump helmets when a worker starts job |
| `MAKE_BARREL` | Number of work orders | Consume available logs and work time; adds empty barrels on completion |
| `BUILD_STILL` | Number of construction jobs | Adds completed Still only after work finishes |
| `BUILD_CARPENTER` | Number of construction jobs | Adds completed Carpenter only after work finishes |
| `EXPAND_FARM` | Tiles to add | Adds new farm tiles after construction work |
| `BUILD_STORAGE` | Units of 75-capacity upgrades | Adds food stockpile capacity |
| `GATHER_WOOD` | Work orders | Gathers logs (simplified terrain multiplier) |
| `MINE_STONE` | Work orders | Mines stone |
| `GATHER_FOOD` | Work orders | Gathers other edible food |

`quantity` defaults to 1, integer 1..`max_order_quantity` (default 30). Orders may queue without immediate prerequisites, but starting a job requires actual available inputs and workshop slots. Illegal actions return a rejection in `info['action_results']` and are logged. No direct control of individual movement, military units or arbitrary resource spawning.

## Policy methods

```python
class Policy:
    def reset(self, observation, config):
        """Called before a new evaluation run; restore internal model/RNN/GA state."""
        pass

    def act(self, observation):
        """Return action dict or list of action dicts."""
        return {"type": "WAIT"}

    def observe_transition(self, observation, action, reward,
                           next_observation, terminated, truncated, info):
        """Optional callback; training policies can update parameters here."""
        pass
```

A custom module is addressed as `module.path:ClassName`. Install any strategy-specific ML dependencies in that teammate's virtual environment. The simulation runner does not depend on ML frameworks.

## Evaluation integrity

- Same simulator commit, mechanics, scenario collection, evaluation seeds, decision intervals and metrics for every competitor.
- Separate training and validation/test seeds. Don't tune on the final test set.
- Log CPU/wall-time plus survival; performance of model inference is part of the comparison.
- Each policy can generate its own training transitions, but must not access the test scenario's hidden random future.
- Final policy must be frozen for evaluation; a genetic optimizer should not use evaluation results to adjust candidate genes.
- When testing in the real game, the integration adapter must preserve shared semantics and explicitly report missing/unsupported actions.


### Same contract, different engines

The simulator implements this Python policy protocol now. A future adapter for **real Dwarf Fortress + DFHack** must implement the same protocol and validate its observable feature subset, but has not been implemented here. The `dfhack_run.py` helper is a restricted simulated command vocabulary, **not** that adapter.
