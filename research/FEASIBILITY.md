# DF Classic 53.17 feasibility, 2026-11-28

## Verdict

Observation transport is feasible. Production and capacity investment are **BLOCKED** pending an identified, authorized disposable fort and a working Python interpreter in this sandbox. No live mutation or unpause was performed. The game was paused at the final read.

## Ranked blockers and gates

1. **BLOCKED — disposable save:** the current live fort's save identity and permission to experiment on a copy are unverified. Make a copy using the game's Save to New Timeline workflow, load it, pause it, and explicitly identify that timeline as disposable. Keep the master untouched.
2. **BLOCKED — Python execution:** repository `.venv/Scripts/python.exe` fails because its base Python 3.13 executable is access denied; `py` is unavailable. From a Windows terminal with accessible Python, run `python -m unittest discover -s diagnostics -p 'test_*.py'` and `python diagnostics/transport.py --df-root "%DF_ROOT%"`. These checks are unverified here.
3. **VERIFIED_LIVE — capacity absent:** current snapshot has no manager orders and only a completed Wagon. There is no Still, Carpenter, farm or stockpile building.
4. **VERIFIED_LIVE — container shortage:** all 15 barrels are occupied; the two empty tools are a wheelbarrow and stepladder, not large pots. Accessibility still needs path checks.
5. **VERIFIED_SOURCE — tick scheduling:** local `hack/docs/docs/dev/Lua API.txt:3293-3304` documents `dfhack.timeout(...,'ticks',callback)` and `timeout_until(frame_counter,callback)`. Callback overshoot has not been measured. The same API docs at lines 2174-2179 describe `frame_counter` as ticks **since the current year began**, so it is not monotonic across years. The observed `frame_counter=7` and `cur_year_tick=16807` also disagree; validate which field advances with simulation before deriving a year-spanning counter. Never use rendered frames as sim ticks.

## Evidence log

Installation was discovered through `DF_ROOT` (path deliberately omitted here); Windows executable `hack/dfhack-run.exe` exists. `hack/docs/docs/changelogs/news.txt:1` states DFHack 53.17-r1 and `release notes.txt:39` states game release 53.17. The running executable's version still needs explicit live verification.

Read-only command from installation cwd: `hack/dfhack-run.exe lua <snapshot Lua>`; Lua used `require[[json]].encode` and printed world/map/fort/paused, year/year_tick, `world.frame_counter`, citizen count and `world.manager_orders.all` length. Raw output: `{"citizens":7,"fort":true,"frame":7,"map":true,"orders":0,"paused":true,"world":true,"year":5,"year_tick":16807}` (DFHack pretty printed it across lines). A first attempt using `require("json")` lost quotes through PowerShell argument handling, returned exit 0 with a Lua traceback, and was discarded. This confirms the need to inspect stdout even on exit 0.

Read-only inventory loop over `world.items.all`, grouping `df.item_type[i:getType()]` and adding `i:getStackSize()`, returned `{"BARREL":15,"DRINK":60,"PLANT":30,"SEEDS":30,"TOOL":2,"WOOD":3}`. These categories overlap in use (e.g. a drink occupies a barrel); no accessibility or subtype filter was applied. Previous proof reported one brew order and zero Stills; live order count is now zero, so historical state must not be carried forward.

Further read-only commands used `dfhack.matinfo.decode(i):getToken()`, `i.flags.forbid/in_job/rotten`, `dfhack.items.getContainedItems(i)`, `i:getSubtype()`, `df.global.world.raws.itemdefs.tools[subtype].id`, and `building:getBuildStage()/getMaxBuildStage()`. Raw grouped stock: 8 cave-wheat drink stacks/40 units; 4 plump-helmet drink stacks/20 units; 6 plump-helmet plant stacks/30 units; six seed species at 5 units each (quarry bush, pig tail, cave wheat, dimple cup, plump helmet, sweet pod); 3 saguaro wood items. All these reported zero forbidden, in-job and rotten units. This does **not** prove reachability or availability. Container output: `{"barrels":{"content_types":{"DRINK":60,"FISH":15,"MEAT":15,"PLANT":30},"empty":0,"occupied":15},"tools":[{"contents":0,"subtype":17},{"contents":0,"subtype":18}]}`. Subtypes 17 and 18 resolve to `ITEM_TOOL_WHEELBARROW` and `ITEM_TOOL_STEPLADDER`. Building output: `{"buildings":{"Wagon":{"complete":1,"total":1}},"orders":[]}`. The first building probe incorrectly applied `#` to the jobs linked-list userdata and returned a Lua traceback; the corrected command omitted that field. Commands and reproducible Lua are in `diagnostics/READ_ONLY_COMMANDS.md`.

`hack/scripts/workorder.lua:190-196,201-208,433-440` verifies manager vector `.all`, JSON keys `job`, `reaction`, `amount_total`, and internal `reaction_name`. `data/vanilla/vanilla_reactions/objects/reaction_other.txt:265-280` verifies `BREW_DRINK_FROM_PLANT`, Still, one plant reagent, preserved empty food-storage container, five drink product units, one seed product and BREWING skill. Stack scaling is unmeasured: five is a product token, not a validated per-job yield. `data/vanilla/vanilla_plants/objects/plant_standard.txt:5-53` verifies plump helmet ID, raw edibility, drink/seed material and all seasons.
`hack/lua/dfhack/workshops.lua:213-221` verifies `df.job_type.MakeBarrel` in the Carpenters workshop; `hack/lua/plugins/stockflow.lua:629` confirms the wood-material route. No manager order has been queued or completed.

## Next experiment order

In the game, use the save menu's **Save to New Timeline** option, load that new timeline, pause it, and identify its save name as the disposable experiment. Confirm the 53.17 executable version in-game. In that copy, use the build menu to place a Still and Carpenter's workshop with ordinary materials and let dwarves finish them; designate an underground farm plot, select plump helmets for its seasons, and designate a nearby food stockpile. Check that each building reaches its maximum build stage before ordering jobs. Inventory DFHack automation (`autofarm`, `autobutcher`, `workflow`, `stockflow`, `orders`, `buildingplan`) and hold configuration fixed. Run detailed read-only accessibility, buildings and order snapshot. In the disposable fort only, record before/after inventory and orders, schedule a pause callback for 10 ticks with an external watchdog, then 100 and 1200 if accurate. Test an existing brew order without adding a duplicate. If none exists, add exactly one verified order after prerequisites are met, then measure completion. Test wooden barrel production and only then farm/investment designation. Log commands, raw output, year/tick/frame, before/after and cancellation reason in JSONL. No overnight run.

## Go/no-go

| Gate | Status | Reason |
|---|---|---|
| Observation | GO, limited | VERIFIED_LIVE paused fort and item type totals; accessibility UNKNOWN |
| Actual brewing | NO-GO | BLOCKED disposable save, Still and order prerequisites |
| Barrel production | NO-GO | VERIFIED_SOURCE `MakeBarrel`; live completion BLOCKED |
| Resource accessibility | NO-GO | UNKNOWN item flags, pathing and container contents |
| Investment designation/completion | NO-GO | BLOCKED disposable save and source/API validation |
| Tick stepping | NO-GO | VERIFIED_SOURCE callback API; BLOCKED live overshoot test |
| Reset | NO-GO | UNKNOWN disposable timeline reproducibility and RNG state |
| Throughput | NO-GO | UNKNOWN ticks per real second; no extrapolation to Lud/Silvia |

If workshop/farm designation remains unreliable, test container production as the first capacity investment with workshop and farm layouts fixed.
