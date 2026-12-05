# Dwarf Fortress diagnostics (historical reference)

This directory preserves the original Windows DFHack integration experiments and their associated assertions. The newer simulator and calibration capture code live in `../simulator/`.

From the **team project folder** (`estudiantes/dwarf_fortress/`), with the native Windows game running and `DF_ROOT` pointing to its installation:

```powershell
py -3.13 -m unittest discover -s diagnostics -p "test_*.py"
py -3.13 diagnostics/transport.py --df-root "$env:DF_ROOT"
```

The live scripts use the **recorded disposable save named `test1`**. Never run them against an original or unrelated save. To verify the historical saved end state, while `test1` is loaded and paused:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\diagnostics\test_production.ps1
```

The recorded job IDs, item IDs and stock changes are in `../results/production-cycle.json`; this is historical experiment evidence, not a generic production test.

`advance.ps1` changes game state by unpausing for a bounded number of ticks. Use it **only when the operator has explicitly authorized a disposable experimental save**. Its default expected save name is `test1` and it has a pause watchdog.

The older source-level investigation is under `../research/`. The simulator's live read-only calibration procedure is in `../simulator/CALIBRATION_GUIDE.md`.

All real DFHack behavior must be verified in the current running game. Do not assume a previous run or stored test result is today's live state.
