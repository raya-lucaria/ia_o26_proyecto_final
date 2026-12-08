# Recovery status — 2026-12-05

## Final completion update — 2026-12-05

The corrected frozen 3100–3103 evaluation has since completed and passed strict verification: 80/80 unique episodes, 0 missing or invalid. Two bounded single-worker sessions resumed the three preserved episodes and completed the remaining 77. The selected B checkpoint hash remained unchanged. PUCT had the highest observed mean (61.56 days), UCT 60.25, network 59.13, threshold 55.69, WAIT 35.63. PUCT and UCT tied on 15/16 paired blocks; no survival winner is established. See [FINAL_3100_REPORT.md](FINAL_3100_REPORT.md). The earlier forensic status below is retained as the interruption record.

## Last verified milestone

All three strategy implementations were committed and pushed before interruption. A produced 32 UCT training episodes (288 rows); B completed 60 epochs; C produced 32 corrected v2 PUCT episodes (278 rows) and completed a 40-epoch fine-tune. The original B checkpoint was selected on development results for the frozen final comparison. The corrected 3100–3103 comparison was interrupted during seed 3100; it is **not complete**.

## Usable artifacts

The external sibling `dwarf_research_artifacts` directory contains 32 valid A JSONL demonstration files and 32 valid C v2 JSONL files. Both PyTorch checkpoints loaded successfully. `policy_value/model.pt`: SHA-256 `f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5`, epoch 59. `neural_mcts/improved_v2.pt`: `8cc6c8e68dc93e4fd3893e0c7f55d0e029f73850fa09b93a55c0967b27d5843a`, epoch 39. Three 3100 episode files remain valid: scarce-food WAIT, threshold, and network. Five NUL-filled 3100 files were renamed with `.corrupt-after-restart`; their bytes were preserved. No other 3100–3103 results were verified.

The legacy `evaluate_final_manifest.json` refers to **3000–3003**, a diagnostic run of the flawed PUCT version. It must not be used as a 3100 completion record. The interrupted controller says the new final job was `running`; its log has no completed summary. Resume must use `--seed-start 3100` and the corrected code, which writes a separate `evaluate_final_3100_manifest.json`.

## Strategies and Git

| Strategy | Branch before recovery | State |
|---|---|
| A, pure UCT | `research/mcts-pure` at `d151b7a` | Implemented, unit tested, 32 episodes, development evaluated; oracle search only. PR [#8](https://github.com/ariadnaquijano/ia_o26_proyecto_final/pull/8) open against foundation. |
| B, policy–value | `research/policy-value-net` at `2a4ffd5` | Implemented, unit tested, trained on A, development evaluated; public observation only. PR [#9](https://github.com/ariadnaquijano/ia_o26_proyecto_final/pull/9) open against A. |
| C, PUCT | `research/neural-guided-mcts` at `c8b8e70` | Implemented, unit tested, v2 generated/trained, development evaluated; oracle search only. PR [#10](https://github.com/ariadnaquijano/ia_o26_proyecto_final/pull/10) open against B. |

The three original worktrees and branches were present. The coordinating foundation worktree contained preexisting untracked `dwarf_survival_sim_v0_2/` and `strategies/AGENTS.md`, which were left untouched. No PR was merged.

Recovery fixes were pushed to A `c604e49`, B `04d207f`, and C `0e5597e` (before this status note). PRs #8, #9 and #10 remain separate, open, unmerged, and stacked on foundation, A and B respectively. The original three worktrees were fast-forwarded to their pushed heads. The coordinating worktree holds the local `research/recovery-hardening` handoff branch.

## Remaining work and interruption evidence

The missing experiment is the corrected frozen 3100–3103 comparison (77 of 80 policy episodes still missing after preservation of three valid results). Extended training is optional; the v2 checkpoint did not improve development survival. Current tests: A 4/4, B 3/3, C 2/2, simulator 44/44. One-episode A generation and exact resume, a two-epoch B training smoke and exact resume, a one-epoch C fine-tune smoke, a five-policy C search smoke and exact resume, and a PowerShell launcher dry run passed. No long training was launched during recovery.

At inspection there was no Python training process. Physical RAM was 7.46 GB, available RAM about 2.09 GB, CPU sample 14.4%, and C: free disk about 94.1 GB. Windows System events 41 and 6008 record unexpected shutdowns at approximately 02:37, 07:19, 07:45 and 13:21 local time. These establish abrupt restart, not root cause. Five NUL-filled JSON files show interrupted artifact writes. Thermal, RAM pressure, OneDrive interaction, storage, and power remain hypotheses without direct evidence. Keep expensive work off this laptop until stability is understood.
