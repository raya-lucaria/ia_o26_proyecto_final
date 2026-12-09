# AGENTS.md — Pure MCTS researcher (branch research/mcts-pure)

Read parent `../../AGENTS.md`, `../README.md`, `../../simulator/POLICY_CONTRACT.md`, `../../simulator/EXPERIMENT_PROTOCOL.md`, then `TASK.md`. The simulator and calibration are shared infrastructure, **not yours to rewrite**.

## Responsibility
Build a tested, bounded, single-agent **pure MCTS/UCT** research policy. Own implementation, troubleshooting and regression tests. No neural-network policy priors or learned value model in this experiment. Deliver a simple reproducible API, demonstration dataset schema for the next experiment, and compare to shared portable wait/threshold baselines.

## Scientific integrity
- Plan with the same public observations/actions available to the portable contract; supported actions are WAIT, BREW and MAKE_BARREL.
- Simulator internals (including RNG, hidden needs, crop timers, future events) may be used only inside explicitly labeled **oracle simulation rollouts**, never as input features or public-policy knowledge.
- A true portable planner requires an explicit belief/state reconstruction model from observable fields; if it cannot be made credible, report this and keep the MCTS result labeled oracle-only.
- The environment is stochastic. Vary independent rollout seeds; do not count one privileged deterministic future as a valid stochastic estimate.
- Back up single-agent survival returns with **no two-player sign change**. Check survival reward, terminal state, horizon and rejected-action handling.
- Keep the action list small and stable and maintain a documented action-to-index mapping shared with the policy-value student.

## Engineering
- Make changes primarily inside `strategies/mcts/`. Do not change core `dwarf_sim` behavior, existing score, policy contract, scenario configurations or real DFHack code to improve a result.
- Run small unit tests and smoke benchmarks before proposing a long run. Keep logs/checkpoints outside Git. Write concise CLI usage and results to README.
- Use bounded search: configurable simulations per decision, depth/rollout days, per-episode and wall-time limits, memory cap and independent search RNG. Prefer lightweight state forks (no copying historical logs).
- Expose `reset(observation, config)`, `act(observation)`, optional `observe_transition(...)`. Guarantee an unchanged, frozen policy can run via the common evaluator.
- Don't launch overnight experiments unless the operator asks; prepare tested commands with limits, periodic saved artifacts and Ctrl-C behavior.
- Debug locally, rerun failing tests; ask the team only for research decisions or genuinely unavailable permissions.

Final report: files, executed tests, representative baselines, measured search cost, oracle-vs-portable status, and dataset artifact location/provenance.
