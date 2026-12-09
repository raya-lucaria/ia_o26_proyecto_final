# Experiment A: bounded local result

Run on Windows 11, Python 3.13, CPU, 7.46 GB physical RAM. Simulator mechanics were unchanged. The oracle search uses only the five portable actions. `act` receives the public observation, while the search is explicitly bound to a private simulator clone; it is not deployable in real DFHack.

Commands from this worktree root (`$artifacts` is a sibling directory outside Git):

```powershell
$artifacts = Join-Path (Split-Path (git rev-parse --show-toplevel).Trim() -Parent) 'dwarf_research_artifacts'
py -3.13 estudiantes/dwarf_fortress/strategies/mcts/cli.py train --artifacts $artifacts --max-episodes 32 --max-wall-seconds 180 --max-search-sims 24 --depth 12 --years 0.25
py -3.13 estudiantes/dwarf_fortress/strategies/mcts/cli.py evaluate --artifacts $artifacts --max-episodes 24 --max-wall-seconds 180 --max-search-sims 24 --depth 12 --years 0.25
```

Training generated 32 completed episodes, 288 public-observation decisions, and 37,958 search transitions in 103.25 seconds. Episode JSON and versioned JSONL demonstrations are checkpointed atomically under `demonstrations/`; rerun with `--resume` after interruption. Dataset contains eight training seeds crossed with four scarcity scenarios. The root visit targets sum to one; values are actual remaining survival divided by remaining declared horizon, with `right_censored` for capped episodes. On the independent validation pilot (two seeds crossed with four scarcity scenarios, 84-day horizon):

| Policy | Mean days | Median days | Capped | Food unmet | Hydration unmet | Invalid | Search transitions | Wall seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| WAIT | 38.25 | 28 | 0% | 37 | 16.5 | 0 | 0 | 0.12 |
| Portable threshold | 54.75 | 56.5 | 50% | 38.875 | 0 | 0 | 0 | 0.21 |
| Oracle UCT | 59.875 | 66.5 | 50% | 52.625 | 4 | 0 | 9,221 | 25.13 |

The current search may exploit hidden simulator state, and the action vocabulary cannot directly gather food or expand farms. These are simulator-only observations, not live game evidence. Final seeds 3000–3099 remain untouched at this stage.
