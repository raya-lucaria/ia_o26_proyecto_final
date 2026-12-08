# Critical decisions

## 2026-12-05 / research/policy-value-net / A head c943523

Problem and observed evidence: A's 288 real simulator demonstrations came from oracle UCT, including 50% capped training episodes. Public observations lack hidden needs and future crop events. A's eight-pair validation mean was 59.875 days versus threshold 54.75.

Options considered: larger sequence model, separate hand-designed features from private state, or a small tabular MLP over public fields.

Chosen action and why: Use an 18-feature public-only encoder with explicit missingness, a two-layer 64-unit CPU MLP, masked policy loss against root visits, and mean-squared error on normalized observed remaining survival. Capped episodes are marked right-censored in source data; their target is survival through the declared horizon, not a fabricated death time. Train on six training seeds and validate on two disjoint training-family seeds; reserve 2000+ for policy evaluation and 3000+ for final comparison.

Scientific trade-off and transferability impact: The network acts without search and sees only portable fields, but real DFHack currently cannot execute BREW or MAKE_BARREL. An oracle teacher's hidden-state edge may be impossible to distill fully.

Changes to code or experiment version: `policy.py`, `cli.py`, pinned `requirements.txt`.

Tests/results: Three student tests and 44 simulator tests passed. Real 60-epoch training ended at validation loss 1.3159 (policy 1.3061; value 0.00987). Frozen network mean survival was 58 days on eight development pairs, with 50% capped. Windows long-path failure in the deep worktree venv was resolved by placing a dedicated venv at a short path under the user profile.

What remains uncertain or reversible: The dataset is small, validation policies may be noisy, and the seven action/feature fields do not describe all inventory accessibility. More training is not justified before the protected C pilot.
