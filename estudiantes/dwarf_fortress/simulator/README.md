# Dwarf Survival Simulator — Python v0.2

**A headless, configurable, reproducible research simulator of a small Dwarf Fortress survival economy.** All team members can run the same Python code locally; policies for heuristics, genetic algorithms, neural networks, tree search, or reinforcement learning share the same state/action/step interface.

**It is not Dwarf Fortress.** It represents the requested *categories* of game variables, not every mechanic or the exact game physics. Its unmeasured delays, difficulty, mortality, labor and enemy rules remain explicit approximations. Synthetic survival results must not be reported as real-game survival results.

## Documentation

- **[RUN_GUIDE.md](RUN_GUIDE.md):** installation, PowerShell/Linux commands, game settings, custom policies, tests and reports.
- **[CALIBRATION_GUIDE.md](CALIBRATION_GUIDE.md):** GitHub integration, live DFHack calibration procedure and PowerShell commands.
- **[CODEX_CALIBRATION_TASK.md](CODEX_CALIBRATION_TASK.md):** bounded Codex task for reliable real-game measurement.
- **[AGENTS.md](AGENTS.md):** persistent calibration/engineering instructions for Codex.
- **[POLICY_CONTRACT.md](POLICY_CONTRACT.md):** fixed interface for teammates' algorithms.
- **[MODEL_CARD.md](MODEL_CARD.md):** exact versus approximate mechanics and known limitations.
- **[SOURCE_EVIDENCE.md](SOURCE_EVIDENCE.md):** findings from the uploaded DFHack 53.17-r1 `hack.zip` and uploaded game executable.
- **[EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md):** reproducibility, fixed-versus-varied states, training/evaluation fairness.
- **[SCENARIOS.md](SCENARIOS.md):** simplified embark/scarcity presets.
- **[REAL_GAME_INTEGRATION.md](REAL_GAME_INTEGRATION.md):** what remains to be done on Hermy, Lud and Silvia.

## Start in one minute

Open a terminal in the extracted folder. Python 3.10+ only; no pip installation required.

```powershell
py -3.13 -m unittest discover -s tests -v
py -3.13 -m dwarf_sim run --policy threshold --scenario convenient --duration-years 1 --seed 42 --out results\first_run
py -3.13 -m dwarf_sim benchmark --policies wait threshold investor --scenario combined_scarcity --seeds 11 22 33 --duration-years 2 --out results\comparison
```

On Linux replace `py -3.13` with `python3`.

Every completed `run` produces `report.json`, `daily.csv`, `events.jsonl`, `actions.jsonl`, `transitions.jsonl`, and `final_state.json`. A benchmark produces a folder per policy/seed plus `comparison.csv` and `comparison.json`.

Read-only measurement now supports named `capture` snapshots and `compare-snapshots` reports; see [CALIBRATION_GUIDE.md](CALIBRATION_GUIDE.md) and [CALIBRATION_STATUS.md](CALIBRATION_STATUS.md). Inventory differences alone never become consumption estimates.

## Scope implemented

| Requested category | Representation |
|---|---|
| Time | absolute ticks, year-relative ticks, day/month/season/year (1,200 ticks/day, 336 days/year) |
| Population | original citizen IDs, living/dead flags and recorded cause of death |
| Needs | hunger, thirst, health, fatigue, stress, injury, water-only days |
| Inventories | item type, material, quantity, usable/inaccessible/forbidden/rotten states |
| Storage | individual barrels, available/occupied/reserved/inaccessible containers, drink contents |
| Infrastructure | Stills, Carpenters, farm tiles, storage capacity, delayed construction |
| Labor | available/working dwarves, individual skills, job assignments, fatigue |
| Production | queues, workshop throughput, assigned workers, job start/completion events |
| Agriculture | plump-helmet seeds, field tiles, growing stages, random harvests |
| Environment | coarse embark type, water supply, finite resources, optional simplified raids/hazards |

Only a **subset of DFHack command syntax** is supported by the simulator's `dfhack_run.py` bridge. It recognizes familiar `lua` citizen/time/pause expressions and `workorder` for `MakeBarrel` and brewing. It deliberately rejects arbitrary Lua. You can also use the tiny Windows `sim_dfhack.cmd` launcher to keep the `& $exe <command>` calling pattern (untested on a Windows host; direct Python invocation is the portable default).

## Read-only verification against the uploaded tools

`hack.zip` is an actual DFHack toolkit with documentation headed **DFHack 53.17-r1** and its Windows `dfhack-run.exe`. The uploaded `Dwarf Fortress.exe` is an x86-64 PE binary. Neither binary was executed. The archive contains DFHack scripts and docs, **not the complete game's `data/vanilla` definitions or a playable fortress**. See `SOURCE_EVIDENCE.md`.

```powershell
py -3.13 -m dwarf_sim source-audit --hack-zip "C:\path\to\hack.zip" --exe "C:\path\to\Dwarf Fortress.exe" --out results\source_audit.json
```

On a teammate's machine that has a full running DFHack installation, use an optional read-only probe:

```powershell
py -3.13 -m dwarf_sim real-probe --df-root "$env:DF_ROOT" --out results\real_snapshot.json
```

The probe **does not queue jobs, change the save, or unpause**. It requires the user to have launched the real game, loaded a fortress, and set `DF_ROOT` to the local game folder. A read-only capture succeeded on 2026-12-04; see the status note.

## Team and course workflow

For your fork of the course repository, integrate the source **inside** `estudiantes/dwarf_fortress/` on an internal branch. Do not replace the instructor's root files, the team's proposal, its `BITACORA.md`, or the official Docker deliverable. Keep real game binaries, archives, saves, large logs, model weights and secret configuration outside Git. Docker is not required to run this simulator, although the course requires a buildable Docker-based final submission.
