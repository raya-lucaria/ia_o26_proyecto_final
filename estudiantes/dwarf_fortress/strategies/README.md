# AlphaZero-style survival experiments — shared foundation

**Purpose:** compare (A) pure single-agent stochastic MCTS, (B) a policy–value network distilled from MCTS demonstrations and deployed without search, and (C) neural-guided MCTS (PUCT plus policy–value learning).

## Version boundary
All three strategy branches are created from `research/alphazero-foundation`. This base imports the existing portable observation/action layer from the team's `feat/portable-policy-contract`, while keeping the cleaned course submission layout. These experiments are **not** part of the main branch until code is reviewed and integrated.

Policy input: `dwarf_sim.portable.PortableSimulator` public JSON observations only, not the full `SurvivalSimulator.observe()` or hidden model internals. Policy interface: `reset(observation, config)`, `act(observation)`, optional `observe_transition(...)`. Allowed actions initially: `WAIT`, `BREW`, `MAKE_BARREL` (start with quantities 1 or 2). The read-only real-game adapter currently does **not** execute actions, reset the game or advance time. Report no live-game performance until a separate real adapter is verified.

## Evaluation
Primary objective: original-dwarf survival days until first death, capped at the agreed horizon. Do not change the game simulator, mortality rules, reward, evaluation scenarios, or actions for a research result. Report median and mean survival across paired scenario–seed episodes plus capped fraction, shortages, invalid actions, number of sim transitions, CPU/wall time and memory use.

Training: randomized initial states on multiple scarcity scenarios, distinct PRNG seeds.
Development validation: repeatable, separate scenario–seed pairs.
Final holdout: reserved for frozen models; do not train on or tune against these results.

The convenient embark and some scarcity scenarios saturate the horizon. Do not use saturated scenarios alone to select models. Small action vocabulary might prove insufficient for sustainable food/hydration control. **Do a controlled feasibility pilot; if policies cannot influence the outcome meaningfully, stop and report the missing real-supported action instead of blindly launching lengthy training.**

## Search and stochasticity
The simulator is stochastic and partially observable from the portable public schema. The full simulator state and RNG state may be used inside **synthetic simulator rollouts only**. Never feed those variables to a policy, neural-network feature vector or real-game deployment. Treat direct search initialized from the true hidden simulator state as an explicitly labeled **oracle upper bound**, not a portable agent. For a transferable search agent, implement an approximate state/uncertainty sampler conditioned on public observations, with independent random streams for search rollouts, or clearly state that this remains unsupported.

Use cumulative survival rewards, not alternating-player value sign flips. Check action mask, root search visit counts, terminal value, step discount conventions and reset seeds. For the policy–value network, the policy target is an MCTS visit-count distribution and the value target is normalized future survival from that decision point. Only train on actual simulator trajectories with provenance, not invented game observations.

## Resource and safety limits
- Default to CPU and small networks first. Real training is allowed locally on operator request; no running Dwarf Fortress or changing game saves as part of these tasks.
- Before any long run: smoke tests and a small end-to-end experiment must pass.
- Require caps: `max_wall_seconds` and/or `max_episodes`, `max_simulations_per_decision`, bounded replay buffer, periodic atomic checkpoints, resume from checkpoint, progress report, interrupt handling and failure log.
- Keep metrics concise and stream to disk. Large replay datasets, checkpoints, plots and `results/` stay Git-ignored.
- No unbounded multiprocessing or expensive copies retaining prior event logs. Do not claim GPU availability.
- Pin any ML dependencies (CPU-compatible torch if used) in strategy-specific requirements; core simulator stays stdlib-only.
- Save manifest: base Git SHA, strategy branch and commit, public feature schema, action vocabulary, scenario, seeds, limits, machine, software versions and checkpoint ID.

## Cooperation and integration
Each strategy lives in its dedicated branch and a dedicated subdirectory under `estudiantes/dwarf_fortress/strategies/`. Strategy 2 consumes versioned MCTS demonstration files; strategy 3 consumes the reviewed MCTS search module and policy–value checkpoint through documented interfaces. No cross-branch imports until the dependency is deliberately merged or cherry-picked into the working branch. Do not duplicate whole simulator directories. Create PRs in the **team fork**, not the professor's upstream repo.

Test procedure for all branches from `estudiantes/dwarf_fortress/simulator`:
```powershell
py -3.13 -m unittest discover -s tests -v
```
Do not claim the portable API is live-game writable. Confirm DFHack write/step/reset support separately using an authorized disposable fortress.

See each strategy's `AGENTS.md` and `TASK.md` for algorithm-specific acceptance criteria.
