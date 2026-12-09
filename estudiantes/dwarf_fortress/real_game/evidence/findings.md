# Hermy real-game evidence package v2

Generated offline from recorded files on the evidence branch. The builder never connects to DFHack and never changes a save. Source SHA-256 values are in `source_manifest.json`.

## What is verified

- Seven validated real observations were recovered: three read-only DFHack calibration snapshots from `simulator/results/measurements/` and four heuristic trial observations from `real_game/results/`. Comparison reports and malformed records were rejected. Their source paths, timestamps and hashes are retained in `observations.jsonl` and `source_manifest.json`.
- `region3` and `test2` are separate trajectories. `region3` was an unsaved in-memory fortress state and has no active `world.sav`; it is not combined with `test2`.
- `test2` is a verified copy of completed save `test1`. The heuristic selected `WAIT` on `test2` and completed one real 1200 tick transition: year 5 tick 17043 to 18243. The game paused again; IDs 80–86 remained present; inventory and manager orders were unchanged.
- Manual setup on `test2` designated a Still and Carpenter's workshop. Both remained at build stage 0 with suspended construction jobs because materials were not attached. A tree chopping job was pending at the final paused observation. These are setup observations, not heuristic actions.

## What remains unknown

The adapter cannot prove path accessibility, edible food semantics for every item, completed-job history, worker assignment after a paused snapshot, or whether a manager order will complete. These values remain `null`, `unknown`, or are labeled as assumptions. Inventory flags are not treated as path accessibility.

The existing policy replay runs `AdaptiveScorePolicyV1` against all seven validated observations. `PolicyValuePolicy` was inspected but could not execute because CPU PyTorch is not installed in this environment. `FinalHeuristicV2C` is absent from this checkout; `AgenteGAMulti` is absent; `AgenteGA` and real model-based MCTS require fields not measured by these records. These are reported as unavailable or incompatible rather than receiving fabricated fields. See `policy_replay.csv`.

## Replay status

| Policy | Result on recorded observations | Reason |
|---|---|---|
| AdaptiveScorePolicyV1 | Executed on 7/7 | Only policy with a complete adapter |
| PolicyValuePolicy | 0/7 | CPU `torch` dependency unavailable |
| FinalHeuristicV2C | 0/7 | Frozen research-branch module absent |
| AgenteGA / AgenteGAMulti | 0/7 | Required accessibility, production and environment fields unmeasured; multi-agent module absent |
| Real model-based MCTS | 0/7 | No observation-conditioned surrogate binding |

The replay rows distinguish selected, submitted, accepted/designated, started, completed and independently observed state change. The read-only WAIT previews are therefore not counted as real execution; only the `test2` 17043→18243 record is verified execution.

## Ranked recommendations

### Ariadna: heuristic and V2C

1. **Highest impact / strong evidence:** expose completed and suspended workshop state plus job material blockers. The live setup had both workshops at stage 0 and two suspended construction jobs; the portable adapter reported workshops as unavailable.
2. **High impact / strong evidence:** keep food, plants, drinks, seeds, barrels and wood as typed stock rows with explicit `accessible: unknown` and `in_job` counts. The real snapshots show 30 plants, 60 drinks, 15 barrels and 3 wood, but accessibility was not measured.
3. **Medium impact / direct evidence:** preserve a durable pending-order belief and reconcile it against observed manager orders and inventory deltas. The verified WAIT cycle had zero orders and no inventory change, so no production completion should be inferred.

### Ben: GA

1. **Highest impact / strong evidence:** represent material availability and blocked construction jobs separately from designations. Quickfort accepted two workshop designations, yet both jobs stayed suspended because materials were unavailable to Buildingplan.
2. **High impact / direct evidence:** add job type, suspend state, position and assigned-worker fields where visible; keep assignment unknown when absent. A pending `FellTree` job was visible, but completion and hauling were not.
3. **Medium impact / direct evidence:** make gathering and construction actions produce explicit `submitted`, `started`, and `completed` states. The tree designation and workshop designations were accepted requests, not completed jobs.

### Alondra: simulator reconstruction and model-based search

1. **Highest impact / strong evidence:** model partial observability explicitly. Real DFHack did not expose path accessibility, completed-job history, or reliable workshop completion from a snapshot.
2. **High impact / direct evidence:** separate construction queues and suspended jobs from production capacity. A workshop can exist in the building list while still being unusable at build stage 0.
3. **Medium impact / strong evidence:** label model-based MCTS rollouts as approximate and mask actions using observed workshop capability. Do not use hidden simulator state as if it were a real observation.

No production transition was verified in this package. Do not report the manual workshop setup or accepted tree designation as autonomous strategy success.
