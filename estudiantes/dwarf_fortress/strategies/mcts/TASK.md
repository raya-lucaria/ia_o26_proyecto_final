# Task — Experiment A: Pure Monte Carlo Tree Search

## Goal
Implement **pure single-agent stochastic MCTS (UCT, no network)** for the Dwarf Survival Simulator. Deliver a working policy, an optional MCTS demonstration generator for experiment B, a bounded local execution CLI and unit/benchmark evidence.

## Inspect first
Read `../README.md`, `../../simulator/POLICY_CONTRACT.md`, `../../simulator/dwarf_sim/{engine,portable,policies,runner,config}.py`, and existing tests. Start with the existing portable simulator wrapper; do not accidentally rely on full privileged observations. The portable real DFHack backend is read-only and cannot currently execute decisions.

## Research design
- Action vocabulary v1, stable order: `WAIT`, `BREW(1)`, `BREW(2)`, `MAKE_BARREL(1)`, `MAKE_BARREL(2)`. Validate supported actions; never pretend infeasible actions succeed.
- One-agent search: UCT expansion/selection, simulation, terminal handling and survival-return backup. No alternating-player negation. Make tree budget and rollout policy configurable.
- Stochastic outcomes: sample multiple independent rollouts. Document which hidden variables are simulated. Provide **two distinct reporting labels** where necessary:
  1. `oracle_mcts`: may clone actual simulator state inside a search; upper bound, NOT real-game transferable.
  2. `portable_mcts`: may only initialize its search from a public-observation-conditioned approximate state/belief sampler, if such a sampler is implemented and tested.
  If a portable state sampler cannot be justified from the existing public data, do not fabricate fidelity: implement and label the oracle baseline, and clearly mark direct real-game transfer unsupported.
- Do not alter simulator rewards or generate future events for the agent; expose only `act(public_observation)` as policy input. Enforce snapshot copies don't mutate the real trajectory.
- Use a compact decision set and record mean visits/action, measured search transitions, peak memory, runtime, discounted/undiscounted reward convention and survival horizon.

## Demonstrations for experiment B
Define a stable versioned JSONL schema with: public observation (only), normalized policy target from *root visit counts* in the shared action order, actual remaining-survival value target from the completed training episode (normalized by remaining horizon), scenario, seed, decision day, action mask, teacher type, search budget, and simulator base commit. No hidden simulator state, saved RNG state, or target-future features in network inputs. Dataset location is ignored `results/`; small explicitly synthetic test fixture may be versioned.

## Local workflow / acceptance criteria
1. Implement `strategies.mcts.policy:PureMCTSPolicy`, package imports or a documented tested equivalent, a minimal CLI for pilot/demo generation and reproducible checkpoints/restarts for long demonstration generation.
2. Unit tests: action mapping, UCT selection/backup, terminal first-death, year rollover, deterministic repeat with identical seed/actions, varied rollout randomness, and proof that search does not change the real environment.
3. Run smoke on a fixed easy scenario and an intermediate scarcity scenario; compare with WAIT and the portable threshold baseline under the same supported actions, scenario seeds and horizon.
4. Validate saved dataset against a schema; show that each target distribution sums to 1 and value targets have stated units.
5. Implement bounded run flags (e.g. max search simulations per decision, max episodes, max wall seconds, memory/log limits, checkpoint/resume) and report **actually measured** CPU run speed.
6. If all allowed policies saturate the horizon or all die trivially because no essential food-producing action exists, report the action-space bottleneck and ask for an approved common-contract change; **do not burn an overnight run**.
7. Preserve all existing tests. No real Dwarf Fortress mutation.

## Non-goals
No policy-value network, PUCT, deep RL, changing engine mechanics, arbitrary Lua execution, or pretending sim-only results are game validation. Do not commit large datasets or model files.
