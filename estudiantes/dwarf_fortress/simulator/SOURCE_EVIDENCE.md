# Evidence from your uploaded game executable and DFHack tools

## Files inspected

- `Dwarf Fortress.exe`: inspected **PE header only**. Signature `MZ` + `PE`, machine `0x8664` → Windows x86-64. The version and mechanics of the running game are **not** established from this header. The binary was **not executed**.
- `hack.zip`: read-only ZIP inspection. 1,828 archived entries, 79,640,444 total uncompressed bytes. Root folder `hack/`; contains `hack/dfhack-run.exe`, Lua scripts, plugins and the DFHack documentation directory. Nothing from the archive was executed or copied into the package.
- `hack/docs/docs/changelogs/news.txt`, line 1: document heading **DFHack 53.17-r1**.
- `hack/docs/docs/tools/workorder.txt`, lines 19–23: `workorder <jobtype> [<amount>]` and `workorder <json>` accepted by the real tool.
- `hack/scripts/workorder.lua`, lines 203–210, 432–440: translates job types; supports `reaction` for custom reactions and queues manager orders. **Queueing an order does not prove it can be completed.**
- `hack/docs/docs/dev/Lua API.txt`, lines 2165–2179: `dfhack.world.ReadPauseState()`, `SetPauseState(paused)`, `ReadCurrentYear()` and `ReadCurrentTick()`; **ReadCurrentTick is year-relative**.
- Same file, line 1700: `dfhack.units.getCitizens(...)`.
- Same file, lines 3293–3300: `dfhack.timeout(time,mode,callback)` and `dfhack.timeout_until`; live timing behavior and overshoot are unverified.

See `reference/inspected_sources.json` for SHA-256 hashes of the exact documentation entries.

## What is *not* in the supplied files

- The complete Dwarf Fortress game `data/vanilla` raws for the selected game build.
- A running fort, a save file, or recorded production transitions.
- Reliable values for hunger/thirst death thresholds, worker/path delays, drink preferences, plant yield variance, actual container capacities across materials, world terrain, or combat.

Therefore the simulator approximates those features and makes them configurable. It **does not claim full behavioral equivalence to Dwarf Fortress**. If the team wants game-mechanic fidelity, collect the full installed game definitions and real observations from a safe test fort; never infer exact rules from an executable name.

## Practical consequence

A policy that exploits guessed rules (for example, unrealistic labor speed or infinite safe water) may score highly here and fail in the real game. Validate every important mechanic against actual game observations, version the model, and reevaluate **all** policies after model changes.

## Installed Windows API checks — 2026-12-04

The installed `DF_ROOT/hack/docs/docs/dev/Lua API.txt` documents `getDFVersion`, `getDFHackVersion`, `world.ReadWorldFolder`, `world.ReadCurrentYear`, `world.ReadCurrentTick`, `units.getCitizens`, `units.isDead`, `items.getContainer`, `items.getContainedItems`, and `matinfo.decode`. Read-only Lua calls on the running paused fortress returned game and DFHack versions, seven citizen IDs, 744 items, an item ID/type/material/stack/flag/container sample, and matching `ReadCurrentTick` and `df.global.cur_year_tick`. `world.ReadWorldFolder` returned `region2`. The snapshot remains local under ignored `results/measurements/`.

The team branch `origin/ariadna/pruebas` transport was inspected. Its multiline JSON marker parsing, zero-exit-code Lua traceback detection and timeout bound informed the current transport. Its `world.jobs.list` is a userdata linked list, not an array; `#df.global.world.jobs.list` produced a Lua traceback in a read-only check. Ongoing jobs and completed job history are therefore marked unsupported here. `frame_counter` is not used as an absolute clock.
