# Experiment B: local policy–value result

Windows 11, Python 3.13, PyTorch 2.6.0+cpu, no CUDA. Dedicated venv under a short user-profile path avoids Windows long-path failures in the OneDrive worktree. The trained model is 79,222 bytes, SHA-256 `F5869834839FBF32A3794FA4F2D480B77AD61806391DC927848E7A36452C4FD5`. Dataset SHA-256 (ordered JSONL concatenation) `95701b9a52418fa5a8195abefb7a0b9fe2f3effd64b6889541961ea02f1e981d`; teacher is `oracle_search`. The 214 train and 74 validation rows use disjoint seed groups from A's 288 real demonstrations. Checkpoint and dataset stay outside Git.

From this worktree root:

```powershell
$artifacts = Join-Path (Split-Path (git rev-parse --show-toplevel).Trim() -Parent) 'dwarf_research_artifacts'
$venv = Join-Path $env:USERPROFILE 'az_venvs\policy_value'
py -3.13 -m venv $venv
& "$venv\Scripts\python.exe" -m pip install -r estudiantes/dwarf_fortress/strategies/policy_value/requirements.txt
& "$venv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/policy_value/cli.py train --artifacts $artifacts --max-epochs 60 --max-wall-seconds 120
& "$venv\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/policy_value/cli.py evaluate --artifacts $artifacts --eval-seeds 2 --years 0.25
```

The trainer writes `policy_value/model.pt` atomically each epoch and `progress.json`; add `--resume` to continue to a larger `--max-epochs`. A 2-epoch smoke test and a real 60-epoch run passed. Last validation loss: 1.3159 (policy 1.3061, value 0.00987); best observed at epoch 58 was 1.3155. Training elapsed 3.60 seconds (excluding Python/PyTorch startup). The frozen network was evaluated with no search on two seeds × four scarcity scenarios, 84-day horizon:

| Policy | Mean days | Median days | Capped | Eight-episode wall time |
|---|---:|---:|---:|---:|
| WAIT | 38.25 | 28 | 0% | 0.096 s |
| Portable threshold | 54.75 | 56.5 | 50% | 0.126 s |
| Portable network only | 58.0 | 66.5 | 50% | 0.186 s |

These are simulator-only measurements. The network uses only public fields and produces portable actions, but real DFHack order execution is not implemented. Final seeds were not evaluated or tuned here.
