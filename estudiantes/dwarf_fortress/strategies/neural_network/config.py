"""Fixed experiment configuration; final-test seeds are intentionally absent."""

ACTION_NAMES = (
    "WAIT",
    "BREW_1",
    "BREW_2",
    "MAKE_BARREL_1",
    "MAKE_BARREL_2",
)

ACTION_PAYLOADS = (
    {"type": "WAIT"},
    {"type": "BREW", "quantity": 1},
    {"type": "BREW", "quantity": 2},
    {"type": "MAKE_BARREL", "quantity": 1},
    {"type": "MAKE_BARREL", "quantity": 2},
)

SCENARIOS = (
    "scarce_drinks",
    "container_shortage",
    "combined_scarcity",
)

DEVELOPMENT_SEEDS = (1009, 1013, 1019, 1021)
INTERNAL_VALIDATION_SEED = 1021
OFFICIAL_VALIDATION_SEEDS = (2003, 2011, 2017, 2027)

HORIZON_DAYS = 168
DAYS_PER_YEAR = 336
TICKS_PER_DAY = 1200

DEFAULT_RANDOM_SEED = 20261205
DEFAULT_EPISODES = 300
DEFAULT_LEARNING_RATE = 0.001
DEFAULT_BATCH_SIZE = 128
DEFAULT_MAX_EPOCHS = 50
DEFAULT_PATIENCE = 8
