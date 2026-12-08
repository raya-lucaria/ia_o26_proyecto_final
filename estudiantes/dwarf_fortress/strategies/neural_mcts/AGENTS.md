# AGENTS.md — Neural-guided MCTS (branch research/neural-guided-mcts)

Read `../../AGENTS.md`, `../README.md`, `../../simulator/POLICY_CONTRACT.md`, `../../simulator/EXPERIMENT_PROTOCOL.md` and `TASK.md`.

## Responsibility
Implement **PUCT / AlphaZero-style single-agent tree search** using the experiment B policy/value network and the experiment A search core. Compare search with the same network without search and with pure MCTS under matched resources. Train via repeated search-improvement on **simulator episodes**, not chess-style two-player self-play.

## Scientific safeguards
- Use the exact public observation encoding and same discrete action ordering in A and B. No hidden state, RNG, future crop timers or privileged features in the policy network. Label oracle rollouts separately.
- The target is survival time of original dwarves. Backup the accumulated reward + (possibly discounted) value from each path, **without alternating-player sign flips**.
- Stochastic transitions require explicit sampled outcomes; preserve distinct search RNG streams and don't always reuse the true episode future.
- Distinguish (i) network-only deployment, (ii) portable model-based search with observation-conditioned belief state if valid, (iii) oracle full-state search for upper-bound research only.
- Use PUCT priors, legal-action mask, root visit targets, leaf value bootstrap, terminal/capped-horizon treatment and consistent value normalization. Compare fairly with policy-value and pure MCTS.
- Never present simulator survival as actual Dwarf Fortress results. Existing real DFHack backend is read-only.

## Scope and operations
- Work primarily under `strategies/neural_mcts/`; reuse reviewed implementations from A and B through their stable public Python interfaces, not copy/pasted search engines. Do not change shared simulator dynamics or evaluation datasets.
- If A/B code or trained weights aren't yet available, implement bounded scaffolding/tests with test doubles; document missing dependency, do not fabricate successful full-network training.
- Use CPU by default; constrain memory and rollouts. Make runs resumable, checkpointed, time/episode/search capped and quiet by default. No overnight starts without user action.
- Debug, test and verify locally. Separate the phase that learns a checkpoint from frozen evaluation of that checkpoint.

Final report: provenance of upstream MCTS and NN artifacts, tests actually run, training budget, exact comparator budgets, CPU/memory, seed-scoped survival metrics, genuine blockers.
