# Shared policy contract v0.2

## Portable policy boundary (v1)

The original `SurvivalSimulator` observation below remains the internal training contract. For a policy intended to transfer, use `dwarf_sim.portable.PortableEnvironment`: `reset(*, seed=None) -> (observation, info)`, `observe() -> observation`, and `step(action) -> (observation, reward, terminated, truncated, info)`. `PortableSimulator` implements this around the existing simulator without changing its mechanics. `ReadOnlyDFHack` converts a recorded snapshot or calls the live read-only probe; its `reset` and `step` intentionally raise `NotImplementedError` until safe save reset, time control and ordinary order execution are verified on an authorized disposable fortress.

The portable observation is a JSON-compatible dictionary:

| Path | Meaning | Unavailable representation |
|---|---|---|
| `schema_version`, `source` | Version 1; `simulator_projection` or `real_dfhack_read_only` | Required |
| `time.year`, `time.year_tick` | Current DF year and year-relative tick | Required for loaded fort |
| `time.absolute_ticks` | Absolute clock | Always `null`; no live rollover verified |
| `population.current_citizen_ids` | Currently living citizen IDs | Required |
| `population.original_ids`, `original_alive` | Embark cohort and survival | `null`; baseline is not proven embark cohort |
| `inventory.by_type.TYPE.total_units`, `unflagged_units` | All item stacks by DF item type; unflagged excludes forbidden, in-job and rotten | `by_type: null` for partial captures; unflagged does not prove access |
| `inventory.accessible_units` | Path-accessible usable stock | `null` |
| `storage.barrels_total`, `empty_unflagged_barrels`, `drink_units_total` | Direct counts from item records | `null` for partial captures |
| `storage.drink_units_accessible` | Path-accessible drink stock | `null` |
| `production.queued_orders` | Raw DFHack manager orders when recorded | `null` in simulator projection; orders are not job completion |
| `production.ongoing_jobs`, `completed_jobs`, `infrastructure.workshops` | Job and workshop details | `null` until reliable probe support |
| `status.paused` | Observed pause state | Required |
| `supported_actions` | Boolean map for WAIT, BREW, MAKE_BARREL | Required |
| `unavailable` | Names of fields/capabilities not observed | Required list |

`null` means unknown or unsupported, never zero. A recorded excerpt has `items_partial: true`, so no inventory total is calculated from its selected items. The simulator projects the same limited schema, including the same `null` fields; it does not expose hidden simulator needs or future crop timers through this boundary.

Portable actions are `{"type":"WAIT"}`, `{"type":"BREW","quantity":N}`, or `{"type":"MAKE_BARREL","quantity":N}`, with integer `N` from 1 to 30 (default 1), or a list of at most six such actions. WAIT has quantity 1 only. `validate_action` rejects invalid shapes and unsupported actions. The simulator adapter supports all three; WAIT advances one configured simulator decision interval. The real read-only adapter advertises WAIT as a **no-op policy decision**, but has no `step` implementation; BREW and MAKE_BARREL are unsupported and never sent to DFHack. An order being queued would not establish completion.

`PortableThresholdPolicy` is the included transfer-oriented threshold example. It reads only this schema, chooses BREW or MAKE_BARREL when supported and indicated by unflagged stock, and otherwise chooses WAIT. It does not claim game access or successful production. The existing `ThresholdPolicy` below remains unchanged for the full simulator observation.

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
