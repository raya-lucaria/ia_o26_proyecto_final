# Model card — survival economy v0.2

## Scope

This is a **small, approximate stochastic simulation** of the inventory/production constraints governing the survival of an initially fixed set of dwarves. It is not a complete or validated reproduction of Dwarf Fortress 53.17. It is designed for **algorithm prototyping**, deterministic software tests and comparing policies under an agreed controlled approximation.

The current state covers the user-requested categories: time, original population/individual status, hunger/thirst/fatigue/stress/injuries, item type/material/quantity/availability, container capacity/occupancy/accessibility, completed/pending infrastructure, labor skills/jobs and worker availability, work-order queue and completed jobs, seeds/farm tiles/crop stages/yields, water access and simplified hazards.

## Mechanics with documentary support

| Mechanic | Simulator interpretation | Confidence |
|---|---|---|
| Time | 1 day = 1200 ticks; 28 days/month; 12 months/year = 403200 ticks/year | Dwarf Fortress Wiki [Time](https://dwarffortresswiki.org/index.php/Time) |
| Typical demand | Approximately 7 food and 7 drink units per dwarf per season of 84 days | Dwarf Fortress Wiki [Farm size calculations](https://dwarffortresswiki.org/index.php/Farm_size_calculations); approximate average, not exact per-dwarf timing |
| Plump helmets | Farmable edible/brewable plant with seed recovery from raw use and brewing | [Farming](https://dwarffortresswiki.org/index.php/Farming), actual version's local plant raws still need verification |
| Brewing conversion | Input plant stack size multiplied by 5 in drink output | [Farm size calculations](https://dwarffortresswiki.org/index.php/Farm_size_calculations) |
| Brewing prerequisites | Still, plants, available suitable food-storage container, eligible labor | [Still](https://dwarffortresswiki.org/index.php/Still), DFHack local source evidence from team branch |

## Uncalibrated / simplified mechanics

| Mechanic | v0.2 implementation | Required empirical validation |
|---|---|---|
| Food/drink timing | Individual seeded initial phases, fixed approximate average demand; shortage accumulates by days | Real consumption intervals, dwarf-specific variability, starvation/thirst behavior |
| Death | Configurable days with unmet hunger/thirst; optional simplified raid fatality | Actual need and death thresholds, medical alternatives |
| Crop yields | Seeded integer range 1–6 per tile modified by soil/skill/economy | Real harvested stack size distribution conditioned on growing skill |
| Crop growth | Nominal 24 days, modified by soil; seasonal effects not fully represented | Real growing times and seasonal conditions |
| Brewing job | One job can process up to 5 plants into 5× drinks and return equal seeds; reserves one empty barrel | Real stack job size, container capacity and timing |
| Barrel production | One log per barrel, nominal 2 workdays | Real production recipe, skill, delays, available workshop capacity |
| Workshop investment | One stone and nominal 4 workdays per Still/Carpenter; one worker assigned | Local version's construction requirements and completion timings |
| Storage | Barrels can hold up to 30 units in this model; food stockpile capacity affects spoilage | Actual container capacities, accessibility and stockpile behavior |
| Work scheduling | Skill-adjusted daily progress, one job per worker and per workshop slot; automatic planting | Real game pathfinding, hauling, work details, job interrupts and labor competition |
| Water | Abundant / limited / none fallback; stress and work penalty after water use | Water pathing, safety, well availability, water requirement and morale effects |
| Enemies | Simplified stochastic raiding injury/death/food loss | No real combat simulation. Use enemies off for survival-economy comparisons initially |
| Other hazards | Simple blight / water outage probability outside convenient embark | No weather or disease physics |
| Food spoilage | Low per-item daily probability, higher when over food storage capacity | Temperature, containers, vermin, rotting mechanics |
| Terrain | Coarse soil/wood/stone/water/hazard multipliers and **finite natural reserves**, with limited seasonal regeneration | Exact embark tile distributions, forest regeneration and accessibility |

All provisional values are editable in `SimulationConfig` / JSON configuration; the simulator will not silently adjust itself based on user-provided data. `calibrate` only reports statistical summaries.

## Accounting and rules

- Items are stock batches with type, material, quantity, accessible/forbidden/rotten flags. Non-container inventory and individual containers are tracked separately to avoid counting stored drinks as free barrels.
- Brewing reserves an empty container, consumes plants at job start, and returns drinks and seeds at job completion. No extra drinks are created without a container. Barrels become empty again after their last drink is consumed.
- Production jobs, agricultural labor and construction consume worker capacity and in-game days. An accepted work order is not a completed job.
- Initial available inventory may be different from nominal initial requested drinks when barrel capacity is insufficient; the simulator logs discarded start inventory rather than magically providing storage.
- The observation reports `reserved` item quantities as zero in the current model, because **production inputs are immediately consumed when a job starts**; outstanding job commitments and reserved containers appear through job and storage fields. This is deliberately simpler than the game's internal reservation system.
- Water is a substitute for hydration but not alcohol-specific benefits; it can reduce work efficiency. It is not a hidden source of alcohol.
- Nature/resource access is approximate and finite: each embark has a limited number of tree, stone and forage units, replenishing some trees and forage seasonally. Real Dwarf Fortress is spatial and has more complex regeneration.
- The environment ends its main episode at first death of an original dwarf or at the configured horizon. It retains population IDs, individual death causes and dwarf-days of survival.
- Intermediate observations are complete model states for training; Dwarf Fortress itself may not expose all variables in the same way. A later real adapter must document any observable gaps and avoid leaking future information.

## Known limitations affecting scientific interpretation

**Simulator exploitation:** an optimizer can discover policies that exploit inaccuracies, such as simplified farming or workshop productivity. Therefore simulated survival is not equivalent to real-game survival. Compare on multiple held-out scenarios and eventually verify top policies in genuine DF.

**No guarantee of model completeness:** the user's list of requested variable categories is represented, but Dwarf Fortress contains many more state variables and intertwined systems that cannot be reconstructed from a Windows game executable alone. The executable was inspected as a Windows x86-64 PE file; no game binary was executed or reverse-engineered. External game data files and DFHack are needed for source-level verification.

**Stochastic comparisons:** same scenario and seed make a run reproducible with identical actions. Because different policies cause different numbers and types of random draws, the realized exogenous hazard schedule is not perfectly paired; a later refinement could pre-generate separate event streams for raids, weather and harvesting.

**Validation plan:** identify a disposable live-game save; record completion events, seed/plant stacks, drink production, worker and construction delays, consumption per dwarf-day, stored containers and accessibility; create `measurements.csv`; summarize with `python -m dwarf_sim calibrate`; revise and version the simulator; run regression tests and re-evaluate policies. Keep training/tuning data separated from real-game holdouts.

## Sources

- Dwarf Fortress Wiki: [Time](https://dwarffortresswiki.org/index.php/Time)
- Dwarf Fortress Wiki: [Farm size calculations](https://dwarffortresswiki.org/index.php/Farm_size_calculations)
- Dwarf Fortress Wiki: [Farming](https://dwarffortresswiki.org/index.php/Farming)
- Dwarf Fortress Wiki: [Still](https://dwarffortresswiki.org/index.php/Still)
- DFHack official: [53.17-r1 documentation](https://docs.dfhack.org/en/53.17-r1/)
- Team repository exploratory work: `estudiantes/dwarf_fortress/research/FEASIBILITY.md` and `recipes.json` on the `ariadna/pruebas` branch (historical, not re-verified against a live session here)

## Uploaded source inspection added in v0.2

The uploaded DFHack `hack.zip` was inspected directly; `SOURCE_EVIDENCE.md` lists source paths and line-level observations. `source-audit` can repeat these checks against a local archive, and `real-probe` performs an **optional read-only** survey of a *running* DFHack game. Neither operation calibrates unmeasured model parameters automatically. The uploaded game executable was inspected as PE metadata, not run. The simulator has no Dwarf Fortress or DFHack binary dependencies.
