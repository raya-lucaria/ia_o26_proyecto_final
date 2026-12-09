# Ariadna handoff: heuristic and V2C

1. **Expose workshop readiness, not just workshop existence — CONFIRMED_REAL.** `test2` had Still and Carpenter buildings at stage 0/3 with suspended construction jobs. V1 must treat these as unavailable until completed and unsuspended.
2. **Keep accessibility unknown — CONFIRMED_REAL / NOT_MEASURABLE_YET.** Plants, drinks, barrels and wood were counted, but path accessibility was not measured. Do not turn `unflagged_units` into reachable units.
3. **Reconcile pending orders from observations — SUPPORTED_BY_SNAPSHOT.** The verified WAIT transition had no manager orders and no inventory delta. Pending-order memory must be cleared only by observed order or inventory changes, never by a submitted request alone.

V2C replay was unavailable because the research branch module is not present in this checkout. The smallest resolving experiment is a paused snapshot after a completed Still, one empty barrel, and one BREW order, followed by a short supervised interval with before/after orders, jobs and drink/plant/barrel counts.
