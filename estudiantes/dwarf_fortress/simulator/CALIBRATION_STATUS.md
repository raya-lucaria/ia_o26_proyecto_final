# Calibration phase 1: implementation and results — 2026-12-04

## What changed

The read-only DFHack probe now writes named, UTC-timestamped JSON snapshots. It records game/DFHack versions, loaded/paused state, world folder, year and year-relative tick, item IDs/type/material/stack units, forbidden/in-job/rotten flags, container links and occupancy, current citizen IDs, loaded-unit alive status, manager orders and buildings. The new comparison command reports elapsed game ticks/days across years, stock changes by type/material, item-ID and containment changes, citizen-roster changes and possible confounders. It never treats an inventory decrease as measured consumption.

Implemented in `dwarf_sim/real_probe.py`, `dwarf_sim/measurement.py` and `dwarf_sim/__main__.py`. The procedure is in `CALIBRATION_GUIDE.md`; API evidence is in `SOURCE_EVIDENCE.md`. Regression tests and clearly labeled synthetic snapshots are under `tests/` and `examples/`. No simulator rate, policy contract, scoring rule or game mechanic was changed.

## Verification results

- **UNIT_TESTED:** 40 tests passed using the installed Python 3.13.5 interpreter. The command executed from the simulator directory was `python.exe -c "import sys;sys.path.insert(0,'.');import unittest;sys.exit(not unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover('tests')).wasSuccessful())"`, with `python.exe` at the local pgAdmin Python 3.13 installation. This covered the existing simulator suite and new parsing, timeout, clock rollover, inventory, containment and provenance regressions.
- **UNIT_TESTED synthetic fixture:** `examples/synthetic_before.json` to `examples/synthetic_after.json` spans year 5/tick 403100 to year 6/tick 100: **200 elapsed ticks**. Total synthetic drink stock rises by **2 units** despite one existing stack shrinking. The report says **NOT IDENTIFIABLE** for consumption and emits **zero validated CSV rows**.
- **VERIFIED_LIVE read-only:** The installed `DF_ROOT/hack/dfhack-run.exe` responded from a loaded, paused Fortress Mode game. DF was `v0.53.17 win64 ITCH`; DFHack was `53.17-r1`. The latest snapshot recorded world folder `region2`, year 5/tick 16801 (equal to `df.global.cur_year_tick`), 7 current citizens, 744 items, status for 28 loaded units, 0 manager orders and 1 building. The local Git-ignored evidence file is `results/measurements/status_v3_20261204T173315487874Z.json`. Two earlier paused live snapshots compared at **0 elapsed ticks**, with consumption **NOT IDENTIFIABLE**. No game time advanced and no orders or save changes were made.

The task is committed on `feat/read-only-calibration` and is in draft fork PR [#2](https://github.com/ariadnaquijano/ia_o26_proyecto_final/pull/2). The professor's upstream proposal was not changed.

## Verified live read-only status

The local `DF_ROOT` installation responded from `hack/dfhack-run.exe`. DF `v0.53.17 win64 ITCH` and DFHack `53.17-r1` reported a loaded, paused Fortress Mode game. The detailed snapshot recorded year 5/tick 16801, a matching global year tick, 7 current living citizen IDs, 744 item IDs, 0 manager orders and 1 building. The latest evidence file is `results/measurements/status_v3_20261204T173315487874Z.json` (local, Git ignored); it also records world folder `region2` and status for 28 loaded units. No game time advanced.

## Limits

The probe observes flags and containment, not actual path access, direct eating/drinking events, completed job history, ongoing job details, workshop subtypes or job start/finish ticks. Its currently living citizen roster is a baseline, not an independently verified embark roster. Year rollover is tested with synthetic fixtures; no live rollover was observed. No food/drink consumption, brewing, carpentry or agriculture rate has been accepted into the existing calibration CSV schema.

## Next human gate

When ready for a controlled trial, identify the **disposable** loaded fortress save and authorize a specific manually supervised time advance with a maximum tick/time limit and pause/abort operator. Then capture named before/after snapshots using `CALIBRATION_GUIDE.md`. The smallest next trial is one short idle interval with independent logging of food/drink events and all stock flows.
