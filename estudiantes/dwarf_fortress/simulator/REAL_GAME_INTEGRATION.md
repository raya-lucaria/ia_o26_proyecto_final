# Later: transfer policies to real Dwarf Fortress on Hermy, Lud and Silvia

**Status:** A read-only DFHack probe and portable observation converter are implemented. Real action execution, time advancement, reset/restore and policy deployment remain **NOT IMPLEMENTED**. The portable simulator adapter is unit tested; the real adapter can only observe a loaded fort or recorded snapshot.

The team has previously verified read-only DFHack transport in native Windows, with prototype code in the class fork's `ariadna/pruebas` development branch. It is *not* part of the current simulator distribution. Merging it should be a separate scoped integration task.

## What should be shared between simulation and the real game

All strategies should target:

```python
class Policy:
    def reset(self, observation, config): ...
    def act(self, observation): ...
    def observe_transition(self, observation, action, reward,
                           next_observation, terminated, truncated, info): ...
```

The real-game adapter must translate low-level game data to the same **public observation schema** and convert approved actions into *legitimate game orders*. If an action cannot be supported, the adapter reports it as unsupported and the shared action space is restricted. Do not silently simulate construction while claiming it happened in real Dwarf Fortress.

## Integration gates

1. **Real game process and version:** verify DF 53.17 and DFHack 53.17-r1; no game files inside repository.
2. **Read-only transport:** locate `DF_ROOT/hack/dfhack-run.exe`; verify loaded Fortress Mode and safe JSON output parser.
3. **Disposable test save:** a master save preserved, separate test copy authorized, started paused.
4. **Actual consumption:** inspect original dwarf IDs, food/drink needs, items by material and usable location; measure unit consistency.
5. **Actual production:** run real brew and barrel work orders, observe completion and work times; don't confuse a queued order with successful production.
6. **Tick control:** verify absolute time across years and bounded advancement/pause with an external watchdog; don't assume the simulator's day-level `tick` command is a real DFHack function.
7. **Reset reproducibility:** repeat a short experiment with save copies and log randomness/automation.
8. **Supported investments:** only expose workshop/farm/storage construction actions that have been tested with ordinary resources and normal labor.
9. **Policy equivalence:** run the simplest threshold baseline both in simulator and game; compare states, valid actions and observed outcomes.
10. **Multi-machine:** only after the adapter passes on one machine, run on Lud and Silvia with the same versions, commits, scenario manifests and independent saves.

The real game may not disclose hunger, thirst, future crop timer or worker internal variables with the same precision as the simulator. For scientifically honest transfer, either restrict both environments to a common observable subset or explicitly study the information gap.

## Execution architecture

```text
policies/   (same modules, independently authored by teammates)
       |
       v
shared Policy & Observation & Action contract
       |                       |
       v                       v
SurvivalSimulator          RealDwarfEnvironment (future)
Python in-memory           Windows Python -> DFHack -> running game
       |                       |
       v                       v
same report/benchmark interface, after verified semantics
```

A standalone Python simulator and a running Dwarf Fortress client cannot literally have identical shell executables; the provided `dfhack_run.py` mimics only several known command *strings*. The **supported high-level policy API**, not arbitrary Lua, is the intended compatibility layer.

## Team and course precautions

The official class repository accepts student work only in `estudiantes/dwarf_fortress/`; it requires a README with `## Cómo correrlo`, `proyecto.toml`, `BITACORA.md`, license, and a buildable Docker configuration for the final deliverable. Do not overwrite instructor files or upstream submission metadata when integrating this package. A working Python-only simulator does not alone demonstrate real-game control.

Real-game training is expected to be slower and more fragile. Keep separate save copies on Hermy, Lud and Silvia, compare each policy on the same evaluation scenarios, and never run two agents against one live fortress process concurrently.


## New in v0.2: safe read-only starting point

Use `python -m dwarf_sim real-probe --df-root <full-game-folder> --out results/real_snapshot.json` with the full DFHack installation running and a paused fortress. The probe validates only world state, citizen count, year-relative ticks and coarse item/flag counts. `SOURCE_EVIDENCE.md` records the actual Lua API statements in the supplied `hack.zip`. **Real game action execution, bounded tick advancement, reset/restore and policy deployment remain future tasks.**
