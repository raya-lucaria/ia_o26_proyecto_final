# Standalone recovery commands (PowerShell)

**Completion update (2026-12-05):** The corrected final comparison is complete and verified at 80/80 episodes. The resume command below is retained for reproduction or interruption recovery; it now skips all valid episodes. Run `VERIFY_FINAL_3100.py --artifacts <existing-artifacts>` for the strict file, manifest, checkpoint, and configuration audit. See [FINAL_3100_REPORT.md](FINAL_3100_REPORT.md) for the final comparison. No more training or evaluation is pending.

Run from the `research/neural-guided-mcts` worktree root, with the existing project virtual environments. The script calls local Python only and starts one process at a time. Its default total cap is 900 seconds and its worker RSS cap is 1024 MB; each stage has a separate episode/epoch cap. Keep the laptop awake while it runs. No Codex session is required. Large artifacts remain in the existing sibling `dwarf_research_artifacts` directory; for Lud, supply a copied artifact directory with `-Artifacts`.

```powershell
$launch = 'estudiantes/dwarf_fortress/strategies/RUN_RECOVERY.ps1'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launch -Stage final -DryRun
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launch -Stage a -MaxWallSeconds 180
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launch -Stage b -MaxWallSeconds 120
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launch -Stage c_generate -MaxWallSeconds 360
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launch -Stage c_train -MaxWallSeconds 120
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $launch -Stage final -MaxWallSeconds 900
```

The A/B/C training stages above are already complete at their current caps and should return without repeating episodes or epochs. The final stage resumes the corrected **3100–3103** frozen comparison, preserving the three valid 3100 files. It uses the original B model, 96 simulations per decision for both UCT and PUCT, four scarcity scenarios, 84-day horizon, and 80 policy episodes. Only three are verified complete. Do not use `--seed-start 3000` for the corrected final comparison. The old 3000 output is diagnostic.

Direct smoke tests, from the corresponding worktree root (set `$artifacts` to a new temporary directory for a fresh smoke):

```powershell
$artifacts = Join-Path $env:TEMP 'az_new_smoke'
py -3.13 estudiantes/dwarf_fortress/strategies/mcts/cli.py smoke --artifacts $artifacts --max-episodes 3 --max-search-sims 2 --depth 3 --years 0.02 --max-wall-seconds 60
& "$env:USERPROFILE\az_venvs\neural_mcts\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/neural_mcts/cli.py smoke --artifacts $artifacts --checkpoint '<existing-artifacts>\policy_value\model.pt' --max-episodes 5 --max-search-sims 2 --depth 3 --years 0.02 --max-wall-seconds 60
```

The B smoke trainer needs A demonstrations, so use a separate copy of the existing demonstration directory, then run `policy_value/cli.py smoke --artifacts <copy> --max-epochs 2 --max-wall-seconds 30`; it writes `smoke.pt`. Use `--resume` to continue an existing model. To inspect artifacts without changing them:

```powershell
& "$env:USERPROFILE\az_venvs\neural_mcts\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/RECOVER_ARTIFACTS.py --artifacts '<existing-artifacts>'
```

The launcher writes exact commands, status and logs under `reports/`. `partial` means the wall cap ended before the target count; rerun the same command. Final reporting after completion:

```powershell
& "$env:USERPROFILE\az_venvs\neural_mcts\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/neural_mcts/cli.py report --artifacts '<existing-artifacts>' --split final --seed-start 3100
```

The current policy order is WAIT, portable threshold, B network, oracle UCT, oracle PUCT. Final seeds must not be used to select weights or tune search. The simulator and real game are separate; the DFHack adapter remains read-only.
