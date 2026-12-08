# Strategy specification (proposal, no policy implemented)

## Minimal scenario

Use one disposable fort with one completed Still, one completed Carpenter, a planted plump helmet farm, nearby food storage, a manager, seven citizens, and basic shelter, beds and water as fixed background facilities. Keep mining, logging, hauling and planting rules fixed and log their activity. If these background flows produce unbounded resources or differ between runs, promote collection and farm management to explicit actions. Count constructed workshops and planted farm tiles, not blueprints.

## State and action candidate

At each decision point record year and a validated year-spanning simulation tick; living population; accessible unreserved food and drink **units**; raw edible plants and brewable plants by species (overlap flagged); seeds by species; wood logs; empty usable barrels and suitable pots; container occupancy; queued/running brew and barrel jobs; completed and pending Stills, Carpenters, farm tiles and stockpile capacity; eligible/idle workers; recent demand, production and spoilage flows. Every stock field needs observed, reserved, forbidden, inaccessible and rotten partitions plus a validity bit. Do not count generic FOOD enum as total edible food. Production and consumption need separate deltas or event logs; before/after totals alone conflate them.

Actions: wait a bounded number of simulation ticks; queue a bounded brew order; queue wooden barrels after exact job validation; optionally cook easy meals; designate a Still, Carpenter, farm area or stockpile only after verified feasibility. Mask actions when the save is not disposable, the game is unpaused at decision time, inputs/workshops/workers or reachable footprint are missing, or equivalent orders already commit resources. Orders commit expected plants, wood and containers until completion/cancellation; construction has a measured lag. Never erase unrelated orders. If construction APIs fail, use barrel/pot production as capacity investment and fix the workshop/farm layout.

## Finite-horizon comparison

Compare (1) inventory thresholds with no investment, (2) thresholds with one predeclared fixed expansion, (3) adaptive or forecast-based investment. Use the same initial disposable copy and documented background automation. Evaluate across several independent timelines/seasons, without assuming identical RNG paths. Horizon: a fixed number of in-game days once tick conversion and reset are measured. Reward: negative dwarf-days below food/drink service targets or actual unmet needs, production labor/material cost, inventory holding/spoilage cost, and construction/material/labor cost. Add hard seed and wood sustainability constraints, plus terminal minimum food/drink/seed inventory and completed usable capacity to prevent end-horizon depletion. Report survival/service level, shortages, production, waste, investment count, capacity utilization and labor time. Item value is not cash; no monetary budget is required.

The current single paused snapshot supplies no transitions for model learning. Start with deterministic planning and empirical thresholds; consider a small demand/yield model only after bounded live transitions across stacks, seasons and workforce conditions. Keep evaluation timelines separate from any tuning. No AI training yet.
