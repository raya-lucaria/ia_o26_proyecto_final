# Critical decisions

## 2026-12-05 / research/neural-guided-mcts / inherited B head f8706b4

Problem and observed evidence: A oracle UCT and B network-only both beat WAIT on eight development pairs, but online search cannot initialize hidden state from public observations alone. B's frozen checkpoint is public-only and its normalized value represents bounded remaining survival.

Options considered: fabricate a belief state, duplicate a second search implementation, or reuse A's open-loop tree/cloning core and B's model.

Chosen action and why: Reuse A's tree and independent oracle clones with PUCT selection, B's public encoder/model for priors and leaf value, and undiscounted step survival rewards. Convert value from normalized remaining survival to days using the simulator horizon at the leaf. Label all online search `oracle_search_puct`; fallback without a bound simulator is exactly B's network-only decision.

Scientific trade-off and transferability impact: PUCT is a simulator-only oracle benchmark, not an online DFHack policy. The network is public-observation-only, but the read-only adapter cannot execute its non-WAIT actions. Open-loop tree nodes aggregate stochastic states and the network value may be miscalibrated under changed search trajectories.

Changes to code or experiment version: `policy.py`, `cli.py`, `train.py`, PUCT demonstration schema `puct-demo-v1`.

Tests/results: Two C tests and a five-policy smoke passed. On eight development pairs at 24 simulations per decision, PUCT and B network both averaged 58.0 days, A UCT 59.875. PUCT generated 32 actual episodes and 288 root targets in 99.92 seconds. A 40-epoch fine-tune on 213/75 disjoint rows worsened network-only validation mean to 41.625 days; PUCT stayed at 58.0. At 96 matched simulations, PUCT averaged 59.125 days and UCT 59.875, with 35,178 versus 37,211 search transitions. This did not justify replacing B's frozen model.

What remains uncertain or reversible: The eight-pair development comparison is small. The final held-out set is still untouched at this decision. A validated observation-conditioned dynamics sampler would be needed before claiming online transfer.

## 2026-12-05 / research/neural-guided-mcts / final-budget freeze

Problem and observed evidence: Raising both search budgets from 24 to 96 simulations gave PUCT a small 1.125-day mean gain on development validation at roughly five times its measured wall time, while it remained below UCT.

Options considered: more self-training, more exploration tuning, or freeze the existing model and compare all methods on unseen seeds.

Chosen action and why: Freeze B checkpoint SHA-256 `F5869834839FBF32A3794FA4F2D480B77AD61806391DC927848E7A36452C4FD5`, five-action contract and 96 matched simulations for A/C. Run the final 3000–3003 seeds across four scarcity scenarios once. Preserve the negative fine-tuned checkpoint for audit.

Scientific trade-off and transferability impact: More search costs substantial CPU time and does not improve direct game transfer. No held-out result will be used for further tuning.

Changes to code or experiment version: Evaluation configuration only; no simulator changes.

Tests/results: 24- and 96-simulation development pilots above.

What remains uncertain or reversible: Final generalization and confidence intervals await the frozen test run.

## 2026-12-05 / research/neural-guided-mcts / PUCT scale correction

Problem and observed evidence: In the first 3000–3003 held-out run, PUCT matched network-only action outcomes on all 16 pairs. Inspection of the already generated training root counts showed many `[24,0,0,0,0]` distributions. PUCT compared Q values in survival **days** (often tens of days) with an exploration bonus near one, so it failed to revisit untried actions. This was an algorithm defect, not evidence that search added no value.

Options considered: raise the exploration coefficient arbitrarily, normalize Q to the same scale as the network value, or force each legal action to be tried. Chosen action and why: Normalize action Q by remaining horizon days and visit each legal action once before ordinary PUCT selection. Use an exploration coefficient of 1.5 in normalized units. This retains real survival-day reward backup and makes the selection rule dimensionally consistent.

Scientific trade-off and transferability impact: The initial 3000–3003 holdout is now a diagnostic result for the flawed version and is excluded from corrected final model selection and claims. The corrected final uses fresh, previously untouched 3100–3103 seeds, declared before seeing their outcomes. Search remains oracle-only.

Changes to code or experiment version: `policy.py` selection; test for exploration of every legal root action; corrected PUCT demonstration schema `puct-demo-v2` and 1300-series training seeds. Original v1 demonstrations and checkpoint remain external for audit.

Tests/results: Corrected C tests passed. On the same eight **development** pairs at 96 matched simulations, corrected PUCT and UCT both averaged 59.875 days; PUCT used 17,120 searched transitions and 60.47 seconds versus UCT's 37,211 transitions and 76.84 seconds. This is a development finding, not a held-out performance claim.

What remains uncertain or reversible: Improved search efficiency may or may not generalize. A fresh final run is required, and any v2 fine-tune must be selected without looking at its outcome.

## 2026-12-05 / research/neural-guided-mcts / v2 checkpoint selection

Problem and observed evidence: A corrected 32-episode PUCT teacher run produced 278 public-observation records (210 train, 68 validation) and a 40-epoch v2 student. On eight development pairs, PUCT with the v2 student averaged 59.875 survival days, equal to PUCT with B's original model. The v2 variant used 17,249 search transitions and 60.81 seconds versus 17,120 and 60.47 for the base model; both network-only versions averaged 58.0 days.

Options considered: select v2 for its newer targets, train further, or retain B's simpler frozen model.

Chosen action and why: Retain B's original checkpoint for the fresh 3100–3103 final comparison. The v2 model has no measured development survival gain and slightly higher search cost. Keep the v2 checkpoint and data as an auditable negative result.

Scientific trade-off and transferability impact: This avoids selecting a more complex model without evidence. It does not change the oracle-only status of PUCT or real-game read-only limitation.

Changes to code or experiment version: No policy change; final checkpoint selection recorded. V2 checkpoint SHA-256 `8CC6C8E68DC93E4FD3893E0C7F55D0E029F73850FA09B93A55C0967B27D5843A`.

Tests/results: v2 training completed in 1.79 seconds after 227.13 seconds of PUCT data collection; development evaluation completed successfully. The final 3100–3103 seeds remain unseen at this decision.

What remains uncertain or reversible: The eight development pairs are too few to rule out a modest v2 benefit elsewhere; fresh final results must not be used to retune this choice.
