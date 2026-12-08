# Recovery decisions

## 2026-12-05 / recovery hardening / Option B

**Problem and evidence:** The machine had several unexpected shutdown events, available RAM was only about 2.09 GB at inspection, and five 3100 JSON files were NUL-filled. The selected checkpoints loaded and matched recorded hashes. Thirty-two A and thirty-two C v2 data episodes were valid. The final 3100 run was incomplete and its legacy manifest name collided with the old 3000 run.

**Options considered:** A, resume all training and evaluation here; B, finish robust offline scripts and leave expensive runs to the operator or Lud.

**Choice and why:** B. The freeze cause is unknown and repeated unexpected shutdowns make a multi-hour local run unjustified. Existing training is sufficient to compare three implemented methods once the corrected held-out run is launched independently. The pipeline now refuses accidental artifact overwrites, validates resumed identities/configuration, separates seed-range manifests, and flushes checkpoint writes before atomic replacement.

**Scientific and transfer impact:** Simulator mechanics, reward, public observation, five actions, splits, and model selection remain fixed. A/C search still clones hidden state and is oracle-only. B's observation-only decisions are the transfer candidate, pending a real action adapter. The 3000 run remains diagnostic; no final winner is inferred from the three surviving 3100 files.

**Tests:** 44 simulator and 9 strategy tests passed; A generation/resume, B two-epoch smoke/resume, C one-epoch fine-tune, C five-policy search/resume, and PowerShell dry run passed. No new expensive training was performed.

**Uncertain/reversible:** Root cause of freezes; whether C generalizes on the untouched 3100–3103 set; whether additional v2 training would help. Existing artifacts remain intact.
