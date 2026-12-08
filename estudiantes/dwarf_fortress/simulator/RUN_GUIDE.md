> **Calibration:** For the team GitHub workflow and real DFHack measurements, use [CALIBRATION_GUIDE.md](CALIBRATION_GUIDE.md), [CODEX_CALIBRATION_TASK.md](CODEX_CALIBRATION_TASK.md), and [AGENTS.md](AGENTS.md). Current `real-probe` is a single read-only snapshot, and current `calibrate` only summarizes an already prepared CSV; they do not automatically fit the simulator.

# Team execution and testing guide — v0.2

## 1. Installation on Hermy / teammates' laptops

**Required:** Python 3.10+ (3.13 recommended for the team's current Windows setup), Git (only if using GitHub). No Docker, GPU, Dwarf Fortress, DFHack or pip packages needed to run simulated episodes.

Unzip `dwarf_survival_simulator_v0_2.zip` to a folder **outside the game's installation**. Open PowerShell there. The folder that you open must contain `dfhack_run.py`, `dwarf_sim/`, and `tests/`.

```powershell
py -3.13 --version
py -3.13 -m unittest discover -s tests -v
```

If `py -3.13` is unavailable, use an installed Python 3.10+ interpreter such as `py -3` or `python`. On Linux/macOS use `python3` in place of `py -3.13`. The simulator has **no runtime pip dependencies**.

## 2. Run one experiment and read the report

```powershell
py -3.13 -m dwarf_sim run `
  --scenario convenient `
  --policy threshold `
  --duration-years 1 `
  --seed 42 `
  --out results\threshold_42
```

Find `results\threshold_42\report.json`. It includes survival duration, cause of first death (if any), surviving original IDs, food/drink/water demand and consumption, dwarf-days alive, shortages, production, harvest, construction, simulated time and policy metadata.

For analysis, use `daily.csv` for time series, `events.jsonl` for individual events, `actions.jsonl` for decisions, `transitions.jsonl` for RL-style transitions and `final_state.json` for the end state. For many training episodes you can add `--fast-train` to reduce logs; **do not** use it when you need the full report evidence. Summary `report.json` is still produced.

## 3. Change the game setup

```powershell
py -3.13 -m dwarf_sim run `
  --policy investor `
  --embark mountain `
  --difficulty hard `
  --enemies high `
  --economy scarce `
  --water limited `
  --duration-years 3 `
  --population 7 `
  --seed 20261203 `
  --out results\hard_mountain
```

| Option | Supported values |
|---|---|
| `--scenario` | `convenient` (default), `scarce_food`, `scarce_drinks`, `container_shortage`, `labor_shortage`, `dry_site`, `hostile_site`, `combined_scarcity` |
| `--embark` | `convenient`, `forest`, `mountain`, `dry`, `hostile` |
| `--difficulty` | `easy`, `normal`, `hard`, `brutal` |
| `--economy` | `abundant`, `normal`, `scarce` |
| `--enemies` | `off` (default), `low`, `normal`, `high` |
| `--water` | `auto`, `abundant`, `limited`, `none` |
| `--duration-years` | positive value up to 10; fractions permitted |
| `--population` | number of initial tracked dwarves, 1–100 |
| `--seed` | deterministic Python RNG seed for repeated execution |
| `--decision-days` | simulated whole days between decisions (1–28) |
| `--randomize-start` | seeded random inventory perturbation |
| `--config` | JSON file overriding simulator parameters |
| `--initial-json` | JSON string overriding starting quantities |

For reproducible configurations on Windows use JSON files instead of complex nested PowerShell quoting:

```powershell
py -3.13 -m dwarf_sim run --config configs\example_custom.json --policy threshold --out results\configured
```

Use `python -m dwarf_sim inspect --scenario convenient --seed 42` to print the initial state without playing an episode.

**These setup knobs are coarse analogues, not copies of every real Dwarf Fortress world-generation option.** Enemies are a simple stochastic hazard, not a combat simulator.

## 4. Make fair strategy comparisons

```powershell
py -3.13 -m dwarf_sim benchmark `
  --scenario combined_scarcity `
  --policies wait threshold investor `
  --seeds 101 102 103 104 105 `
  --duration-years 2 `
  --out results\comparison
```

This compares all policies against the same starting preset and list of seeds. By default the initial inventory is **fixed** while subsequent events vary with the seed. Add `--randomize-start` to vary initial inventory **reproducibly**.

Use separate scenario/seed lists for **training**, **validation** and **held-out test**. Keep final test seeds private from algorithm tuning. See `EXPERIMENT_PROTOCOL.md`. Do not compare numbers from different simulator versions without reevaluating all policies.

To test several initial scenarios, run the benchmark once for each scenario. Compare aggregated results outside individual scenario folders; the scenario range should be agreed by the team before final evaluation.

## 5. Implement a teammate's algorithm

Create `my_strategy.py` in this folder (or add a package folder with `__init__.py`). Example:

```python
class MyPolicy:
    def reset(self, observation, config):
        self.t = 0

    def act(self, observation):
        self.t += 1
        if observation["storage"]["drink_units_accessible"] < 20:
            return {"type": "BREW", "quantity": 1}
        return {"type": "WAIT"}

    def observe_transition(self, observation, action, reward,
                           next_observation, terminated, truncated, info):
        pass
```

Run it:

```powershell
py -3.13 -m dwarf_sim run --policy my_strategy:MyPolicy --scenario scarce_food --seed 7 --out results\my_strategy
```

Your policy can internally be a genetic algorithm, MCTS, RL policy, regression predictor or neural network. Each author manages optional ML package dependencies in their own environment. The shared simulator itself remains standard-library-only. **Do not let policy code change the simulator implementation or scoring during an evaluation.**

For code-level training loops:

```python
from dwarf_sim import SurvivalSimulator, make_config

env = SurvivalSimulator(make_config("convenient", years=1, seed=42,
    record_events=False, record_daily=False, record_transitions=False, record_actions=False))
obs, info = env.reset(seed=42)
while True:
    obs, reward, terminated, truncated, info = env.step({"type":"WAIT"})
    if terminated or truncated:
        break
print(env.report()["metrics"]["survival_objective_days"])
```

See `POLICY_CONTRACT.md` for full observation/action vocabulary and `tests/` for examples.

## 6. Familiar DFHack commands in the simulator

Your real command pattern was:

```powershell
$exe = Join-Path $env:DF_ROOT 'hack\dfhack-run.exe'
& $exe lua 'print(#dfhack.units.getCitizens())'
& $exe workorder MakeBarrel 2
```

For the simulator the **arguments are intentionally similar**, but the executable is Python:

```powershell
py -3.13 dfhack_run.py start convenient
py -3.13 dfhack_run.py help
py -3.13 dfhack_run.py lua 'print(2+2)'
py -3.13 dfhack_run.py lua 'print(#dfhack.units.getCitizens())'
py -3.13 dfhack_run.py lua 'print(dfhack.world.ReadCurrentTick())'
py -3.13 dfhack_run.py lua 'print(dfhack.world.ReadPauseState())'
py -3.13 dfhack_run.py lua 'dfhack.world.SetPauseState(true)'
py -3.13 dfhack_run.py workorder MakeBarrel 2
py -3.13 dfhack_run.py workorder CustomReaction BREW_DRINK_FROM_PLANT 1
py -3.13 dfhack_run.py tick 1200
py -3.13 dfhack_run.py status
```

You can optionally set `$exe = '.\sim_dfhack.cmd'` in PowerShell and use `& $exe help`, `& $exe workorder MakeBarrel 2`, etc. **The batch launcher is provided as convenience but cannot be executed/tested in this Linux build environment.** The direct Python commands above are the tested path.

The simulator does not evaluate arbitrary Lua. Its tick command advances **whole simulated days** (multiples of 1200 ticks), not individual game ticks. It cannot run real Dwarf Fortress plugins or execute unrecognized work orders. The persistent simulator session is `.dwarf_sim_session.json`; delete or rename this *simulator file* to start a new independent session. After a manual simulator session reaches its configured endpoint, a report is written under `session_reports/`.

## 7. Inspect the uploaded DFHack archive safely

```powershell
py -3.13 -m dwarf_sim source-audit `
  --hack-zip 'C:\path\to\hack.zip' `
  --exe 'C:\path\to\Dwarf Fortress.exe' `
  --out results\source_audit.json
```

This reads ZIP entries and Windows executable headers. It does **not** execute code from the archive, run the game, or extract binaries. Your supplied archive was inspected during the build; see `reference/inspected_sources.json` and `SOURCE_EVIDENCE.md`.

## 8. Collect real observations later (Hermy, Lud, Silvia)

Run the genuine Dwarf Fortress and DFHack on each machine, load a **disposable** fortress, and keep it paused. Use the same game/DFHack version, scenario and recorded save identity. Set `DF_ROOT` to the folder containing `hack/` and `data/` (it is NOT your simulator source folder).

```powershell
$env:DF_ROOT = 'C:\Games\DwarfFortress-53.17'
py -3.13 -m dwarf_sim real-probe --df-root "$env:DF_ROOT" --out results\real_snapshot.json
```

The read-only probe now collects item IDs, materials, stack units, flags, containers, currently living citizen IDs, year-relative ticks, manager orders and buildings. It **does not** prove accessibility/pathing, job completion, dwarf needs or calibrated demand. For named capture and comparison commands, see `CALIBRATION_GUIDE.md`. The full game executable and DFHack still need to be installed together; `hack.zip` alone is not a complete game installation.

## 9. Calibrate consumption / production from actual measurements

Create a CSV using the column format in `examples/measurements_TEMPLATE.csv` from real-game experiments, **not** simulator output. Suggested records: process, duration_ticks, input_units, output_units, dwarf_days, consumed_units, worker_skill, notes.

```powershell
py -3.13 -m dwarf_sim calibrate --input real_measurements.csv --out results\real_calibration.json
```

For food/drink: `consumed_units / dwarf_days`. For production: `output_units / input_units` and average duration in days. The tool summarizes observations; it does not silently alter simulator parameters. Edit a versioned config only after reviewing the evidence and documenting changes.

## 10. Publish in the team GitHub repository

Your fork is a **course submission repository**. Keep your implementation under `estudiantes/dwarf_fortress/`. Preserve the existing `proyecto.toml`, `README.md` with `## Cómo correrlo`, `BITACORA.md`, license and professor-required Docker files. Do **not** copy the uploaded DLLs, EXE, full game, save files or giant model weights into Git.

Every teammate pushes only their strategy and tests on a feature branch; the central evaluator runs all strategies against the same frozen simulator code and scenario–seed sets. The main game adapters must be maintained centrally. This package does **not** implement autonomous control of the real game yet.
