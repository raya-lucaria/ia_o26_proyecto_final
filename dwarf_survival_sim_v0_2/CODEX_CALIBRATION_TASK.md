# Codex task — Calibration phase 1: trustworthy live-game observations

Work in the existing team fork, in `estudiantes/dwarf_fortress/simulator/`. Read `AGENTS.md`, `CALIBRATION_GUIDE.md`, `MODEL_CARD.md`, `POLICY_CONTRACT.md`, and the actual `dwarf_sim/real_probe.py`, `dwarf_sim/calibration.py`, and tests. Also inspect the team's existing transport diagnostics in the `ariadna/pruebas` branch, reusing them where they are safer or better. Do **not** restart the simulator or redesign the policy interface.

## Goal
Deliver a small, **read-only** and reproducible measurement workflow for our installed Windows Dwarf Fortress + DFHack 53.17-r1. It must produce evidence from before/after game states that can later calibrate consumption, brewing, carpentry and agriculture. We are **not** asking you to recalibrate every mechanic now.

## Required outcomes
1. Inspect actual installed APIs or local DFHack docs rather than guessing functions. Reuse the existing JSON marker/error handling and `DF_ROOT` contract. Handle valid multiline JSON, Lua tracebacks even with exit code zero, timeouts, and unloaded game safely.
2. Extend the read-only probe as needed to record: game version when detectable; world/map/fort/paused state; year and verified year-relative tick; stable item identifiers, type/material, stack units, forbidden/in-job/rotten flags, containment and container occupancy; original citizen identifiers and alive status; ongoing/queued/completed jobs and workshops **only when reliably observable**. Report unsupported fields explicitly.
3. Implement a documented command to capture named, timestamped *before* and *after* snapshots to local files. It must not automatically unpause or manipulate the game.
4. Implement a comparison/report step for two snapshots that calculates elapsed simulation ticks/days across year boundaries, reconciles changes in stock and container occupancy, and identifies confounders (new production, brewing, harvesting, trade, hauling/containment, spoilage, inventory stack splitting, missing access, births/deaths). Mark consumption as **NOT IDENTIFIABLE** when it cannot be isolated. Do not silently convert net inventory decrease into consumption.
5. Keep the existing CSV schema in `examples/measurements_TEMPLATE.csv` compatible with `python -m dwarf_sim calibrate`. Produce validated measured rows only when supported by evidence, including `dwarf_days` for food/drink consumption and job input/output/time for production. Clearly label ambiguous readings and do not include them in fitted estimates.
6. Add offline unit/regression tests for parsing, clock rollover, stock reconciliation, inventory flags/containers, invalid input and provenance. Preserve the current simulator tests.
7. Document actual commands a teammate should run in PowerShell, with output filenames, the necessary manual actions and a sample *synthetic* fixture for testing (clearly distinguished from live observations). Report the first safe live status using read-only checks if the local machine makes it available; otherwise give the one exact command the user must execute and the resulting file to inspect.

## Safe scope
- Do not edit the game's installation, original save or files outside the team's project folder.
- Do not unpause, order brewing, create workshops, spawn items, overwrite saves, or automatically perform any in-game mutation.
- Do not train AI models, alter policy scoring, or silently change simulator rates.
- If measuring actual consumption requires a controlled experiment, **prepare** a documented protocol and stop at the permission/disposable-save gate. Subsequent mutating steps will be a separate task.

## Acceptance criteria
- Existing suite passes plus new regression tests.
- Two synthetic snapshots across a year boundary produce correct elapsed time and accurate reconciled deltas.
- Stock-delta examples with concurrent production are explicitly marked non-identifiable for consumption.
- A real read-only snapshot is captured on the machine where the game is running, or the exact access blocker is recorded—never report unrun live tests as passed.
- `CALIBRATION_GUIDE.md` and a concise status note describe what the user must do for a controlled real-game measurement.

## Finish report
Provide: files changed, exact tests run/passed, real-data capture status, schema and example commands, limits/unknowns, and the next narrowly scoped experimental milestone. Own implementation/debugging independently unless human authorization or a scientific decision is required.
