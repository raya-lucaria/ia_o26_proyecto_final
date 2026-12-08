# AGENTS.md — Policy/value student (branch research/policy-value-net)

Read `../../AGENTS.md`, `../README.md`, `../../simulator/POLICY_CONTRACT.md`, `../../simulator/EXPERIMENT_PROTOCOL.md` and `TASK.md`.

## Responsibility
Build a small **policy–value neural network**, training/validation pipeline and **network-only deployment policy** that reads only portable observations. Train primarily from documented pure-MCTS demonstration trajectories, never from hidden simulator internals.

## Research invariants
- Same action order and quantity semantics as experiment A: WAIT, BREW(1/2), MAKE_BARREL(1/2). No new actions, rewards or unseen observation fields.
- Encode only public observations. Treat unknown/null and supported-action flags explicitly, with feature-missing indicators and action masking. No future information, environment RNG, internal crop timers or privileged simulator features.
- Policy target = MCTS root visit distribution; value target = observed normalized remaining survival of original dwarves from that decision point. Do not treat clipped/surviving episodes as observed death times.
- Keep train/validation/test seeds disjoint. Record whether demonstrations came from `oracle_mcts` or `portable_mcts`. Do not present the former as proof of deployable search.
- Evaluate both prediction quality AND actual survival of the frozen network acting without search. Compare with portable threshold and WAIT under identical action contracts.

## Engineering
- Modify primarily `strategies/policy_value/`. Load demonstration dataset artifacts through a documented path, never assume files exist or copy huge assets into Git.
- Prefer a small CPU-friendly PyTorch MLP, if PyTorch can be installed in a dedicated virtual environment; pin packages and document alternatives or blocker. Do not require GPU, 16 GB RAM or cloud compute.
- Own implementation, bug fixes, tests, model checkpoints, dataset/version verification and interruption-safe training. Use bounded replay, mini-batches, regular checkpoint saves, progress logs and resume.
- Do not start unattended long training without the operator's instruction. First confirm learning on a tiny fixture and one realistic small dataset. Don't train forever if data labels are degenerate.
- Keep real game untouched. Final policy must be loadable in a clean Python process with a documented CLI and no MCTS dependency for inference.

Final report: tested commands, sample/dataset provenance, losses, held-out survival, wall/CPU/RAM usage, checkpoint ID and limitations.
