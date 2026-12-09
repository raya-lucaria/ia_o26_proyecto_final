# Task — Experiment C: Neural-guided MCTS (PUCT / AlphaZero-style)

## Goal
Combine experiment A's pure tree search with experiment B's policy–value network, then optionally iterate: generate improvement targets with neural-guided search, train the same network on those targets, and compare three frozen policies on identical simulator scenarios.

## Dependencies and reuse
The branch starts at the common `research/alphazero-foundation`. The final implementation **depends on reviewed code** from branches `research/mcts-pure` and `research/policy-value-net`. Do not silently assume those branches are merged here. Coordinate narrow merges/cherry-picks or wait for shared research foundation integration before final end-to-end tests. Don't write duplicate independent copies of MCTS and the network merely to avoid handling a dependency. For early tests, stubs/deterministic tiny test network are acceptable if labeled tests.

## Algorithm
- Use **PUCT** selection with prior from policy head, visit count exploration and running action-value estimate. Implement careful support masking and stable action mapping.
- Leaf evaluation uses normalized network value for remaining survival, transformed to the same units as intermediate survival-days reward. The backup sums real simulated step rewards plus expected future survival, no two-player sign changes.
- Run simulated trajectories for tree search under bounded depth and independent stochastic search seeds. Oracle cloning of hidden real simulator state must be labeled upper-bound and not treated as a game-deployable online planner.
- For portable search, use a documented observation-conditioned approximate state sampler/generative model; if fidelity cannot be supported, deploy the trained policy net **without search** in real DF and report the limitation. MuZero or learned dynamics is a possible future research experiment, not a required dependency here.
- Optional iterative improvement: record root visit distributions for visited public observations, collect actual survival returns, update policy/value with replay buffer, run frozen validation, and keep best checkpoint. Use held-out scenario-seed runs to prevent overfitting.
- Sampled chance events need independent, reproducible seeds; identical true simulator hidden futures must not be injected into policy inputs.

## Required ablations
1. Pure UCT MCTS (A) vs direct policy/value network (B) vs neural-guided PUCT MCTS (C).
2. Compare at **matched search simulations/decision** for A and C and report wall/CPU cost; also report network-only inference latency.
3. Same public fields/actions, scenarios, horizon and held-out seeds for A/B/C. Include WAIT and portable threshold as reference baselines.
4. No-death horizon outcomes are censored; report fraction surviving to horizon, shortages, actions rejected, mean/median survival and variation.
5. Clearly report oracle-search outcomes separately from transferable direct-network results.

## Local training and tests
- Expose a `NeuralGuidedMCTSPolicy` implementing the shared portable policy protocol, with a testable CLI for short pilot, bounded training/evaluation and optional overnight run.
- Require `max_wall_seconds`, `max_episodes`, `max_search_sims`, capped replay, checkpoint intervals, atomic writes, resume and Ctrl-C-safe stop. Avoid unbounded process pools or saving every tree node.
- Tests: PUCT selection, expansion priors/mask, value sign and units, terminal backup, paired seed reproducibility, full-state oracle flag, network-only fallback, controlled tiny self-improvement, checkpoint restore, and comparisons on a fixed small scenario.
- Print exact tested commands for CPU Windows 11 execution, mark dependencies and what was not run. Never mutate real Dwarf Fortress.

## Non-goals
Literal adversarial AlphaZero, immediate real-game deployment, retraining the environment model, adding unrelated resource actions, or rewriting game mechanics to make a strategy score better.
