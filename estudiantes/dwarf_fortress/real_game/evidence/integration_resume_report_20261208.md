# Dwarf Fortress integration resume report — 2026-12-08

## Outcome

The live heuristic experiment did not reach a trustworthy time transition. The run stopped safely after a reproducible game-load freeze. No original save was modified, no uncertain action was repeated, and no live survival result is claimed.

## Environment

- Branch: `codex/real-experiment-integration-20261208`
- Dwarf Fortress: Classic 53.17
- DFHack: 53.17-r1
- Python: 3.13.9 via `py -3.13`
- Local DFHack process and game process were available during diagnosis.

## Save provenance

Protected source `region5` was not changed. Its `world.sav` SHA-256 remained:

`019C7F3E517DDA18D7DD1BE54B2D607DFCB2A091BFD66E4B6A15284EA60C18EA`

DFHack created `autosave 2`, which was independently verified as a separate saved state. Its `world.sav` SHA-256 was:

`2B43A6E0F5309FDF2EEE570A87A34C28B07E00239916027864929DC84C5B083A`

The 17-file copy `heuristic_baseline_20261208` was created from that saved state with matching source/copy hashes.

Last verified disposable-fortress state:

- Save: `autosave 2`
- Clock: year 5, tick 22759
- Paused: yes
- Original dwarves: IDs 80–86, all alive
- Completed workshops: Carpenter’s and Still
- Inventory: 60 drinks, 30 plants, 30 seeds, 15 barrels, 13 wood
- Manager orders: none
- Jobs: none

## Failure diagnosis

The previous watchdog stalled because the native Dwarf Fortress screen focus was `dwarfmode/Options`, the Save/Quit menu. DFHack reported `paused=true`, but clearing `df.global.pause_state` could not advance simulation while that screen owned the UI.

A later direct load of `heuristic_baseline_20261208` using `+load-save` caused Dwarf Fortress to become nonresponsive before a world became available. The disposable game process was stopped. A second controlled load attempt reproduced the same freeze. No further retries were made.

## Controller changes

The integration branch contains:

- Bounded multi-day advancement split into chunks of at most 1200 ticks.
- Explicit interrupt journaling for uncertain stages.
- Native-screen detection in `diagnostics/advance.ps1`.
- DFHack `gui.simulateInput(..., 'LEAVESCREEN')` handling for the Save/Quit screen.
- Fail-fast behavior if the game cannot return to normal dwarfmode.
- A PowerShell regression check for the detected stall condition.

Commits:

- `d80bd1c` — chunk bounded advancement and journal interrupts
- `b95a58c` — dismiss native options screen before advancing

## Smoke-test reconciliation

The heuristic selected `WAIT`. This action is non-submitting. The journal entered `advancing_unconfirmed`, but the clock remained at year 5 tick 22759 and the game remained paused. The reconciled result is:

- Actual ticks advanced: 0
- Jobs started/completed: none
- Inventory change: none observed
- Original dwarves alive: 7/7
- Production actions: none
- Wall-time result: no completed transition; not a valid performance measurement

Evidence files:

- `real_game/results/heuristic_autosave2_smoke_20261208.json`
- `heuristic_autosave2_smoke_20261208_reconciliation.json`
- `autosave2_smoke_20261208.md`

## Verification

- 38 Python offline tests passed.
- `diagnostics/test_advance_stall.ps1` passed.
- `git diff --check` passed.

## Final status

`BLOCKED_FOR_LIVE_EXECUTION`: the controller fix is implemented and tested offline, but the disposable fortress cannot currently be loaded into a responsive live game process. No 50-tick, 1200-tick, production, or heuristic survival transition was completed.
