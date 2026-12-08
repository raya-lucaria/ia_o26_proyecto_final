"""Fixed reproducible data splits for heuristic development.

The optimizer imports only DEVELOPMENT_* and VALIDATION_*.  FINAL_TEST_* is
reserved for an explicit, later frozen-policy evaluation.
"""

DEVELOPMENT_SCENARIOS = (
    "scarce_drinks",
    "container_shortage",
    "combined_scarcity",
)
DEVELOPMENT_SEEDS = (1009, 1013, 1019, 1021)

VALIDATION_SCENARIOS = DEVELOPMENT_SCENARIOS
VALIDATION_SEEDS = (2003, 2011, 2017, 2027)

FINAL_TEST_SCENARIOS = DEVELOPMENT_SCENARIOS
FINAL_TEST_SEEDS = (3001, 3011, 3019, 3023)
