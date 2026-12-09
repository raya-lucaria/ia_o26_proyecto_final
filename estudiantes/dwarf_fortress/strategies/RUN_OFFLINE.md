# Offline continuation

All commands run on Windows PowerShell and use local Python processes. Leave the computer awake and the console running. The simulator and real DFHack adapter are not modified; no real game step is executed. Large data and checkpoints stay in the sibling `dwarf_research_artifacts` directory. The default controller cap is eight hours and only one stage runs at a time.

From the `neural_mcts` worktree root:

```powershell
$root = (git rev-parse --show-toplevel).Trim()
$parent = Split-Path (Split-Path $root -Parent) -Parent
$artifacts = Join-Path $parent 'dwarf_research_artifacts'
$worktrees = Join-Path $parent 'dwarf_research_worktrees'
$bvenv = Join-Path $env:USERPROFILE 'az_venvs\policy_value'
$cvenv = Join-Path $env:USERPROFILE 'az_venvs\neural_mcts'
py -3.13 -m venv $bvenv
py -3.13 -m venv $cvenv
& "$bvenv\Scripts\python.exe" -m pip install -r (Join-Path $worktrees 'policy_value\estudiantes\dwarf_fortress\strategies\policy_value\requirements.txt')
& "$cvenv\Scripts\python.exe" -m pip install -r 'estudiantes/dwarf_fortress/strategies/neural_mcts/requirements.txt'
& "$cvenv\Scripts\python.exe" 'estudiantes/dwarf_fortress/strategies/RUN_OVERNIGHT.py' --dry-run
& "$cvenv\Scripts\python.exe" 'estudiantes/dwarf_fortress/strategies/RUN_OVERNIGHT.py' --resume --search-sims 96 --final-seed-start 3100 --final-seeds 4
```

To run a single stage, add `--only a`, `--only b`, `--only c_generate`, `--only c_train`, or `--only final`. The controller records exact commands, status, exit codes and logs in `reports/overnight_controller.json` and `reports/*.log`. It enforces the total wall cap independently of Codex and kills an over-time subprocess. `--resume` checks existing job status; the stage CLIs also resume from episode or epoch checkpoints. A failed stage stops the sequence and leaves earlier checkpoints usable.

Direct commands from the relevant worktree roots:

```powershell
# A worktree: small smoke or resume demonstration generation
py -3.13 estudiantes/dwarf_fortress/strategies/mcts/cli.py smoke --artifacts $artifacts --max-episodes 5 --max-wall-seconds 60 --max-search-sims 4 --depth 4 --years 0.08
py -3.13 estudiantes/dwarf_fortress/strategies/mcts/cli.py train --artifacts $artifacts --resume --max-episodes 32 --max-wall-seconds 180 --max-search-sims 24 --depth 12 --years 0.25
# B worktree: smoke, resume training, evaluate frozen network
& "$bvenv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/policy_value/cli.py smoke --artifacts $artifacts --max-epochs 2 --max-wall-seconds 30
& "$bvenv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/policy_value/cli.py train --artifacts $artifacts --resume --max-epochs 60 --max-wall-seconds 120
& "$bvenv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/policy_value/cli.py evaluate --artifacts $artifacts --eval-seeds 2 --years 0.25
# C worktree: PUCT trajectories, optional fine-tune, frozen paired benchmark
& "$cvenv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/neural_mcts/cli.py generate --artifacts $artifacts --resume --seed-start 1300 --max-episodes 32 --max-search-sims 96 --depth 12 --max-wall-seconds 360
& "$cvenv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/neural_mcts/train.py --artifacts $artifacts --resume --seed-start 1300 --output improved_v2.pt --max-epochs 40 --max-wall-seconds 120
& "$cvenv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/neural_mcts/cli.py evaluate --artifacts $artifacts --split final --seed-start 3100 --resume --eval-seeds 4 --max-episodes 80 --max-search-sims 96 --depth 12 --max-wall-seconds 3600
```

The legacy C checkpoint is retained for research audit. The frozen final checkpoint selection is recorded in `neural_mcts/CRITICAL_DECISIONS.md`; pass `--checkpoint` to the direct evaluator if a validated C checkpoint is selected. To stop, press Ctrl-C; per-episode and per-epoch atomic checkpoints survive. The research controller's timeout also stops the current process. Do not use final seeds for further parameter selection.
