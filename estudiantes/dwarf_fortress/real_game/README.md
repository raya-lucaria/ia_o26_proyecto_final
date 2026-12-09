# Supervised Dwarf Fortress 53.17 / DFHack real-game integration

This runner uses the REAL Windows game via DFHack; it never calls the simulator's step() to execute real actions.

STATUS: The real DFHack runner, GA Multi adapter and site actions have been validated on Silvia. Lightweight raw evidence is under `real_game/evidence/`, including a timestamped snapshot recording 22 observed decision entries and a final `advancing_unconfirmed` entry. Simulator results remain separate from real-game observations.

## Setup

Start the existing Dwarf Fortress + DFHack 53.17-r1 installation, create and load an explicitly disposable save copy, and PAUSE the fortress. From Windows PowerShell in estudiantes/dwarf_fortress:

~~~powershell
$env:DF_ROOT = 'C:\REPLACE\WITH\YOUR\Dwarf Fortress'
Test-Path (Join-Path $env:DF_ROOT 'hack\dfhack-run.exe')
py -3.13 diagnostics/transport.py --df-root "$env:DF_ROOT"
py -3.13 -m unittest real_game.test_runner -v
~~~

The policy-value model needs CPU PyTorch and the checkpoint from the [alondra-models-v1 Release](https://github.com/ariadnaquijano/ia_o26_proyecto_final/releases/tag/alondra-models-v1). Set `$env:ARTEFACTOS` to an external artifact root containing `policy_value/model.pt`, or pass its path with `--checkpoint`. The SHA-256 is `f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5`; do not place model weights in Git.

## Read-only previews of all four selected strategies

~~~powershell
py -3.13 -m real_game.runner --policy heuristic --out real_game/results/heuristic_preview.json
py -3.13 -m real_game.runner --policy policy_value --out real_game/results/pv_preview.json
py -3.13 -m real_game.runner --policy mcts --allow-approximation --out real_game/results/mcts_preview.json
py -3.13 -m real_game.runner --policy ga --allow-approximation --out real_game/results/ga_preview.json
~~~

These commands read the real game and run each policy's decision logic. No work orders or time advancement occur. Each output path must be unique.

## Supervised one-step mutation test

Only use an authorized disposable save copy. Use the actual save directory NAME, not the fortress nickname. Start with ONE action and verify it while observing the game.

~~~powershell
py -3.13 -m real_game.runner --policy heuristic --expected-save YOUR_COPY --execute --allow-mutation --authorized-copy --steps 1 --out real_game/results/heuristic_real_001.json
~~~

For bounded time advancement, add --advance-ticks 1200 --wall-timeout 60, which uses the preexisting diagnostics/advance.ps1 watchdog and internal auto-pause. Begin with one controlled test.

Workorder invocation means an order was SUBMITTED; it does not establish that a job was started or completed. Compare manager orders, stock, and game time before and after. Never run multiple controllers against one live fort.

Other policies use --policy policy_value, --policy mcts, or --policy ga; both mcts and ga also require --allow-approximation. An unimplemented action is refused before a multi-action burst is executed.

## Contract differences and blockers

- Heuristic: original portable-v1 policy; WAIT/BREW/MAKE_BARREL.
- Policy-value: original portable-v1 network, CPU PyTorch and trusted checkpoint.
- MCTS: original oracle clones hidden simulator state. On the real game the
  runner builds a **surrogate simulator** from observed stocks; this is a different,
  approximate *model-based MCTS* strategy, not the reported oracle.
- GA: uses a marked approximation of simulator-only features. Its broader
  actions require a **save-bound operator-approved site plan**:
  GATHER_FOOD/GATHER_WOOD use `getplants`; EXPAND_FARM, MINE_STONE and
  workshop/storage construction use exact Quickfort blueprints and cursors.
  Unconfigured actions refuse execution; they are never silently replaced.
- The runner does not generate a world or choose an embark site. Load a world,
  embark and pause a disposable fortress manually before running any policy.
  Compare policies on restored copies of the **same world/site/save baseline**.
- It cannot restore a game save automatically and has not been tested against
  a running game on Hermy. Work orders and designations do not guarantee jobs
  will complete. Silvia evidence records live observations and surviving dwarves;
  the run has not reached a survival endpoint and does not establish indefinite survival.

Follow **[HERMY_RUN.md](HERMY_RUN.md)** for safe setup and **[SILVIA_RUN.md](SILVIA_RUN.md)** for the validated GA Multi command. Confirm pause, save identity, and the site-bound plan before a run.

## GA Multi continuous and demo run

Use the validated site plan and persistent journal/ledger paths from `SILVIA_RUN.md`. A supervised invocation is limited to 12 decisions; `--overnight` allows up to 168 decisions in one process. Add `--verbose` (alias `--demo`) for live observations, selected actions, DFHack commands and advancement heartbeats. The runner checkpoints JSON results and journal state incrementally. This mode does not provide automatic process-restart recovery.

The tracked snapshot is evidence only; live result files and game saves remain local and are not committed.
