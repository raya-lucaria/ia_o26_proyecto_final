# Hermy: supervised Dwarf Fortress runs

Status: one REAL heuristic WAIT decision was verified on Hermy, with exact
1,200-tick advancement and pause (see RESUME_HERMY.md). No real brewing/barrel
completion or four-policy survival comparison has been established. Use native
Windows, DF 53.17 and DFHack 53.17-r1.

## 1. Get code and run tests

From a clean checkout, after preserving local changes:

~~~powershell
git fetch origin
git switch feat/real-dwarf-four-strategies
cd estudiantes/dwarf_fortress
py -3.13 -m unittest real_game.test_runner real_game.test_site_actions -v
~~~

Policy-value also needs the **original** trained checkpoint at
artifacts/policy_value/model.pt, or supply --checkpoint C:\MODEL\model.pt.
The trusted checkpoint IS committed in this team fork at the default path. Verify SHA-256 against artifacts/SHA256SUMS.txt (expected f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5).

## 2. World and embark selection (manual, not an agent action)

These four strategies are **fortress-management policies**, not world generators
or embark planners. You first select a generated world, choose an embark site,
and complete the embark normally in the Dwarf Fortress UI.

The agent starts only after a fortress exists and DFHack reports Fortress Mode.
It reads the chosen fortress's actual population, item stocks, and workshops;
it does not choose a new world, biome, or landing position. A different embark
changes what the policy observes and may produce out-of-training-distribution
decisions. For comparison, prepare one identical baseline save copy for each
policy and record the world name/region, site and save-directory identity.
Do not silently compare policies on different embarks.

Before the first test, use a simple site with accessible plants and wood, a
completed Still and Carpenter workshop, suitable barrels and available labor,
otherwise the portable policies may correctly decide WAIT due to unavailable
production. GA needs separately approved Quickfort positions/blueprints for
construction, farm expansion, mining and stockpile actions.

## 3. Launch the real game and pause it

Load an explicitly disposable save COPY in a DFHack-enabled Dwarf Fortress.
Pause the game. Do not use the master save.

~~~powershell
$env:DF_ROOT = 'C:\REPLACE_WITH_GAME_INSTALL'
$exe = Join-Path $env:DF_ROOT 'hack\dfhack-run.exe'
Test-Path $exe
& $exe lua 'print(dfhack.world.ReadPauseState())'
py -3.13 diagnostics/transport.py --df-root "$env:DF_ROOT"
& $exe lua 'print(df.global.world.cur_savegame.save_dir)'
~~~

Remember the exact save DIRECTORY name, not the fortress nickname.

## 4. Four READ-ONLY policy previews

Every output filename must be new.

~~~powershell
py -3.13 -m real_game.runner --policy heuristic --out real_game/results/heuristic_preview.json
py -3.13 -m real_game.runner --policy policy_value --out real_game/results/pv_preview.json
py -3.13 -m real_game.runner --policy mcts --allow-approximation --mcts-simulations 8 --out real_game/results/mcts_preview.json
py -3.13 -m real_game.runner --policy ga --allow-approximation --out real_game/results/ga_preview.json
~~~

MCTS here is reconstructed MODEL-BASED MCTS, not original oracle MCTS.
GA uses an APPROXIMATE projection of unavailable simulator observations.

## 5. First REAL one-action smoke test

~~~powershell
$save = 'REPLACE_WITH_DISPOSABLE_SAVE_DIRECTORY'
py -3.13 -m real_game.runner --policy heuristic --expected-save $save --execute --allow-mutation --authorized-copy --steps 1 --out real_game/results/heuristic_real_001.json
~~~

BREW requires a completed Still; MAKE_BARREL requires a completed Carpenter's
workshop. These and appropriate workers and materials must exist in the real
fortress. A submitted workorder is NOT a completed job.

After verifying the first submission, a supervised run can optionally add
--advance-ticks 1200 --wall-timeout 600. A single real day took about seven
minutes on Hermy; short tests and explicit pause verification are essential.
Do not run 7-day native policy intervals unattended: implement bounded,
restartable tick chunks first. Verify the real game is paused again.
Always restore the same untouched baseline before changing strategies.

## 6. Optional GA site actions (operator-approved only)

For full GA action coverage, the runner can issue real DFHack gathering
designations using getplants and map build/mine designations using Quickfort.

References:
https://docs.dfhack.org/en/53.17-r1/docs/tools/getplants.html
https://docs.dfhack.org/en/53.17-r1/docs/tools/quickfort.html

Create real_game/results/hermy_site_plan.json. The following is NOT executable
without replacing save and coordinates and preparing all blueprints:

~~~json
{
  "expected_save": "REPLACE_WITH_DISPOSABLE_SAVE_DIRECTORY",
  "actions": {
    "GATHER_FOOD": {"designate": "edible_shrubs"},
    "GATHER_WOOD": {"designate": "trees"},
    "EXPAND_FARM": {"blueprint": "farm_one.csv", "positions": [[0,0,0]]},
    "MINE_STONE": {"blueprint": "mine_one.csv", "positions": [[0,0,0]]},
    "BUILD_STILL": {"blueprint": "still_one.csv", "positions": [[0,0,0]]},
    "BUILD_CARPENTER": {"blueprint": "carpenter_one.csv", "positions": [[0,0,0]]},
    "BUILD_STORAGE": {"blueprint": "storage_one.csv", "positions": [[0,0,0]]}
  }
}
~~~

DO NOT USE 0,0,0. Each coordinate must be inspected and authorized for a
designated operation in the currently loaded disposable fort. Quickfort
blueprints must exist under the GAME directory dfhack-config/blueprints.
Use #build for farm/workshops, #place for a food stockpile, and #dig for mining.
Each coordinate represents one approved area/one simulated quantity unit.

Before using a blueprint, preflight it inside DFHack with:
quickfort run NAME.csv --cursor X,Y,Z --dry-run

Delete unverified recipes from the plan. The runner prevalidates the complete
GA action burst, so it will refuse unsupported actions instead of silently
substituting WAIT. After a power interruption the slot ledger prevents
automatic repetition of existing designations.

getplants -n N designates up to N plants PER SPECIES, not N completed
gathering jobs. This is an explicit sim-to-real approximation and must be
reported as such.

~~~powershell
py -3.13 -m real_game.runner --policy ga --allow-approximation --expected-save $save --site-plan real_game/results/hermy_site_plan.json --site-ledger real_game/results/hermy_trial_001_ledger.json --execute --allow-mutation --authorized-copy --steps 1 --out real_game/results/ga_real_001.json
~~~

Use a NEW unique site-ledger file for a newly restored baseline. Never reset
the ledger during an ongoing run.

## 7. Validation order

1. Local offline tests; live read-only connection.
2. Four policy previews.
3. One real workorder or map designation on disposable copy.
4. Bounded unpause and verified pause.
5. Real inventory, job and time changes in next read-only snapshot.
6. Longer supervised runs from identical saved baselines.

Trial logs are atomically updated after each action stage. If a run freezes,
treat a step labeled `submitting_unconfirmed` or `advancing_unconfirmed` as
**potentially mutated**: inspect the game manually before trying again. Never
reuse an output filename or a site-ledger from an interrupted attempt.
A real action submission is not a completed production job.

No real-game survival has been measured by this code yet. Do not treat a
preview, submission, or approximate model-based search as confirmed success.
