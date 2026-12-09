# AGENTS.md — Dwarf Survival Simulator / calibration

These instructions apply to this simulator folder. When placed inside `estudiantes/dwarf_fortress/simulator/` in the team fork, also follow `../AGENTS.md` and the professor's repository submission rules.

## Roles and mission
- This is a Python-only **approximation**, not Dwarf Fortress. Its mechanics must not be presented as verified game mechanics without evidence.
- The three team members design independent strategies using `POLICY_CONTRACT.md`. Codex owns implementation, debugging, tests and engineering documentation for assigned tasks.
- Calibration means **measuring the real game, estimating uncertain parameters, and verifying predictions**. A JSON snapshot alone is not calibration; `python -m dwarf_sim calibrate` only summarizes supplied CSV rows and does not update the model automatically.
- The scientific goal is survival of the original dwarves over a controlled horizon, with food, hydration, inventories and investment as mechanisms.

## Source of truth
Read these before changing relevant code:
- `README.md` and `RUN_GUIDE.md` — existing commands.
- `MODEL_CARD.md` and `SOURCE_EVIDENCE.md` — known approximations and inspected DFHack evidence.
- `POLICY_CONTRACT.md` — stable strategy interface; don't break it unilaterally.
- `REAL_GAME_INTEGRATION.md` and `EXPERIMENT_PROTOCOL.md` — safeguards, experiment protocol and evaluation splits.
- `dwarf_sim/real_probe.py` and `dwarf_sim/calibration.py` — actual existing capabilities.
- `CALIBRATION_GUIDE.md` and `CODEX_CALIBRATION_TASK.md` — current task and human procedure.
- Existing `../docs/` and `../AGENTS.md` when in the team repository.

## Autonomy and scope
1. Inspect the code and tests before editing. Keep changes small and restricted to the active task; reuse existing working implementations.
2. Reproduce errors from logs and code, resolve root causes, add regression tests and rerun them. Do not send routine errors to the user to debug for you.
3. Distinguish VERIFIED_LIVE, VERIFIED_SOURCE, UNIT_TESTED, INFERRED, BLOCKED and UNKNOWN in reports.
4. No fabricated empirical parameters, unit counts, sampling dates, dwarf status, measurements or passing-test claims. Do not populate a calibration CSV from simulator output or guesswork and label it real.
5. Never modify scientific evaluation rules, the agent interface, survival scoring or holdout scenarios just to improve benchmark scores.
6. Validate output schemas, timestamps, units, files and real vs synthetic provenance. Save evidence for every accepted calibration estimate.
7. Avoid adding dependencies unless needed; prefer Python standard library for diagnostics. Never execute uploaded binaries or archived programs merely for source inspection.

## Game safety
- Use the installed **Windows** Dwarf Fortress Classic and matching DFHack, with the game installation external to Git; find it through `DF_ROOT`.
- Read-only probes may run with a loaded fortress. **Never** unpause, queue orders, construct, alter stocks, change settings, restart/load saves, or run unattended tests without an explicitly identified **disposable experimental save** and permission for those specific mutations.
- Preserve the original saved game. Do not change Dwarf Fortress/DFHack vendor files, use resource-spawning cheats or bypass production mechanics.
- For authorized time-advancing experiments, require an explicit tick/time limit, before/after snapshots, watchdog/abort path and safe pausing. Do not start overnight runs as part of calibration.
- Distinguish total inventory from accessible usable inventory; detect reservations, containers, raw food classification, spoilage, stacking and production. Never infer consumption from a simple stock delta when other flows may have changed the stock.
- Do not infer a monotonic game clock from `frame_counter` before validation; verify year + year-tick behavior across boundaries.
- No game executables, `hack/`, raw saves, large logs, credentials or machine-specific paths in Git.

## Reporting
A task is complete only if its acceptance criteria were checked. Report concisely:
- Changed files / behavior.
- Unit tests and any live-game commands actually executed, with outcomes.
- Recorded measurements and confidence/identifiability limitations.
- Current blockers and the **single precise** human action required for each blocker.
- Next smallest task. Do not drift into training AI strategies or unrelated features.

## Handoff
Commit task-scoped changes on a feature branch; open a teammate-review pull request **in the fork**, not in the professor's upstream repository. The original upstream proposal must remain unaffected until the team coordinates it.
