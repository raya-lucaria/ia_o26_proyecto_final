# Project instructions

## Project objective

Develop and experimentally compare AI strategies for inventory management and productive capacity investment in Dwarf Fortress.

## Working principles

- Own implementation and debugging tasks end to end.
- Inspect the relevant existing code and installed APIs instead of assuming their behavior.
- Implement, execute, debug and retest until the task's acceptance criteria are satisfied.
- Do not return ordinary implementation errors to the user when they can be resolved independently.
- Prefer simple, maintainable solutions over unnecessary abstractions.
- Do not expand the task beyond its stated objective.
- Preserve existing working functionality and other contributors' changes.

## Testing

- A feature is not complete merely because its code has been written.
- Run relevant tests and fix failures introduced by the changes.
- Distinguish actual live verification from mocked tests and assumptions.
- Use disposable experimental saves for live game mutations.
- Never spawn resources or bypass normal game mechanics.
- Leave the game paused after live tests.
- Never overwrite baseline saves or modify vendor installation files.

## Collaboration

- Work on the assigned Git branch.
- Respect shared interface contracts.
- Avoid modifying unrelated modules.
- Do not commit game installations, credentials, virtual environments or large experimental datasets.
- Document important interface changes.

## Escalation

Ask the user only when:

- A research or design decision is required.
- An action requires authorization that has not been granted.
- A dependency or permission genuinely prevents further progress.
- The acceptance criteria cannot be satisfied without changing the agreed scope.

## Completion report

Report concisely:

1. What was implemented.
2. Tests executed and actual results.
3. Important design decisions.
4. Remaining genuine blockers.

Do not produce extensive research reports or additional documentation unless requested.