# Lud follow-up after the frozen final evaluation

The corrected 3100–3103 evaluation is complete: 80/80 verified episodes. See [FINAL_3100_REPORT.md](FINAL_3100_REPORT.md) for the results and verification command. There is no remaining evaluation workload to transfer to Lud.

No further neural training experiment is justified now. At the matched search budget, PUCT used fewer transitions and less time than UCT, but survival tied on 15 of 16 matched pairs. Network only was close to both oracle search policies and modestly above threshold, with high uncertainty. The scarce-food scenario defeated every strategy because the fixed five-action vocabulary cannot directly gather food or expand farms. The simulator is uncalibrated against real Dwarf Fortress outcomes, and UCT/PUCT use hidden simulator state.

The next research objective is to validate simulator-to-game transfer and the action interface, including a real-supported response to food scarcity. Define and review that protocol before allocating Lud compute. Do not train or tune on the held-out 3100–3103 seeds. The B and v2 checkpoints and raw experiment artifacts remain outside Git.
