# Hermy read-only heuristic preflight — 2026-12-08

## Scope

This report records a read-only verification against the live Dwarf Fortress 53.17 / DFHack 53.17-r1 process. No game time was advanced, no work order or designation was submitted, and no save was modified.

## Verified state

- Disposable save: `test2` (the previously verified experimental copy)
- Fortress mode: loaded
- Pause state: paused
- Game clock: year 5, tick 17141
- Citizens: 7, IDs 80–86; no deaths observed
- Manager orders: none
- Active jobs: none
- Completed Still: not detected
- Completed Carpenter's workshop: not detected

## Inventory snapshot

| Item type | Count | Accessibility |
|---|---:|---|
| DRINK | 60 | UNKNOWN |
| PLANT | 30 | UNKNOWN |
| BARREL | 15 | UNKNOWN |
| WOOD | 3 | UNKNOWN |
| MEAT | 15 | UNKNOWN |
| FISH | 15 | UNKNOWN |

Accessibility, reservation, path reachability, and job completion history were not inferred from inventory flags.

## Heuristic result

`AdaptiveScorePolicy` V1 was run in read-only preview mode. It selected `WAIT`. This is a policy decision against a real DFHack observation, but it is not a verified execution because no ticks were advanced.

The current runner reported no verified production capability (`BREW` and `MAKE_BARREL` unavailable) because no completed Still or Carpenter's workshop was observed.

## Artifacts and provenance

The detailed local-only artifacts are:

- `real_game/results/heuristic_preflight_20261208.json`
- `real_game/results/hermy_preflight_snapshot_20261208.json`

The repository does not track raw result logs. The snapshot contains the full read-only DFHack item, citizen, building, order, clock and pause-state data.

## Tests

`py -3.13 -m unittest real_game.test_runner real_game.test_site_actions -q` — **17 tests passed**.

## Blocker and next authorized step

A production experiment cannot yet be verified because the disposable fortress has no detected completed Still or Carpenter's workshop. Any construction, order submission, or time advancement requires explicit operator authorization and must remain bounded and supervised. The original heuristic and simulator were not changed.
