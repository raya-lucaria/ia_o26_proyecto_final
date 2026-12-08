# Supervised Dwarf Fortress 53.17 / DFHack real-game integration

This runner uses the REAL Windows game via DFHack; it never calls the simulator's step() to execute real actions.

STATUS: Hermy verified one real heuristic WAIT decision with exactly 1,200 in-game ticks advanced and a paused end state (see RESUME_HERMY.md). No live non-WAIT production completion or four-policy survival comparison has been verified. Previous simulator scores remain simulator-only.

## Setup

Start the existing Dwarf Fortress + DFHack 53.17-r1 installation, create and load an explicitly disposable save copy, and PAUSE the fortress. From Windows PowerShell in estudiantes/dwarf_fortress:

~~~powershell
$env:DF_ROOT = 'C:\REPLACE\WITH\YOUR\Dwarf Fortress'
Test-Path (Join-Path $env:DF_ROOT 'hack\dfhack-run.exe')
py -3.13 diagnostics/transport.py --df-root "$env:DF_ROOT"
py -3.13 -m unittest real_game.test_runner -v
~~~

The policy-value model needs CPU PyTorch and the checkpoint at artifacts/policy_value/model.pt.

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
  will complete, and no real survival results exist yet.

Follow **[HERMY_RUN.md](HERMY_RUN.md)** for the exact safe sequence,
including read-only previews, a bounded one-step smoke test, site plans for GA
and per-step recovery logs. Do not start unattended trials before validating
pause, save identity and actual inventory/job changes on Hermy.

## Evidence boundary and observation improvement

The live DFHack inventory contains distinct `MEAT` and `FISH` item types, while
portable policies expect `FOOD`. The runner derives a transparent `FOOD` proxy
from separately observed food item types, without combining `PLANT`; the derived
field does **not** establish edibility or path accessibility. Offline regression
coverage was added. Hermy must verify this against its own snapshots before
using policy outputs as survival evidence.

Real-game decision cadence is 1 day for heuristic/GA and 7 days for policy-value
and model-based MCTS. Current bounded advancements cannot safely execute an
entire 7-day interval on Hermy at the recorded ~7 minutes per in-game day.
Implement restartable tick chunks and independent per-chunk verification
before longer trials. Do not silently change the pretrained policy cadence.
