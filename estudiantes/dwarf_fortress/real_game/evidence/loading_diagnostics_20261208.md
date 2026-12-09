# Save-loading diagnostics — 2026-12-08

## Findings

- Dwarf Fortress starts normally from the configured `DF_ROOT` and reaches the title menu responsively.
- `region5` remains protected. Its `world.sav` hash is unchanged: `019C7F3E517DDA18D7DD1BE54B2D607DFCB2A091BFD66E4B6A15284EA60C18EA`.
- `autosave 2` was previously loaded successfully and independently verified as a paused Fortress Mode save at year 5 tick 22759.
- `heuristic_baseline_20261208` is a 17-file copy with the expected source hash `2B43A6E0F5309FDF2EEE570A87A34C28B07E00239916027864929DC84C5B083A`.
- Two controlled `+load-save heuristic_baseline_20261208` launches made Dwarf Fortress nonresponsive before DFHack could observe a loaded world. Both disposable processes were stopped; no original save was touched.
- The normal title-menu path was also reached, but a reliable menu selection/load confirmation could not be established because the game window repeatedly lost foreground ownership to other Windows windows. No live action or advancement was attempted during this diagnostic pass.

## Interpretation

The copy is not shown to be byte-corrupt: its file count and `world.sav` hash match the verified saved source. The precise incompatibility between the saved state and the named-copy load path remains unresolved. The evidence does establish that direct CLI loading of the named copy is not reliable on this installation, while normal game startup is.

## Safety result

- No `region5` mutation.
- No action resubmission.
- No live ticks advanced in this pass.
- No production result claimed.
- Game left at the title/menu path with no loaded world.
