# Experiment protocol — fixed and randomized starts

## Hypothesis and score

Primary objective: **maximize time until the first original dwarf dies**, capped at the declared episode horizon. Main statistic is simulated survival days. Secondary measures: original dwarf-days alive, number surviving, food/hydration unmet demand, investment resources and compute cost. Keep the same metric definition across policies. A no-death run is *right-censored* at the horizon, not evidence that the agent would survive forever.

## Split for independent development

| Split | Start state | Seed handling | Purpose |
|---|---|---|---|
| Debug | One canonical convenient start | One fixed seed (`42`) | Regression and reproduction |
| Training | Scarcity profiles with `--randomize-start` | Developer-specific known seeds | Fit GA/RL/NN policies |
| Validation | Fixed scenario–seed list held out from training | Shared but not trained upon | Compare changes and tune |
| Final test | Additional fixed scenario–seed list | Locked until algorithm freeze | Fair final comparison |
| Real game | Manually prepared disposable saves with recorded initial state | Repeat where feasible | Estimate sim-to-real transfer |

Start from *the same scenario and same seed list* for all policies during every benchmark. One RNG seed guarantees repeatability of a fixed policy's run; it does **not** guarantee an identical future event timeline when different policies consume different random draws. Compare across multiple seeds and report uncertainty, not a single win.

## Never silently change the environment

All algorithm teams use the same source Git commit and config. They must not modify the reward, underlying resource constraints, observation availability, or test scenarios within their policy code. Record policy seed separately from environment seed when stochastic policies require it.

## Honest transfer

The simulator contains observable state and also some internal timers that the actual DFHack adapter may not expose. An agent that plans to transfer to the game should use only a documented **portable observation subset**. Record `observation_feature_contract` with each trained model. Real-world performance is reported separately from simulated performance; do not merge those statistics into one mean.

## Recalibration steps

1. Probe game with source-backed DFHack read-only commands on a disposable fort.
2. Collect real sowing/harvest/brewing/carpentry and eating/drinking events with worker IDs and elapsed ticks.
3. Calculate consumption per dwarf-day and distributions of work delays / yields.
4. Change simulator parameters with documented evidence and new version.
5. Rerun common regression tests and all relevant strategy baselines.
6. Compare the best simulated strategies with *real* independent game runs on Hermy, Lud and Silvia.
