# Calibration guide — Windows + DFHack 53.17-r1

All Python commands below run from the simulator directory containing `dwarf_sim/`. The project runs locally with Python 3.10+; Python 3.13 is shown for the team's Windows setup. No Docker or WSL is required.

## 0. Preserve the course repository and game

The official repository is a fork, `https://github.com/ariadnaquijano/ia_o26_proyecto_final`. The professor's proposal PR is open. Work only in `estudiantes/dwarf_fortress/`, using a new feature branch. **Do not merge into the fork's `main` or open another upstream course PR** until the team coordinates the proposal.

Do not copy `Dwarf Fortress.exe`, `hack.zip`, installed `hack/`, save files, model weights, or real data logs into Git. Only commit source, tests, specifications and small anonymized evidence summaries.

## 1. Add the simulator to a *local clone* of the team's fork

Download and extract the updated simulator ZIP somewhere outside the game installation, for example to `C:\Users\<you>\Downloads\simulator-calibration\dwarf_survival_sim_v0_2`.

In **PowerShell** (not the DFHack in-game console), replace `$src` with the extracted folder:

```powershell
$repo = Join-Path $HOME 'Projects\ia_o26_proyecto_final'
# If not already cloned:
# New-Item -ItemType Directory -Force (Split-Path $repo) | Out-Null
# git clone https://github.com/ariadnaquijano/ia_o26_proyecto_final.git $repo
Set-Location $repo
git status --short
# Stop and preserve/commit/stash any unexpected local modifications before switching branches.
git fetch origin
git switch -c feat/simulator-calibration origin/chore/clean-workflow-foundation

$src = 'C:\CHANGE\ME\dwarf_survival_sim_v0_2'
$dest = Join-Path (Get-Location) 'estudiantes\dwarf_fortress\simulator'
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item -Path (Join-Path $src '*') -Destination $dest -Recurse -Force
Set-Location $dest
```

If the branch already exists locally, use `git switch feat/simulator-calibration` instead of creating it again. The base branch contains the draft workflow docs and team root `AGENTS.md`. A branch named `feat/simulator-calibration` should later be submitted as an **internal** PR targeting `chore/clean-workflow-foundation` while the professor's proposal is open. The copied files contain an additional simulator-specific `AGENTS.md`.

### Verify the simulator before touching the live game

```powershell
py -3.13 --version
py -3.13 -m unittest discover -s tests -v
py -3.13 -m dwarf_sim run --scenario convenient --policy threshold --duration-years 0.05 --seed 42 --out results\local_smoke
Get-Content results\local_smoke\report.json
```

You should get a passing unit-test suite and a **synthetic** survival report. A synthetic run does not calibrate anything.

## 2. Connect to the installed game safely

1. Open the existing Windows Dwarf Fortress + DFHack installation **normally**.
2. Load the fortress and pause it. No interactive game changes are needed for the first probe.
3. In a separate PowerShell terminal, from the simulator folder, point `DF_ROOT` to the **game directory** (the one containing `hack` and `data`).

```powershell
$env:DF_ROOT = 'C:\CHANGE\ME\DwarfFortress-53.17'
$exe = Join-Path $env:DF_ROOT 'hack\dfhack-run.exe'
Test-Path $exe
& $exe help
& $exe lua 'print(2+2)'
& $exe lua 'print(#dfhack.units.getCitizens())'
& $exe lua 'print(dfhack.world.ReadPauseState())'
```

These commands only read state. Pause the fortress manually before capturing. Do **not** start another game/DFHack instance on the same RPC port without planning.

### Existing read-only snapshot

```powershell
py -3.13 -m dwarf_sim real-probe --df-root "$env:DF_ROOT" --out results\real_baseline.json
Get-Content results\real_baseline.json
```

The current `real-probe` saves one detailed read-only snapshot. It records item IDs, material tokens, stack units, flags, containment, living citizen IDs, manager orders and buildings. It does not observe direct consumption, completed job history, true path access, or job start/finish times. A successful probe is only the first calibration prerequisite.

### Capture and compare (implemented)

```powershell
# From estudiantes\dwarf_fortress\simulator, with DF_ROOT set to the installed game:
py -3.13 -m dwarf_sim capture --df-root "$env:DF_ROOT" --name idle_before --out-dir results\measurements
# Note the exact saved filename printed by the command. No game action occurs here.
# After a separately authorized, bounded manual experiment on a disposable save:
py -3.13 -m dwarf_sim capture --df-root "$env:DF_ROOT" --name idle_after --out-dir results\measurements
py -3.13 -m dwarf_sim compare-snapshots --before results\measurements\idle_before_<timestamp>.json --after results\measurements\idle_after_<timestamp>.json --out results\measurements\idle_comparison.json
Get-Content results\measurements\idle_comparison.json
```

Replace `<timestamp>` with the full UTC timestamp printed by each capture. Captures are never overwritten. The report gives elapsed ticks/days using year plus year-relative tick, item ID and stock changes, container occupancy changes, roster changes, and possible confounders. `flag_usable_units` excludes forbidden, in-job and rotten stacks but **does not prove physical access**. A missing baseline citizen is reported as status unknown; current citizens are not proof of who was present at embark. `validated_measurement_rows` remains empty until an event-level measurement can isolate consumption or a job's inputs, outputs and duration. Do not copy stock deltas into the calibration CSV.

To exercise the comparison without a game, use the deliberately synthetic fixture:

```powershell
py -3.13 -m dwarf_sim compare-snapshots --before examples\synthetic_before.json --after examples\synthetic_after.json --out results\synthetic_comparison.json
```

It crosses year 5 to 6 by 200 ticks and adds a new drink stack while one existing stack shrinks. The total drink change is +2 units. The correct consumption result is `NOT IDENTIFIABLE`; the fixture is **not real evidence**.

**Read-only status on this machine (2026-12-04, VERIFIED_LIVE):** Installed DF `v0.53.17 win64 ITCH` and DFHack `53.17-r1` responded from `DF_ROOT`. A paused, loaded fortress yielded year 5, year-relative tick 16801 (matching `df.global.cur_year_tick`), 7 currently living citizens, 744 item records, 0 manager orders and 1 building. The local snapshot is `results/measurements/status_20261204T172727401499Z.json` and is ignored by Git. No simulation time was advanced. Cross-year behavior is UNIT_TESTED with synthetic data, not VERIFIED_LIVE.

## 3. Use Codex for measurement tooling

Run Codex from the team folder (`estudiantes/dwarf_fortress`), not inside the game installation:

```powershell
Set-Location (Split-Path (Get-Location))
codex
```

Paste the contents of `simulator/CODEX_CALIBRATION_TASK.md` as the initial task, or instruct Codex to read and execute that file. It must inspect the real repository and source; do not paste errors back and forth between ChatGPT and Codex.

The collector and comparison commands above are implemented. They do not authorize or automate a game experiment.

## 4. Prepare a controlled real-game experiment (only after the collector works)

First preserve a master fortress. Use the game's save / new-timeline procedure to create a disposable **experiment copy**. Verify in-game which save is loaded. Keep the original untouched. A read-only snapshot can run on any loaded fort; *advancing time or issuing orders* must use the explicitly disposable copy.

Before an **idle/consumption interval**, the human experiment owner must identify the disposable save by name, authorize the specific manual time advance, set a maximum tick/time limit, verify a before snapshot, designate a person to watch the running game and pause immediately on a problem or at the limit, and capture an after snapshot. No unattended run is part of this phase.

For that interval:

1. Record a read-only **before** snapshot with the new collector, including dwarf IDs, inventory by ID/material and actual time.
2. Keep population, outside threats, active jobs, food production, brewing, hauling/stock transfers, trade and spoilage **controlled or explicitly logged**. Avoid assuming they are absent.
3. In the disposable copy only, manually unpause for a **short, bounded** interval under supervision; pause promptly and record the **after** snapshot.
4. Determine whether observed food/drink decreases can be attributed to consumption. If production, spoilage, trade, inventory access, or missing events prevent separation, **mark the consumption estimate not identifiable** and repeat with improved instrumentation rather than guessing.
5. Record `dwarf_days = sum_i(alive_days_i during interval)`, and measured `consumed_units` only where supported. Estimate `c_f` and `c_d` as the sum of consumed units divided by sum of dwarf-days over qualified observations.
6. Track water consumption separately. Drink stock is not identical to hydration and an empty barrel is not equivalent to an unoccupied container in every game situation.

For **production trials**, use separate, authorized experiments to measure one brew job, one barrel job, one planting/harvest cycle, and then construction. Record true job **start and finish times** (queue latency separately), input/output item units, returned seeds, container occupancy, worker availability/skill, and event provenance. Do not infer a complete job from successful queue submission.

Do **not** start time-advancing automation or unattended overnight runs until Codex verifies bounded tick advancement, reset/reload, timeout recovery and the pause watchdog on a disposable save.

## 5. Prepare calibration CSV (current command supported)

The existing summarizer accepts the fields in `examples/measurements_TEMPLATE.csv`:

```csv
process,duration_ticks,input_units,output_units,dwarf_days,consumed_units,worker_skill,notes
```

Supported process values: `plant`, `harvest`, `brew`, `make_barrel`, `build_still`, `build_carpenter`, `expand_farm`, `food_consumption`, `drink_consumption`, `water_consumption`.

- `duration_ticks`: elapsed **simulation ticks**, verified across year boundaries.
- `input_units` / `output_units`: measured material/resource units for one process, not invented constants.
- `dwarf_days`: cumulative alive dwarf-days for a measured consumption interval.
- `consumed_units`: directly observed or defensibly isolated consumption in the same interval.
- `worker_skill`: actual measured skill if available; blank if not observable.
- `notes`: trial/scenario identifier, save identity (non-sensitive), before/after evidence paths and uncertainties. For detailed provenance, retain a separate manifest.

**Do not fill the sheet with the sample simulator reports or use the blank template as if it were data.** Record ambiguous trials separately rather than injecting them into clean summary statistics.

Once `results\real_measurements.csv` contains valid real observations, run:

```powershell
py -3.13 -m dwarf_sim calibrate --input results\real_measurements.csv --out results\calibration_summary.json
Get-Content results\calibration_summary.json
```

The current command outputs descriptive statistics; **it does not alter simulator mechanics automatically**. A separate, reviewed change must map supported estimates into versioned config parameters, update regression tests, and compare predictions to held-out real-game trials.

## 6. Commit / share with the team only after local verification

In your local fork checkout:

```powershell
Set-Location $repo
git status --short
git add estudiantes/dwarf_fortress/simulator
# Review exact staged files. Never stage your DF installation, saves, results, or credentials.
git diff --cached --stat
git diff --cached --name-only
git commit -m 'feat: add reproducible survival simulator and calibration setup'
git push -u origin feat/simulator-calibration
```

Open an **internal draft PR** at `ariadnaquijano/ia_o26_proyecto_final`: head `feat/simulator-calibration`, base `chore/clean-workflow-foundation` (or the team-approved integration branch), **not** the professor's upstream repository. Ask teammates to run unit tests before developing policies. Keep large calibration logs outside Git and commit only small documented evidence artifacts.

## Troubleshooting boundaries

- Missing `dfhack-run.exe`: wrong `DF_ROOT`, wrong archive layout, or DFHack installation not present.
- Probe fails while DF is closed: launch the DFHack-enabled game and load Fortress Mode first.
- No elapsed ticks: paused game; do not invent consumption rate.
- Stock delta cannot be assigned to consumption: report unidentifiable, instrument production/spoilage/events.
- Python tests fail: Codex owns diagnosing and fixing the simulator implementation; do not rewrite scientific rules to make tests pass.
- Windows execution permissions/sandbox errors: Codex should present the minimum exact user command; no blanket privilege escalation.
