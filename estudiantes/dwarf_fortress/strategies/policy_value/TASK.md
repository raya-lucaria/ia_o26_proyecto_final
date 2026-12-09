# Task — Experiment B: Policy–value network distilled from search

## Goal
Implement a CPU-friendly policy–value network trained on experiment A's MCTS demonstration JSONL records. Train once on offline demonstrations; evaluate the **network alone** as a normal portable policy (no MCTS at action time).

## Dependencies
The `research/mcts-pure` branch defines the authoritative demonstration schema and action order. This branch currently starts from a common foundation, not from the finished MCTS implementation. Inspect that sibling strategy's reviewed schema when available; don't invent a different incompatible dataset format. If real demonstrations are unavailable, create only a small **synthetic test fixture** for coding tests, report genuine training as blocked, and leave the training CLI ready.

## Model and data
- Input: deterministic feature encoder from the versioned `PortableSimulator` public observation, using normalized finite numeric values and explicit missingness/action-support masks. Reject unknown schema revisions. Save feature order and training normalization with checkpoint.
- Action logits for ordered WAIT, BREW(1), BREW(2), MAKE_BARREL(1), MAKE_BARREL(2), with unsupported actions masked before selection and policy loss computed only over valid action targets.
- Scalar value head predicts normalized expected survival days remaining until first original death or capped horizon. Use an explicit target formula, loss weights and proper handling of right-censored horizon survivors.
- Start with a small two-layer MLP (for example 64–128 hidden units, adjustable); CPU is required, GPU optional. No large CNN/transformer justified by this tabular state.
- Use MCTS root visit-probabilities as policy targets and completed simulator-episode outcomes as value targets. Validate no test-leakage, no hidden state as features, finite targets and correct target horizon relative to each decision day.

## Deliverables
1. `strategies.policy_value.policy:PolicyValuePolicy` or tested documented equivalent implementing `reset/act/observe_transition` using **only** the trained network on public observations.
2. Offline training CLI that reads the dataset in A's schema, enforces scenario/seed split and provenance, writes loss curves and periodic **atomic** checkpoints to ignored `results/`.
3. Separate evaluation CLI over fixed held-out seed/scenario sets that doesn't update the model; comparable baselines WAIT and portable threshold; saved report includes capping/survival rates and CPU cost.
4. Resume-from-checkpoint, max wall seconds, max epochs/steps, early-stopping/validation patience, bounded memory and robust Ctrl-C shutdown.
5. Tests: encoder missing fields, stable action order, mask, finite forward/loss/backprop on CPU, save/load identical predictions, toy overfit, disjoint splits and policy execution through portable `step`.
6. Smoke train on synthetic fixture (marked test-only); train on real MCTS demonstrations ONLY after artifacts are available and validated.
7. Do not modify shared simulator mechanics, portable schema, death scoring or real-game adapter; do not commit large checkpoints/replay datasets.

## Caution
An oracle teacher with privileged internal search may be useful for distillation, but is not by itself a transferable search agent. Label teacher provenance and show that the student's features and evaluation are portable.
