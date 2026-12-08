# Frozen 3100 final evaluation (2026-12-05)

## Result and provenance

The corrected final comparison is **complete and verified**: 80/80 unique episodes, 0 missing, 0 invalid, 16 matched scenario/seed blocks, five policies per block. The four scenarios were `scarce_food`, `scarce_drinks`, `container_shortage`, and `combined_scarcity`; seeds were 3100–3103. Each episode had an 84-day horizon and seven-day decisions. UCT and PUCT each used 96 simulations per decision and depth 12. Both used oracle full-state simulator cloning; their outcomes are research upper bounds, not portable game policies. WAIT, threshold, and the network-only policy made decisions from the portable observation interface. No actual Dwarf Fortress survival was measured.

The selected checkpoint was the original B `policy_value/model.pt`, SHA-256 `f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5`, matching recorded provenance and the manifest. The v2 fine-tuned model was not substituted. The old 3000-series diagnostic run was excluded. The five previously damaged 3100 files remain archived with `.corrupt-after-restart` suffixes. Raw files and checkpoints remain outside Git.

The [strict verifier](VERIFY_FINAL_3100.py) checked all expected keys and filenames, JSON parsing, episode identities and metric bounds, no duplicates, the completed manifest and summary, action order, checkpoint hash, seed range, horizon, search budgets, and depth. It returned `validated_episodes: 80`, `missing: []`. An initial resume-only check had left the manifest's operational `max_episodes` field at 3; after the full run, its original form was archived as `.pre-cap-reconcile` and `.pre-reconcile-atomic`, and the manifest was reconciled to the completed 80-episode run. Its original limits remain in `initial_limits`. No scientific setting or episode was altered.

## Overall survival

Sample standard deviations use 16 episodes. Horizon outcomes are right censored at 84 days, so the means describe **observed survival within this horizon**, not eventual lifespan.

| Policy | Mean days | Median | SD | Min–max | Reached day 84 |
|---|---:|---:|---:|---:|---:|
| WAIT | 35.63 | 28.5 | 20.99 | 15–71 | 0/16 |
| Portable threshold | 55.69 | 64 | 29.68 | 22–84 | 8/16 |
| Network only | 59.13 | 64 | 26.14 | 27–84 | 8/16 |
| Oracle UCT | 60.25 | 64.5 | 25.03 | 29–84 | 8/16 |
| Oracle PUCT | **61.56** | **75** | 24.73 | 29–84 | 8/16 |

PUCT has the highest **observed** mean, 1.31 days above UCT. On the 16 matched pairs, PUCT and UCT tied 15 times; PUCT gained 21 days once in `combined_scarcity`. There is no convincing evidence of a general survival advantage. Network only averaged 3.44 days above threshold, with five wins, ten ties, and one loss; this is suggestive but too small and uneven to establish reliable improvement. The 84-day cap masks differences in eight scenario/seed blocks where the active policies all survived to horizon.

## Scenario means (days)

Each cell averages four seeds. All threshold, network, UCT, and PUCT episodes in `scarce_drinks` and `container_shortage` reached day 84; none reached it in `scarce_food` or `combined_scarcity`.

| Scenario | WAIT | Threshold | Network | UCT | PUCT |
|---|---:|---:|---:|---:|---:|
| Scarce food | 29.75 | 26.75 | 29.75 | 29.75 | 29.75 |
| Scarce drinks | 16.50 | 84.00 | 84.00 | 84.00 | 84.00 |
| Container shortage | 69.75 | 84.00 | 84.00 | 84.00 | 84.00 |
| Combined scarcity | 26.50 | 28.00 | 38.75 | 43.25 | 48.50 |

The action vocabulary has only WAIT, BREW(1/2), and MAKE_BARREL(1/2). It cannot directly gather food or expand farming. Accordingly, all policies collapsed near day 30 in `scarce_food`; search provided no advantage there. `Combined_scarcity` shows the only substantial separation, but four seeds are insufficient to generalize it.

## Paired survival differences

Differences are first policy minus second, in days, over the same 16 scenario/seed blocks. The win/tie/loss columns count positive, zero, and negative paired differences.

| Comparison | Mean difference | Median | SD | Range | Win/tie/loss |
|---|---:|---:|---:|---:|---:|
| PUCT − UCT | +1.31 | 0 | 5.25 | 0 to +21 | 1/15/0 |
| PUCT − network | +2.44 | 0 | 9.75 | 0 to +39 | 1/15/0 |
| Network − threshold | +3.44 | 0 | 9.60 | −17 to +21 | 5/10/1 |
| UCT − threshold | +4.56 | 0 | 7.96 | 0 to +21 | 6/10/0 |
| PUCT − threshold | +5.88 | 0 | 9.00 | 0 to +22 | 6/10/0 |
| Network − WAIT | +23.50 | 15 | 27.09 | 0 to +69 | 11/5/0 |

## Shortages, invalid actions, and cost

Food and hydration entries are mean unmet dwarf-days per episode. Timing is the sum of episode wall/CPU seconds, not the total controller runtime. All 80 episodes had zero rejected actions.

| Policy | Food unmet | Hydration unmet | Invalid actions | Search transitions | Wall s | CPU s |
|---|---:|---:|---:|---:|---:|---:|
| WAIT | 27.56 | 21.63 | 0 | 0 | 0.17 | 0.17 |
| Threshold | 41.13 | 0 | 0 | 0 | 0.22 | 0.23 |
| Network | 41.31 | 2.38 | 0 | 0 | 0.32 | 0.33 |
| UCT | 49.19 | 0 | 0 | 74,545 | 152.63 | 144.66 |
| PUCT | 50.31 | 1.00 | 0 | 35,891 | 110.35 | 106.55 |

At equal simulations per decision, PUCT used **51.9% fewer search transitions** and **27.7% less episode wall time** than UCT, while observed survival was effectively tied on 15/16 pairs. These totals reflect different episode lengths as well as per-decision search behavior; they should not be interpreted as an isolated algorithmic speedup. The network's 0.32-second total reflects simulator episode timing and is not a real-game inference benchmark. The higher food-unmet counts for longer-lived policies reflect more dwarf-days exposed to shortage and are not a standalone welfare ranking.

## Interpretation and next research step

PUCT is the highest mean-survival strategy under this frozen simulator evaluation, but the evidence does **not** establish a survival winner over UCT or network only. Its main supported advantage is lower measured search cost at the matched 96-simulation budget. Network only is the strongest portable-observation candidate by observed mean, but its gain over the simple threshold policy is uncertain. More B/C fine-tuning is not justified by these final data, and the held-out seeds must not be used for training or tuning.

The next valuable work is outside this benchmark: add a real-supported way to address food scarcity, then calibrate simulator predictions and validate the action adapter on a disposable game save. The simulator-to-real-game transfer gap is more consequential than another neural training cycle at present. A new Lud training experiment is **not recommended**. Four seeds per scenario, strong horizon censoring, stochastic simulator dynamics, and uncalibrated mechanics limit every ranking above.

## Reproduction and resume

From this worktree root, with the original external artifacts and installed project virtual environment:

```powershell
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$artifacts = (Resolve-Path '..\..\dwarf_research_artifacts').Path
powershell.exe -NoProfile -ExecutionPolicy Bypass -File estudiantes/dwarf_fortress/strategies/RUN_RECOVERY.ps1 -Stage final -MaxWallSeconds 300 -MaxMemoryMB 1024 -SearchSims 96 -FinalSeedStart 3100 -FinalSeeds 4
& "$env:USERPROFILE\az_venvs\neural_mcts\Scripts\python.exe" estudiantes/dwarf_fortress/strategies/VERIFY_FINAL_3100.py --artifacts $artifacts
```

The launcher resumes completed episodes. A 120-second bounded session and a 300-second bounded session completed the missing 77 with one local worker; peak recorded worker RSS was 181,821,440 bytes. Simulator 44/44 and strategy 9/9 regression tests had passed before launch. The two checkpoints and demonstration artifacts also passed the recovery audit.
