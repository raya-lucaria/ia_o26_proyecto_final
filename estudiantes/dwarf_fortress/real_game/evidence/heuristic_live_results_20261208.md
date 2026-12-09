# Verified real heuristic V1 transitions — 2026-12-08

## Scope

This evidence covers the already-loaded disposable fortress `heuristic_baseline_20261208`. The protected original `region5` save was not loaded for mutation. Raw controller JSON remains local under `real_game/results/` and is intentionally not committed.

## Initial verified state

- Save/world: `heuristic_baseline_20261208`
- Mode/focus: Fortress Mode, `dwarfmode/Default`
- Clock: year 5, tick 22759
- Pause: verified paused
- Original citizens: IDs 80–86; all seven alive
- Completed facilities: Still stage 3/3; Carpenter’s workshop stage 3/3; wagon stage 3/3
- Inventory snapshot: drink 60, plants 30, seeds 30, wood 13, barrels 15, meat 15, fish 15; stone 0
- Pending/active/suspended jobs: none
- Manager orders: none

## Controlled transitions

| Transition | Clock | Action | Ticks | Result |
|---|---:|---|---:|---|
| Smoke | 5:22759 → 5:22809 | controlled advance | 50 | `VERIFIED_REAL`; paused afterward |
| Heuristic day 1 | 5:22809 → 5:24009 | WAIT | 1200 | `VERIFIED_REAL`; no jobs or inventory change |
| Heuristic day 2 | 5:24009 → 5:25209 | WAIT | 1200 | `VERIFIED_REAL`; no jobs or inventory change |
| Heuristic day 3 | 5:25209 → 5:26409 | WAIT | 1200 | `VERIFIED_REAL`; no jobs or inventory change |

The final live query reported save `heuristic_baseline_20261208`, year 5 tick 26409, paused `true`, focus `dwarfmode/Default`. The runner reported `unsafe_abort=false` for the heuristic run.

## Observed outcomes

- Verified real advancement: 3650 ticks total, including the 50-tick smoke test.
- Verified heuristic decisions: 3, covering 3 native one-day intervals.
- Selected actions: WAIT, WAIT, WAIT.
- Production actions completed: 0.
- Production jobs started/completed/blocked: none observed; no work order was submitted because the policy selected WAIT.
- Drink inventory: 60 before and after each heuristic interval.
- Jobs after each heuristic interval: 0.
- Still and Carpenter’s workshop counts remained 1 each and completed.
- Original-dwarf deaths: none; IDs 80–86 remained accounted for.
- Wall time for the two-interval continuation recorded by the runner: 15m47.438s. The 50-tick smoke command was separately supervised and did not produce a durable runner timing record.

## Evidence labels and limits

- `VERIFIED_REAL`: clock transitions, pause state, save identity, focus, facilities, inventories, job list, and dwarf survival queried from the live DFHack-connected game.
- `OBSERVED_BUT_INCOMPLETE`: the runner status is `observed_after_submission_not_verified_completed`; this is harmless for WAIT, but it is not evidence of a completed production order.
- `UNKNOWN`: production feasibility under a non-WAIT action was not tested in this run.
- No action was duplicated after an uncertain submission.

## Follow-up

The heuristic trial was stopped after several verified intervals with no meaningful state changes, consistent with the safety requirement to avoid spending the full budget without observable progress. GA-multi was not started. A fresh independent copy must be made from the preserved `autosave 2`/common-baseline source before that run; the advanced heuristic copy must not be reused as an identical baseline.
