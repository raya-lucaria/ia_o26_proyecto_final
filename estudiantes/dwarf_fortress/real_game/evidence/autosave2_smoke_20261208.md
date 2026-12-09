# Live integration checkpoint — 2026-12-08

## Environment

- Native Python: 3.13.9 via `py -3.13` / `C:\Users\alova\AppData\Local\Programs\Python\Python313\python.exe`.
- Dwarf Fortress: running from the configured `DF_ROOT`.
- DFHack connectivity: verified.
- Integration branch: `codex/real-experiment-integration-20261208`.

## Save provenance

`region5` was treated as protected. A normal DFHack quicksave created the separate loaded save `autosave 2`; `region5/world.sav` remained unchanged.

`autosave 2/world.sav` SHA-256:

`2B43A6E0F5309FDF2EEE570A87A34C28B07E00239916027864929DC84C5B083A`

The loaded `autosave 2` state was independently read as paused, year 5 tick 22759, citizens 80–86 alive, completed Carpenter’s and Still workshops, 60 drinks, 30 plants, 30 seeds, 15 barrels, 13 wood, no manager orders, and no jobs.

## Smoke attempt

Command used:

```powershell
& 'C:\Users\alova\AppData\Local\Programs\Python\Python313\python.exe' -m real_game.runner --policy heuristic --expected-save 'autosave 2' --execute --allow-mutation --authorized-copy --steps 1 --advance-ticks 1200 --wall-timeout 600 --out real_game/results/heuristic_autosave2_smoke_20261208.json
```

The frozen heuristic selected `WAIT`. The runner persisted `advancing_unconfirmed`, but the game remained paused at exactly tick 22759 and no advancement result was observed. The process was stopped without retrying. This is not a successful live transition and no production result is claimed.

## Controller fix

`real_game/runner.py` now splits multi-day native policy intervals into independently watchdog-verified chunks of at most 1200 ticks. It also records an explicit aborted journal entry when interrupted during an uncertain stage.

Offline verification after the fix: 38 tests passed; `git diff --check` passed.
