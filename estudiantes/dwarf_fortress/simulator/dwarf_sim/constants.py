"""Public simulation-time constants; Dwarf Fortress fortress mode."""
TICKS_PER_DAY = 1200
DAYS_PER_MONTH = 28
MONTHS_PER_YEAR = 12
DAYS_PER_SEASON = 3 * DAYS_PER_MONTH
DAYS_PER_YEAR = DAYS_PER_MONTH * MONTHS_PER_YEAR
TICKS_PER_YEAR = TICKS_PER_DAY * DAYS_PER_YEAR
VERSION = "0.2.0"
RESOURCES = ("PLANT", "SEEDS", "FOOD", "WOOD", "STONE")
SKILLS = ("grower", "brewer", "carpenter", "builder", "woodcutter", "miner", "gatherer")
JOB_KINDS = ("PLANT", "HARVEST", "BREW", "MAKE_BARREL", "BUILD_STILL", "BUILD_CARPENTER", "EXPAND_FARM", "BUILD_STORAGE", "GATHER_WOOD", "MINE_STONE", "GATHER_FOOD")
INVESTMENT_KINDS = ("BUILD_STILL", "BUILD_CARPENTER", "EXPAND_FARM", "BUILD_STORAGE")
DEFAULT_CONFIDENCE = {"time":"documented", "food_demand":"approximate_wiki", "drink_demand":"approximate_wiki", "brew_yield":"documented", "other_parameters":"provisional_uncalibrated"}
