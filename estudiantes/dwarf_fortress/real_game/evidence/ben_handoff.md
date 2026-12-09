# Ben handoff: GA and GA-multi

1. **Separate designation, started job and completed building — CONFIRMED_REAL.** Quickfort accepted two workshop designations, while both construction jobs remained suspended at build stage 0/3.
2. **Make resource availability typed and conservative — CONFIRMED_REAL / NOT_MEASURABLE_YET.** Three wood items existed, but they remained inside the embark wagon and were not usable by Buildingplan. `in_job` and flags alone do not establish reachability.
3. **Expose worker and blocker state — SUPPORTED_BY_SNAPSHOT.** A pending FellTree job and suspended construction jobs were visible; completion and hauling were not. GA should emit a blocked action with the exact missing material or job state.

GA and GA-multi were not executed against fabricated fields. GA requires `drink_units_accessible`, `empty_available`, queued/running production and difficulty fields that are not measured in these records. The smallest resolving experiment is one nearby tree designation through log hauling, then a workshop completion check with job and material snapshots.
