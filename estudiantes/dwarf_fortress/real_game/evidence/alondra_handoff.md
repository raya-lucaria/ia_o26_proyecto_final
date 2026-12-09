# Alondra handoff: MCTS and policy-value

1. **Do not initialize a surrogate from hidden or invented state — CONFIRMED_REAL / SIMULATOR_ONLY.** Real snapshots lack path accessibility, job timing and completed-job history. A model-based search must mark these as beliefs, while oracle MCTS remains simulator-only.
2. **Mask actions from completed workshop capability — CONFIRMED_REAL.** Planned stage-0 workshops cannot support BREW or MAKE_BARREL; action masks must distinguish planned, suspended and completed buildings.
3. **Treat production timing as uncertain — SUPPORTED_BY_SNAPSHOT.** A 600-tick interval left both construction jobs suspended and a tree job pending. Fixed simulator completion timing is not a real-game observation.

PolicyValuePolicy could not run because CPU PyTorch is not installed; the original checkpoint was not changed. Real model-based MCTS was not run because no observation-conditioned surrogate binding exists in this package. The smallest resolving experiment is a completed workshop snapshot followed by one bounded production interval with job start and inventory deltas recorded.
