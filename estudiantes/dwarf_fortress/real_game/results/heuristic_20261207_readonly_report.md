# Hermy heuristic integration: read-only gate

- **World/save:** `region3` / `region3`; Dwarf Fortress 53.17, DFHack 53.17-r1.
- **Original citizens:** IDs 80–86, all seven accounted for; no confirmed deaths.
- **Clock:** year 5, tick 16801 before and after diagnosis. Game paused. No ticks advanced.
- **Heuristic:** selected parameters v1, portable real DFHack observation, one decision: `WAIT` (quantity 1). No unsupported action. Execution status: preview only; no manager order or game mutation.
- **Orders/inventory:** zero manager orders; 30 usable plants, 60 drinks, 15 barrels, zero empty barrels, 3 usable wood. No changes observed.
- **Infrastructure/labor:** zero completed Stills, zero completed Carpenter's workshops, zero farm tiles. Seven living citizens; two currently picking up equipment and five with no current job. Profession and current job do not prove brewing or carpentry labor permissions, which remain unverified.
- **Why WAIT:** the real capability mask excludes BREW and MAKE_BARREL because their workshops are absent. Brewing also has no observed empty container. The policy was not changed.
- **Stop reason:** `region3` is the only loaded save and is not authorized for mutation. The 1200 tick advance and next observation were not performed. Minimum live integration success has not been reached.
- **Errors:** none in the read-only preview. All 17 lightweight offline tests passed. [Full policy observation and decision](heuristic_readonly_20261207_final.json).

To resume, use the game's normal **Save to New Timeline** procedure to make an independent experimental copy, load it in the existing DFHack game instance, pause, and verify that DFHack reports its new save directory name. Do not use `region3` for mutation. On the experimental copy, build a Still and Carpenter's workshop through normal game mechanics, provide an empty suitable container, and verify appropriate workers/labor if a production-action test is desired. Authorize the named copy and bounded 1200 tick trial before executing it.
