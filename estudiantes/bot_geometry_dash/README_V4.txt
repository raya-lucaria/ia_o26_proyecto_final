GD Adaptive V4 — local/offline copies only
=========================================
New files only, no Geode recompilation or Git operation.
Requires the earlier updates: gd_bridge.py, gd_session.py, train_rl.py,
train_cube_timing.py, cube_local_guard.py, ship_calibrated.py and their existing dependencies.

1. train_mechanics_v4.py: offline cube gravity and orb curriculum.
   Approximate physics: calibrated normal cube timestep; mirrored gravity and six provisional
   orb impulses (yellow, pink, blue, green, black, red). No exact real inverted/orb calibration.
   Uses a heuristic prior + neural residual, a mathematical beam teacher verified in the simulator,
   and n-step Double DQN from success/death rewards. Randomized courses/parameters and separate
   validation/test; selection includes successful orb activations and rejects excessive regression.
   Special scenarios include airborne starts. No user demonstration or actual level map.
   The output is experimental; the live trainer evaluates it against the previous policy first.
   --minutes is a training budget checked between iterations; final validation can add time.

2. train_live_adaptive_v4.py: real game. Use only unchanged local editor copies in normal mode,
   strict_protocol_v1, sync ON, auto-restart OFF, time scale 1.0. No game patch, practice checkpoints,
   or automatic official completions. Resume uses old search weights and position-triggered
   interventions, not exact frame replay. --legacy-csv downweights repeatedly attempted old
   branches; it is not training data. Beam keeps several distinct outcomes; stable root weight
   hashes and tested schedules are persisted. Branch selection learns from local-state outcomes,
   explores air/orbs and ship, and tries multi-action mutations after stagnation. --stall limits
   consecutive non-progress search iterations; no endless reset of rejected alternatives.
   The raw policy uses local observations, not level coordinates; search uses position to revisit
   the frontier. Candidate weights train on safe prefixes and corrected actions plus rehearsal.
   Failed interventions are evidence for the contextual search ranker, not automatically bad-action
   supervised labels. Candidate confirmation requires two real rollouts of each mode when promising,
   plus separate simulator rehearsal validation. Local handoff is a diagnostic for later skills,
   not proof of full-level learning, and local candidate weights are saved separately.
   Normal speed/size cube and ship, including experimental inverted physics; other modes,
   mini, dual, different speed stop as UNSUPPORTED. Actual ceiling and inverted velocity sign
   are provisional. A mechanic_events JSONL records observed flips and near-orb velocity changes.
   Save files: .pt/.ship.pt/.mechanics.pt (if accepted), .npz/.ship.npz/.mechanics.npz,
   .frontier.json, .beam.json, root checkpoints, .memory.jsonl, .terminal.json, .csv, .json.
   .local.pt etc are NOT globally approved. Resume only on the exact same local copy; length alone
   cannot verify identity. For a different level transfer models/banks/memory but NOT frontier/legacy CSV.
   On later same-level resume pass --resume-plan and --memory; keep all sibling root files.
   No practice checkpoint acceleration: each real attempt starts from the beginning.
   Learning is not guaranteed; the program saves initial verified weights if no candidate improves.

3. eval_adaptive_v4.py: independent real evaluation, no search intervention replay, with and without
   guard. Ship controller and optional mechanics prior are still used; no-guard is not purely neural.

4. test_adaptive_v4.py: tests mocked transitions, inversion, orb activation, beam deduplication,
   bank optimizers and save/reload. Not a test in Geometry Dash. Run in the project directory.
