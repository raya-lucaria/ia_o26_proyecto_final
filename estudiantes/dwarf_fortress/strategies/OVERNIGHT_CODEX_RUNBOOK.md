# Overnight Codex runbook — AlphaZero-style dwarf survival research

**Project:** `ariadnaquijano/ia_o26_proyecto_final`  
**Official project folder:** `estudiantes/dwarf_fortress/`  
**Coordinator branch:** `research/alphazero-foundation`  
**Three experiment branches:** `research/mcts-pure`, `research/policy-value-net`, `research/neural-guided-mcts`

> **EXECUTION DIRECTIVE TO CODEX:** Take ownership of the complete implementation, local testing, training, GitHub pushes, and three **unmerged** pull requests in the order below. Do not stop at a plan or bounce ordinary errors back to the user. Make decisions and document them. If a resource/permission barrier genuinely prevents progress, leave runnable scripts and an exact recovery procedure. Never claim unexecuted tests or nonexistent PRs passed or exist.

## 0. Non-negotiable research goal

**Maximize the time until the first death among the original dwarves, within a declared simulation horizon.** Compare three approaches under **identical simulator mechanics, public observations, allowed actions, training/evaluation splits and survival metrics**:

1. **A — Pure single-agent MCTS / UCT** (no neural net; generate demonstrations).
2. **B — Policy–value network** trained using A's search demonstrations; deploy **network-only** (no search).
3. **C — Neural-guided MCTS / PUCT**, reusing A's search code and B's model; give C a substantive, protected compute budget.

Do not substitute a different objective such as maximizing inventory, reward-shaping score or task completion. These can be diagnostics, not the primary comparator. Every strategy must implement the existing `reset(observation, config)`, `act(observation)`, and optional `observe_transition(...)` policy interface. **Every final policy takes ONLY the public portable observation schema, not private simulator state, hidden need clocks, true RNG state, future crops or game-only internals.**

The simulator is approximate and stochastic. An algorithm allowed to clone the exact simulator state *inside search* must be labeled **`oracle_search`** and is **not directly deployable in Dwarf Fortress**. Keep separate evaluation for `portable_policy` / model-based search if legitimately implementable. Distill search into a portable observation-only network; evaluate transfer readiness separately. The existing real DFHack adapter is **read-only**; do **not** operate an actual live fortress or present simulator results as real DF results.

Start with portable actions `WAIT`, `BREW(1)`, `BREW(2)`, `MAKE_BARREL(1)`, `MAKE_BARREL(2)`. A small action vocabulary may be insufficient to maintain long-term food supplies. Before extensive training, run a **controllability check** (threshold and investor baselines, short searches across intermediate-scarcity scenarios). If no viable policy can affect a shortage, record the evidence and either adapt exploration within already supported actions or make a documented scientific decision about a *separately versioned, real-supportable* action-contract extension. Never alter simulator physics, survival scoring, or hidden variables merely to make a strategy look better. Re-evaluate all strategies whenever a shared contract legitimately changes.

## 1. Authority, constraints and local-first principle

The operator authorizes autonomy **within this project**: inspect code, edit/create files, install ordinary Python dependencies into project-local virtual environments, run tests, train models on the operator's computer, create Git branches/worktrees, push **strategy branches only**, and open PRs for review. This does **not** authorize force-pushing/rebasing other contributors' work, deleting unrelated files, exposing credentials, modifying the original game or save files, making paid external API calls, or merging any PR into `main`.

- Work locally in **PowerShell on Windows**. Do not migrate to WSL/Docker unless necessary and documented.
- All model training and evaluation must run as **local Python processes**, not by repeated Codex inference. Codex is for writing/debugging scripts and checking results, not itself performing thousands of training decisions.
- Use CPU by default. Test actual installed Python/PyTorch/GPU before selecting an accelerator. Keep default concurrency at one training process; choose conservative RAM/disk limits based on the host. Avoid unbounded multiprocessing or expensive copies of event logs.
- Never assume Codex remains online all night, or that quota/network/power stays available. **Build standalone, resumable local Python training/evaluation scripts early**, then launch local bounded runs. They should keep working if Codex stops issuing messages, subject to the process/session staying alive.
- No game executable, `hack/`, save files, secrets, huge replay data or weights in Git; store large artifacts outside the repository.
- Read the existing team `AGENTS.md`, simulator `AGENTS.md`, strategy-specific `AGENTS.md` / `TASK.md`, and shared `strategies/README.md`. If a prior note conflicts with this runbook about strategy training, this file is the operator's current instruction; never override explicit game-safety or course restrictions.

## 2. First synchronize and protect the repository

**Do this before development.** The three strategy branches and directories already exist remotely; **reuse**, do not recreate or overwrite them.

1. From the user's existing local clone, execute `git status --short`, `git remote -v`, `git fetch origin --prune`, `git branch -avv`, and inspect branches and current PRs. Ensure the remote is the team fork.
2. Preserve any uncommitted edits before branch changes. Do not discard, clean, reset, force push or overwrite local contributor changes. If changes are unrelated, create a descriptive safeguard branch or patch/commit **only with evidence and minimal scope**. Never push unrelated private files.
3. Update the local base to the remote safely (`git pull --ff-only` on clean checked-out branches where appropriate). Review differences between `origin/main` and `origin/research/alphazero-foundation`; incorporate safe, relevant newer changes into the foundation *by ordinary merge*, not history rewrites. Never push to `main`.
4. If this runbook has just been copied into the checkout and is not tracked yet, commit **only this Markdown file** on `research/alphazero-foundation` and push that branch first; the experiment branches will inherit it through the normal merges below. Push any other intended local foundation fixes to that same research branch, **not `main`**. Confirm the canonical simulator remains at `estudiantes/dwarf_fortress/simulator/`, and instructor-owned files remain untouched.
5. Create **separate Git worktrees** (preferred) for `research/mcts-pure`, `research/policy-value-net`, `research/neural-guided-mcts`, using sibling folders outside the clone (e.g. `../dwarf_research_worktrees/mcts`, `.../policy_value`, `.../neural_mcts`). If branches are already checked out elsewhere, reuse those worktrees. Do not create duplicate new branch names.
6. Synchronize each strategy worktree with the updated foundation using normal merges. Keep all code edits under `estudiantes/dwarf_fortress/`. Record baseline commit SHA and branch heads in a machine-readable run manifest.
7. Create **a single external artifact directory** (e.g. `../dwarf_research_artifacts/`), with `mcts/`, `demonstrations/`, `policy_value/`, `neural_mcts/`, and `reports/`. The three worktrees share data via explicit absolute paths. Never rely on an artifact existing only in one Git worktree.

**Suggested verification commands (not a blind script; inspect state first):**

```powershell
$repo = (git rev-parse --show-toplevel).Trim()
cd $repo
git status --short
git fetch origin --prune
git branch -avv
$env:AZ_ARTIFACTS = Join-Path (Split-Path $repo -Parent) 'dwarf_research_artifacts'
New-Item -ItemType Directory -Force $env:AZ_ARTIFACTS | Out-Null
```

For branch A, the intended worktree command (when the local branch is already known and is not checked out in another worktree) is:

```powershell
git worktree add "$(Split-Path $repo -Parent)\dwarf_research_worktrees\mcts" research/mcts-pure
```

If the local branch does not yet exist, use `git worktree add -b research/mcts-pure <path> origin/research/mcts-pure`. Repeat appropriately for B and C. Handle worktree errors from actual Git state instead of overwriting anything.

## 3. Build independent offline execution *before* heavy experimentation

This requirement guards against Codex quota exhaustion. During the first engineering stage, implement, test and document:

- A strategy-local CLI for **smoke**, **train/generate**, **evaluate**, **resume** and **report**. A standalone shell/PowerShell command must invoke each experiment without Codex.
- A portable shared command runner or an `OVERNIGHT_COMMANDS.ps1` that knows worktree paths, separate training/evaluation splits and artifact directories; writes exact command lines into a log. This file must remain usable even if Codex can no longer respond.
- Limits: configurable `max_wall_seconds`, `max_episodes`, `max_search_sims`, depth/horizon, replay size, data/checkpoint disk caps, and peak memory limits; one process at a time by default.
- Atomic checkpoints (write temp file then replace), run manifest, periodic progress JSON/CSV, resume flag, Ctrl-C/termination handling and traceback/error log. A partially completed job must not corrupt the last good checkpoint.
- Recorded **start/finish/failure** status and checkpoint paths per job. A controller should be able to run A → B → C → final evaluation in sequence without requiring interactive Codex prompts.
- A tested mini-run for each command. Do not print a hypothetical command as tested. If a stage isn't implemented yet, emit an explicit `NOT_IMPLEMENTED`/`BLOCKED` status rather than pretending it ran.
- Log the OS, Python version, hardware/accelerator, policy/action/schema versions, Git SHAs, scenario configs, training seeds, evaluation seeds, source of MCTS demonstrations and model checkpoint hash.

If using PyTorch, install compatible pinned dependencies **inside a branch-local venv**, not globally, and keep the core simulator standard-library compatible. Do not download pretrained weights or use cloud services without a concrete documented necessity.

## 4. Strict sequence and branch/PR rules

### A — `research/mcts-pure` (first)

Read `strategies/mcts/AGENTS.md` and `strategies/mcts/TASK.md`; implement **pure stochastic UCT MCTS** and a compact reproducible demonstration generator. No policy/value network in A.

- Verify search correctness, terminal reward, action masking, no alternating-player sign inversion, independent rollout randomness and that rollouts do not mutate the live simulator trajectory.
- Benchmark WAIT, portable threshold, and MCTS on paired development seeds, including challenging and intermediate scarcity scenarios. Record baseline score, capped fraction, shortages, runtime and simulation transitions.
- Produce a versioned JSONL MCTS demonstration dataset in the external artifact directory: **portable observation**, stable action order/mask, root visit probabilities, source `oracle_search` or `portable_search`, per-decision value target from the actual completed episode with right-censoring notation, simulator commit, seed/scenario and teacher budget. Reject invalid samples.
- Make the demo generator checkpoint/resume by episode, not one giant in-memory list.
- After real training/generation and tests, commit scoped code + a **small results summary**, push `research/mcts-pure`, and create **PR A** against `research/alphazero-foundation` in the team fork. DO NOT MERGE.

### B — `research/policy-value-net` (second)

Before coding B, **merge the latest pushed A branch into B using a regular merge**, keeping A's code and dataset schema. B's PR will be **stacked on A**, so only B's new code should appear in its diff. The large demonstration dataset itself remains outside Git.

Read `strategies/policy_value/AGENTS.md` and `strategies/policy_value/TASK.md`; implement CPU-friendly small PyTorch policy–value MLP using **only portable observation features**. Train on A's real generated demonstrations; never train a claimed real model exclusively on toy fixtures.

- Keep action vocabulary/order identical to A; treat null/missing fields explicitly, implement masked action logits.
- Train policy head against MCTS root distribution; value head against normalized **remaining** survival. Distinguish right-censored horizon results from observed deaths; save feature schema, normalization and model metadata with checkpoint.
- Use disjoint train/validation/held-out seeds. Measure policy/value losses, validation stability, actual frozen **network-only** survival, time per action, CPU/RAM and model size.
- When network training is complete and assessed, commit code + small honest summary, push `research/policy-value-net`, create **PR B** against `research/mcts-pure`. DO NOT MERGE.

### C — `research/neural-guided-mcts` (third, protected priority)

Before coding C, **merge the latest pushed B branch into C**; this transitive merge includes A. This permits C to reuse A's search and B's encoder/model without duplicating core code. C's PR must be stacked on B.

Read `strategies/neural_mcts/AGENTS.md` and `strategies/neural_mcts/TASK.md`; implement PUCT with policy priors/value leaf bootstrap, then optionally **iterative improvement** through self-generated simulator trajectories (single-agent survival episodes, not adversarial chess self-play).

- Correctly integrate step rewards + remaining survival value in consistent units. No alternating-player sign flips. Handle terminal and capped trajectories.
- Compare pure UCT vs trained network alone vs PUCT under matched observable features/actions, fixed held-out scenario–seed pairs, and **matched search budgets** where applicable. Report both prediction/computation cost and survival.
- Keep search-based oracle results separate from directly transferable network-only decisions. If a credible observation-conditioned world model/belief sampler is not available, **do not label online PUCT transferable**. The trained network itself may be portable once real DFHack actions are implemented.
- Give C sufficient exploration even if A or B appears weak, because **testing the combined AlphaZero-inspired method is a primary requirement**. Consider extra training only after C has a working pilot and a comparative signal.
- Commit code + a small summary, push `research/neural-guided-mcts`, create **PR C** against `research/policy-value-net`. DO NOT MERGE.

### GitHub PR acceptance rule (applies individually)

Do **not** open a PR for a branch until implementation, real local tests and a meaningful bounded training/evaluation run are done to the extent feasible. Don't delay all PRs until the final experiment; open A, then B, then C after their respective completion. Draft PR is allowed **only** if a genuine blocker prevents completing the intended experiments, and its body must state exactly what is incomplete.

Use `gh auth status` and `gh pr create --repo ariadnaquijano/ia_o26_proyecto_final --base <base> --head <head> --title <title> --body-file <file>`, adapting to the actual installed GitHub CLI. Verify that each PR really exists via `gh pr view`. Never merge any PR, including the existing foundation PR #5, and never push directly to `main`. If GitHub authentication is unavailable, push code if possible and save an explicit `PR_BLOCKED.md` containing compare/PR URL and the precise missing auth step. Never claim PR created when it wasn't.

The stacked PR targets are **intentional**:

| PR | Head | Base | Contains |
|---|---|---|---|
| A | `research/mcts-pure` | `research/alphazero-foundation` | MCTS code + evidence |
| B | `research/policy-value-net` | `research/mcts-pure` | New neural-network work only |
| C | `research/neural-guided-mcts` | `research/policy-value-net` | New PUCT/AlphaZero-style work only |

Because all are **unmerged**, B and C include inherited code from earlier branches on disk, but their PR diffs should remain isolated. Check `gh pr diff` / `git diff <base>...HEAD --stat` before opening each PR. **No PR targets the professor's upstream.**

## 5. Overnight compute policy and adaptive allocation

Use an explicit, operator-editable **total local-training wall-time cap**, conservatively default **8 hours** if the operator does not provide a different number. This is a **resource limit**, not a promise that all three implementations can be finished in that time. Have an independent script enforce the cap even if Codex quits. Avoid starting a long run until all intended stages have a tested executable command, clear checkpointing and a feasible scenario/action test.

Suggested starting allocation of the *remaining measured training budget* after implementation smoke tests:

| Use | Starting fraction | Priority |
|---|---:|---|
| A: MCTS demonstration collection | 20% | Get useful variety and verified labels |
| B: Policy–value training | 20% | Achieve a reliable nontrivial network |
| C: PUCT/iterative improvement | **45%** | Protected major experiment |
| Final independent, frozen comparison | 15% | Never spend this on training |

After each measured short run, adjust budgets based on **held-out development validation**, not the untouched final test set: survival gain, capping rate, compute-per-decision, dataset diversity, overfitting and bottlenecks. Record every reallocation. Guarantee C is attempted with a meaningful budget unless a verified technical blocker makes it impossible. Do not allocate hours to an obviously degenerate or broken algorithm; invest in fixing meaningful bottlenecks first.

No experiment may use the final evaluation seeds for training, demonstration selection, model/hyperparameter tuning or decisions about which strategy to favor. Evaluation code must freeze policy weights before scoring.

Suggested resource ceilings (adapt after measuring host): at most one heavy training process; avoid exceeding approximately **50–60% of physical RAM** by the Python worker; record a disk quota; write progress every few minutes or defined episode count, not every step; keep at least one valid checkpoint on disk at all times. A desktop sleeping or shutting down can stop a normal Python subprocess—arrange OS power settings and process lifecycle *before* relying on an overnight run, but do not change machine-wide settings silently.

## 6. If Codex reaches a usage limit or cannot complete everything

This contingency must be prepared **at the start**, not after quota is exhausted:

1. Have the local Python / PowerShell training and evaluation scripts implemented and smoke-tested before spending the bulk of the Codex budget on algorithm variants.
2. Write a single **`RUN_OFFLINE.md`** in the newest completed strategy branch with copyable PowerShell commands for installing its environment, generating demonstrations, training/resuming B, training/resuming C, and the final frozen benchmark (or explicit not-yet-implemented markers).
3. Have a **`RUN_OVERNIGHT.ps1`** or equivalent standalone Python orchestration script that can sequentially execute available stages with absolute log paths, continue/stop policy, remaining wall-time cap and exit status. Avoid interactive prompts; no Codex calls from within the training loop.
4. Save the last good Git commit, checkpoint paths, artifact hashes and failure details before stopping; push branch changes when possible.
5. If a stage is incomplete, produce a **`HANDOFF_REQUIRED.md`** stating which code/tests exist, which don't, current failure reproduction, and exactly what local commands the operator should run. Never call an unexecuted training command a completed run.
6. A blocked stage must not prevent independent runnable tests of completed earlier stages. Record the remaining work without inventing outcomes.

A free-standing Python script can continue using local compute without further Codex **model calls**, but only while its host process and computer stay running. No guarantee is made that a Codex CLI agent will remain active after usage is exhausted.

## 7. Autonomous decisions and durable record

You have latitude to choose search enhancements, network architecture, data generation curriculum, rollout controls, branch-specific training schedules, optimizers, regularization, evaluation diagnostics and performance engineering. Optimize for **survival generalization and actual transferability**, not decorative algorithm complexity.

For every substantive change write an append-only **`CRITICAL_DECISIONS.md`** inside the relevant strategy directory and summarize the important decisions in the final report. Each entry must include:

```text
Date / branch / commit:
Problem and observed evidence:
Options considered:
Chosen action and why:
Scientific trade-off and transferability impact:
Changes to code or experiment version:
Tests/results supporting or contradicting the decision:
What remains uncertain or reversible:
```

Examples requiring documentation: changing action list, using full hidden simulator state for oracle MCTS, changing value bootstrap and survival targets, shifting away from a neural-network architecture, adding a learned dynamics model, stopping an unpromising approach, or reallocating >15% of total training budget. Ordinary bug fixes can go in commits and tests without a lengthy decision note.

If a decision changes shared **public** observations, actions or evaluation rules, do not modify only one strategy: version the contract, propagate to all three, rerun common comparisons and explain why it is relevant to **real DFHack**. Do not secretly improve a strategy by editing simulator mechanics. For critical missing game authorization or external credentials, produce a precise blocker; full permission for local strategy coding does not authorize manipulating non-disposable real saves.

## 8. Morning artifacts and success gates

At the end, or at each durable stopping point, create **`strategies/OVERNIGHT_SUMMARY.md`** on branch C (or the furthest completed branch), with:

- Verified Git branch names, commit SHA, **actual unmerged PR URLs and target bases** (or the exact reason any PR could not be created).
- Per-strategy status: implemented / tested / trained / evaluated / blocked. Include executed commands, test pass/fail counts, machine, elapsed training wall time, number of episodes/search simulations, latest checkpoint and resume command.
- One comparison table with mean and median survival days, capped-at-horizon %, shortage measures, invalid actions, wall/CPU time, peak RAM and number of searched simulator transitions, using **the same held-out evaluation scenarios/seeds**.
- An explicit distinction between **oracle search**, **portable network-only**, **portable online search with a validated belief model**, and **real DFHack** (not yet implemented).
- Confounding issues: action-space bottlenecks, uncalibrated dynamics, easy-scenario saturation, stochastic seed drift, teacher–student mismatch.
- Critical decisions and links to each strategy's `CRITICAL_DECISIONS.md`.
- Exact commands to run and resume experiments offline. No secrets, absolute personal paths or large binary outputs in Git.
- Which approach looks most promising, with evidence and uncertainty; distinguish **best simulated performance** from **most realistic game-transfer candidate**.

If any one approach genuinely warrants extra compute, also create **`strategies/LUD_FOLLOWUP.md`** containing: target branch/commit and exact model/checkpoint provenance, scientific hypothesis, validation criterion, recommended additional *bounded* wall-time budget (choose from measured throughput), number of episodes/search simulations, machine requirements, commands to launch/resume/stop on Lud, where artifacts go, expected new information and conditions for ending the experiment. **Do not run anything on Lud yourself.**

**Done means:** A, B and C each have independently tested runnable code, meaningful local training/evaluation within available resource limits, an honest result summary, branch push and unmerged PR where authorization permits. If not done, report *partial completion* accurately with a runnable local continuation path. Never merge to `main`, never claim successful real-game deployment, and never conceal weak or negative results.

---

## One-line starter prompt for the operator to paste into Codex

> Read `estudiantes/dwarf_fortress/strategies/OVERNIGHT_CODEX_RUNBOOK.md` and execute its entire authorized local workflow in sequence, A → B → C. Own coding, debugging, training, tests, Git pushes and **three unmerged PRs**. Start by inspecting/syncing the actual repository and setting up separate worktrees; use the existing strategy branches. Run training through standalone local Python processes, with checkpoints and a bounded wall-time budget. Don't ask me for routine debugging. Make and document major scientific decisions, protect the final holdout and preserve all existing code. Create the morning summary and any Lud follow-up instructions. If quota or access stops you, leave verified offline commands and exact handoff state rather than claiming completion.
