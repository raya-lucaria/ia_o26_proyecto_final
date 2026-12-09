# Silvia multiscenario GA trials

The recovery branch combines the multiscenario genome and adapter from
`da955c8` with the Windows DFHack runner from `bad60be`. The latter includes
the Hermy evidence at `babf33f`. Use `--policy ga_multi` for the evolved
multiscenario genome. The existing `--policy ga` selects the older genome.
Python 3.12.10 and the standard library suffice for this workflow.

Silvia's running game reported Dwarf Fortress v0.53.17 win64 ITCH and DFHack
53.17-r1 via the client under `DF_ROOT`. Starting through `hack\launchdf.exe`
from that directory brought up the game and client connection.

## Baseline

Hermy's recovered `test2` save is in commit `9b98b30` on
`origin/codex/real-experiment-integration-20261208`, under
`real_game/test_worlds/test2/`. All 17 files were copied from the Git blobs
into Silvia's AppData save folder and verified byte for byte. The trial copy
is named `test2`. Its initial `world.sav` SHA-256 is
`14D27827A2B1399DC7798B6E1B214E897D111CEAA1BC7958098BF9938F38990A`.
The source blobs remain the baseline. The initial copy manifest is stored
locally in `real_game/results/silvia_test2_copy_manifest.json`.

`test2` came from `test1` and is a different embark from `region3`, as
recorded in the [Hermy handoff](RESUME_HERMY.md). The later `autosave 2`
state has a different hash and its clock, inventory and workshop state do
not establish the contents of this copy. Verify those after loading `test2`.

For a new Silvia baseline, save the paused starting fortress and return to
the title menu. Preserve the saved baseline and use
`prepare_hermy_copy.ps1 -SourceName <baseline> -TargetName <trial>` to
make and hash-check a disposable copy. Load the copy in Fortress Mode and
record the copy manifest, world and embark settings, and initial game clock.
Use a fresh verified copy for independent replications. A new embark differs
from Hermy's in world, geography, starting stock, and fortress history.

## Run from the team directory

```powershell
python -u -m real_game.runner --policy ga_multi --allow-approximation --expected-save $trial --out real_game/results/silvia_preview.json
python -u -m real_game.runner --policy ga_multi --allow-approximation --expected-save $trial --execute --allow-mutation --authorized-copy --steps 1 --advance-ticks 2400 --wall-timeout 600 --site-plan $plan --site-ledger $ledger --out real_game/results/silvia_smoke.json
```

Set `$plan` to a save-bound site plan with inspected positions for this
embark and `$ledger` to a fresh designation ledger path. See
[site-plan format](HERMY_RUN.md). Use two game days (2,400 ticks) per
decision. Review the smoke checkpoint for submitted actions, exact tick
advancement, and a paused post-action observation. Use a fresh trial copy
with a new ledger for a 12-decision run from the same baseline.

The runner prints actions, stock, and tick progress and checkpoints its
trial JSON and GA order journal as it goes. The report records requests
constrained by absent workshops or missing site actions. Keep a bounded
archive of completed measurement logs and provenance off the machine.
Submission, inventory change, and observed job completion are distinct
measurements. The fixed genome was evolved offline.

## Continuous overnight invocation

From `estudiantes/dwarf_fortress`, after confirming the current disposable save and using its persistent GA journal and site ledger, set `$journal` and run this one-process 168-decision command:

```powershell
$journal = 'real_game/results/silvia_test2_multi_ga_journal.json'
python -u -m real_game.runner --policy ga_multi --allow-approximation --expected-save $trial --execute --allow-mutation --authorized-copy --overnight --verbose --steps 168 --advance-ticks 2400 --wall-timeout 600 --site-plan $plan --site-ledger $ledger --ga-journal $journal --out real_game/results/silvia_test2_overnight.json
```

The command continues the loaded disposable save; it does not restore or reload it. The process stops on an unrecoverable runner error. Keep the result, journal and ledger paths outside Git.
