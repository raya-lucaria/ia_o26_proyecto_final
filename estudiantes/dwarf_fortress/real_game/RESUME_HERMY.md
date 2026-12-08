# Resume Hermy heuristic trial (2026-12-07)

## Verified state

- Game: Dwarf Fortress 53.17, DFHack 53.17-r1, installation in `$env:DF_ROOT`. Saves are in `%APPDATA%\Bay 12 Games\Dwarf Fortress\save`, not the installation's `save` or `data/save` folders.
- Loaded experimental save: `test2`, world folder `test2`, Fortress Mode, **paused** at year 5, tick **20218** at handoff. Citizens **80–86** are all present. No trial controller remains running.
- `test2` is a 17-file, SHA-256-verified copy of the completed `test1` save. Its `world.sav` SHA-256 at copy time was `14D27827A2B1399DC7798B6E1B214E897D111CEAA1BC7958098BF9938F38990A`. The original `region3` directory has `world.dat` but no `world.sav`: its previously observed embark was never saved as an active fortress. The copied `test2` site differs from that unsaved `region3` embark, although citizen IDs coincide. `region3`, `test1`, and all other existing saves were left untouched. Inactive copies `region3_heuristic_20261207` and `region4` remain on disk and should not be used as active fortresses.
- The existing selected `AdaptiveScorePolicy` parameters were not changed. A real one-day decision cycle succeeded on `test2`: `WAIT`, tick **17043 → 18243** (exactly 1200), paused afterward, next real observation captured, all seven citizens present, no inventory or order change. Evidence: `real_game/results/heuristic_test2_day1_verified_20261207.json`.
- An earlier `WAIT` attempt at tick 16807 advanced zero ticks because direct pause-state control did not start the game; its aborted evidence is `real_game/results/heuristic_test2_day1_20261207.json`. `diagnostics/advance.ps1` now uses raw pause-state control, an in-game timer, an external wall timer, and stable pause verification. Short real probes of 50, 100, and 600 ticks completed exactly.
- Manual setup, **not heuristic actions**: Quickfort designated a Carpenter's workshop at `(95,90,161)` and a Still at `(100,94,161)`. Both are at build stage 0/3; construction jobs 2 and 3 are suspended because the starting wood remains inside the embark wagon and Buildingplan has not attached material. One distant tree designation was cleared; a nearer tree at `(109,102,161)` has pending `FellTree` job 5. No new ground wood or completed workshop was observed at handoff. Setup evidence: `real_game/results/heuristic_test2_manual_setup_20261207.json`.
- The final setup interval requested 200 ticks and was deliberately stopped after **175** at tick 20218 on the user's budget instruction. It is a partial setup interval, not a successful 200-tick test. No production order has been submitted or completed by the heuristic.

## Resume safely

Keep the existing game process and `test2` loaded. Do not repeat prior Quickfort or tree designations. The current game progress is in memory; if the game is closed without saving, inspect the loaded save and logs before any repeat action.

From `estudiantes/dwarf_fortress` in PowerShell:

```powershell
& (Join-Path $env:DF_ROOT 'hack\dfhack-run.exe') lua 'print(require[[json]].encode({save=df.global.world.cur_savegame.save_dir,paused=dfhack.world.ReadPauseState(),year=df.global.cur_year,tick=df.global.cur_year_tick}))'
py -3.13 -m unittest real_game.test_runner real_game.test_site_actions -q
py -3.13 -m real_game.runner --policy heuristic --expected-save test2 --out real_game/results/heuristic_test2_resume_preview_UNIQUE.json
```

Only if DFHack confirms `test2` is paused and the tree/workshop jobs still need time, continue **manual setup** with one bounded interval at a time, inspecting buildings and wood after each:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File diagnostics/advance.ps1 -Ticks 200 -WallTimeoutSeconds 150 -ExpectedSave test2
& (Join-Path $env:DF_ROOT 'hack\dfhack-run.exe') buildingplan status
```

Once a completed Still and Carpenter's workshop and usable material are verified, resume the unchanged heuristic with a **new output filename**. One day takes about seven minutes on Hermy; supervise each bounded invocation and inspect its report before another:

```powershell
py -3.13 -m real_game.runner --policy heuristic --expected-save test2 --execute --allow-mutation --authorized-copy --steps 2 --advance-ticks 1200 --wall-timeout 600 --out real_game/results/heuristic_test2_resume_UNIQUE.json
```

`real_game/results/` is ignored by Git and holds local-only detailed logs. Never overwrite an existing result file or automatically repeat an uncertain submission. Do not claim production or multi-decision success yet.

## Team work plan (2026-12-07 overnight)

Keep the runtime of the loaded `test2` fortress under explicit human control.
Codex may continue **offline code and tests** overnight, but do not run the game
or issue DFHack mutations while unattended. The current snapshot is a handoff
record, not a promise that the in-memory fortress survived a game restart.

- **Alondra / Hermy runtime:** Own one immutable verified baseline, supervise
  the existing `test2` manual setup, confirm completed workshops and wood
  availability, then obtain one actual non-WAIT submission with its work-order,
  job, inventory, game-clock, and pause evidence. Implement a resumable
  chunked decision scheduler for policy-value/MCTS without changing their
  native seven-day cadence. Preserve original policies and model hash.
- **Ariadna / calibration and heuristic:** Write offline snapshot-based tests
  for real-versus-sim inventory categories (MEAT/FISH/PLANT/DRINK), queued
  orders, completed workshops, and starvation/brewing estimates. Prepare
  a reproducible heuristic comparison on *the same saved baseline* and
  document observations missing from DFHack. No new heuristic optimization
  until at least one real non-WAIT action completes.
- **Ben / GA and real actions:** Implement and mock-test GA's safe designation
  mapping using explicit site-plan blueprints, inspect getplants/quickfort
  dry-run and Buildingplan dependencies, and supply a save-bound action
  compatibility report. Do not substitute unsupported actions or assume
  designating trees/food yields completed jobs.

Independent branches/PRs only. Tests must run offline before a PR; do not merge
untested integration features into `main`. Never alter the original baseline
or use a different fortress for purportedly paired comparisons.

### Next completion gates

1. Hermy: confirm game version, save identity, seven original IDs, and pause.
2. Real game: at least one completed workshop, then a genuine BREW or MAKE_BARREL
   decision (policy-selected), followed by an observable manager-order change.
3. Verification: observe whether a dwarf actually starts/completes that job and
   whether the expected item stock changes; label unverified steps accurately.
4. All four policies: pass read-only previews; GA's extended actions and MCTS's
   reconstructed model remain explicitly approximate.
5. Fair experiments: only after the environment is repeatable, create four
   verified copies of one **identical** post-setup baseline, record identities
   and hashes, and run short supervised trials.

### Performance and failure policy

A verified 1,200-tick day took approximately seven minutes on Hermy. Seven-day
policy intervals could require roughly 49 minutes even before failures.
Do not attempt 84/168-day real benchmarks overnight. Improve performance and
save/restoration reproducibility first. No automatic retry after a freeze,
uncertain submission, or uncertain time advancement; inspect the live fortress
and journal manually before resuming.
