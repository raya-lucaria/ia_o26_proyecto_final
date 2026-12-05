# Read-only probe

Set `DF_ROOT` to the local installation. Run `python diagnostics/transport.py` (or add `--df-root PATH`) from the repository; this only reads a snapshot. Run `python -m unittest discover -s diagnostics -p 'test_*.py'` for parser/safety tests. The repository venv and `py` launcher were unavailable from the current sandbox, so execution is unverified. The live read-only Lua equivalents and raw outputs are in `research/FEASIBILITY.md`.

For a live experiment, identify and authorize a disposable timeline, verify paused Fortress Mode, and capture a before snapshot. Keep large logs out of Git.

## Completed production experiment

The authorized experimental fortress `test1` completed a wooden barrel and one plant brewing job. The measured item changes and job/item IDs are in `results/production-cycle.json`. Run the live assertion while that fortress is loaded and paused:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\diagnostics\test_production.ps1
```

`diagnostics/advance.ps1` advances only a loaded, paused fortress with the expected save name. It schedules an in-game pause callback and has a wall-clock watchdog that pauses the game on timeout. Example:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\diagnostics\advance.ps1 -Ticks 100 -WallTimeoutSeconds 90
```

The live assertion is tied to the recorded final tick and item IDs. It verifies this completed experiment; it is not a reset or replay harness.
