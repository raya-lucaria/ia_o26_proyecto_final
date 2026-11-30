#!/bin/sh
# Run after the 1500-second trainer finishes. Evaluation uses a frozen player snapshot.
set -eu
root=results/v1-512x3-25min-2026-11-25-s41
player=builds/training-runs/v1-25min-2026-11-25/GangFight.app
.venv/bin/python training/benchmarks/prepare_v1_evaluation.py
.venv/bin/python training/evaluation/evaluate_policy.py --player "$player" \
  --checkpoint "$root/initial/GangFightFighterV4.pt" --units 512 --layers 3 \
  --opponents passive,random,chase,edge --rounds 100 --seed 9001 \
  --output "$root/evaluation-initial.json" > "$root/evaluation-initial.log" 2>&1
midpoint=$(cat "$root/midpoint-path.txt")
.venv/bin/python training/evaluation/evaluate_policy.py --player "$player" \
  --checkpoint "$midpoint" --units 512 --layers 3 \
  --opponents passive,random,chase,edge --rounds 20 --seed 9001 \
  --output "$root/evaluation-midpoint.json" > "$root/evaluation-midpoint.log" 2>&1
.venv/bin/python training/evaluation/evaluate_policy.py --player "$player" \
  --checkpoint "$root/v1-512x3/GangFightFighterV4/checkpoint.pt" --units 512 --layers 3 \
  --opponents passive,random,chase,edge --rounds 100 --seed 9001 \
  --output "$root/evaluation-final.json" > "$root/evaluation-final.log" 2>&1
.venv/bin/python training/benchmarks/analyze_v1_25min.py
.bootstrap/plot-env/bin/python training/benchmarks/plot_v1_25min.py
