# Critical decisions

## 2026-12-05 / research/mcts-pure / simulator base a39db15

Problem and observed evidence: The public portable observation omits hidden dwarf need clocks, crop timers, and the simulator RNG. No observation-conditioned belief model is validated. A short 27-day pilot saturated; a paired 84-day scarcity pilot did not.

Options considered: infer hidden state from sparse fields, or use exact internal state strictly inside synthetic search.

Chosen action and why: Use open-loop stochastic UCT on cloned internal simulator states and label every search result `oracle_search`. Reseed each clone independently. Keep the action order at WAIT, BREW(1), BREW(2), MAKE_BARREL(1), MAKE_BARREL(2). Use undiscounted survival-day rewards with no sign inversion and an eight-to-twelve decision search depth.

Scientific trade-off and transferability impact: The search is an upper-bound simulator experiment and cannot run against the read-only real DFHack adapter. Public observations alone form the student network's inputs. The search horizon is bounded and may fail to value later survival.

Changes to code or experiment version: `policy.py`, `cli.py`; demonstration schema `oracle-mcts-demo-v1`.

Tests/results: Four strategy tests passed. Existing simulator suite passed 44 tests. On eight paired validation scenario–seed pairs at 84 days, WAIT mean 38.25, threshold 54.75, oracle UCT 59.875 survival days; UCT used 9,221 search transitions. These results are small and simulator-only.

What remains uncertain or reversible: A richer real-supported action list may help food scarcity, but no shared contract change was justified from these eight pairs. Search teacher targets may be noisy, and the hidden-state advantage is not transferable.
