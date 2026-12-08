# Scenario catalog and fair evaluation protocol

Scenarios are controlled **economic starting conditions**, not complete Dwarf Fortress maps. The selectable embark affects soil, availability of natural resources, water profile, and hazard multiplier. Starting food and drink are counted in *units*. Under the defaults, barrels each have a provisional capacity of 30 drink units; if you request more starting drinks than the barrels can hold, the overflow is omitted and logged.

## Presets

| Scenario | Overrides from convenient/default | Hypothesis tested |
|---|---|---|
| `convenient` | Default economy, farm, supplies and limited water; enemies off | Smoke testing and stable control |
| `scarce_food` | 4 other food, 3 plants, 5 seeds, **2 farm tiles**, slower crop growth | Farming investments and famine prevention |
| `scarce_drinks` | 5 starting drinks, 6 plants, 8 seeds, **water unavailable** | Brewing policy under hydration pressure |
| `container_shortage` | 3 barrels, 35 starting drinks, 12 plants, **water unavailable** | Barrel manufacturing and storage bottlenecks |
| `labor_shortage` | 3 available workers, 3 farm tiles, 45 starting drinks, **water unavailable** | Work scheduling and capacity investments |
| `dry_site` | Dry embark, no water source | Hydration alternative and land selection |
| `hostile_site` | Hostile embark and high enemy encounter rate | Survival under simplified raids and injuries |
| `combined_scarcity` | 5 other food, 4 plants, 4 seeds, 1 log, 9 drinks, 2 barrels, scarce economy, no water | Coordinated resource control with multiple bottlenecks |

**All overrides are hypothetical challenge-design choices, not measured DF scenario parameters.** A real-game analog should be prepared with normal game mechanics and documented by a save manifest. The default convenient scenario can be so easy that every policy survives the horizon; don't use it as the only scientific benchmark.

## Training protocol

- Debug: `convenient` seed 42 with a short horizon.
- Train: sample several scenarios and many seeds. Training may randomize initial inventories within controlled bounds.
- Validate: fixed, previously unseen seeds. Select policies and hyperparameters without touching the final test set.
- Test: predefined held-out scenario–seed pairs evaluated identically for every frozen policy.
- Real game transfer: use separate, unmodified experimental saves and the same state/action semantics as closely as possible.

Don't rank policies solely on survival in comfortable scenarios. Record first-death time, total original-dwarf-days alive, food/hydration shortages, labor, resource consumption, infrastructure added, and wall time.

## Core controls

```powershell
py -3.13 -m dwarf_sim benchmark --scenario combined_scarcity --policies wait threshold investor --seeds 11 22 33 44 55 --duration-years 2 --out results\scarcity_bench
py -3.13 -m dwarf_sim benchmark --scenario scarce_food --policies wait threshold investor --seeds 11 22 33 44 55 --duration-years 2 --out results\farming_bench
py -3.13 -m dwarf_sim benchmark --scenario scarce_drinks --policies wait threshold investor --seeds 11 22 33 44 55 --duration-years 2 --out results\brewing_bench
```

The seed is reproducible within the same model version and action sequence, but differing policies can consume pseudorandom values in different order. For rigorous comparisons, use many paired scenario–seed combinations and add separate exogenous random streams in a future version.
