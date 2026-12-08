"""Bounded offline policy/value distillation and frozen portable evaluation."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import statistics
import sys
import time
import traceback

SIMULATOR = Path(__file__).resolve().parents[2] / "simulator"
sys.path.insert(0, str(SIMULATOR))
from dwarf_sim.config import make_config
from dwarf_sim.portable import PortableSimulator, PortableThresholdPolicy
from policy import ACTIONS, FEATURES, PolicyValuePolicy, build_model, encode, mask

SCENARIOS = ("scarce_food", "scarce_drinks", "container_shortage", "combined_scarcity")


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2, default=str) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    atomic_replace(tmp, path)


def atomic_replace(tmp, path):
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 19: raise
            time.sleep(0.1 * (attempt + 1))


def load_demo(path, max_replay_rows=100000, max_data_mb=256):
    files = sorted(path.glob("demo_*.jsonl"))
    if not files:
        raise FileNotFoundError("No A demonstration JSONL files in " + str(path))
    if sum(f.stat().st_size for f in files) > max_data_mb * 1048576:
        raise OSError("Demonstration data exceeds disk read cap")
    digest = hashlib.sha256()
    train, valid = [], []
    for file in files:
        raw = file.read_bytes()
        digest.update(raw)
        for line in raw.splitlines():
            row = json.loads(line)
            if row["schema_version"] != "oracle-mcts-demo-v1" or tuple(row["action_order"]) != ACTIONS:
                raise ValueError("Demonstration schema/action mismatch")
            if row["teacher"] != "oracle_search" or row["observation"]["source"] != "simulator_projection":
                raise ValueError("Invalid teacher provenance")
            seed = row["seed"]
            if not 1000 <= seed < 1100:
                raise ValueError("Training dataset contains non-training seed")
            y = row["policy_target"]
            legal = mask(row["observation"])
            if (len(y) != len(ACTIONS) or abs(sum(y) - 1) > 1e-8 or
                any(not legal[i] and y[i] for i in range(len(y))) or
                not 0 <= row["value_target"] <= 1 or
                row["action_mask"] != legal):
                raise ValueError("Invalid demonstration targets")
            item = (encode(row["observation"]), y, row["value_target"], legal)
            (valid if seed % 8 >= 6 else train).append(item)
            if len(train) + len(valid) > max_replay_rows:
                raise MemoryError("Replay row cap exceeded")
    if not train or not valid:
        raise ValueError("Need both disjoint train and validation seed groups")
    return train, valid, digest.hexdigest()


def train(args, smoke=False):
    import torch
    torch.set_num_threads(1)
    data_dir = args.artifacts / "demonstrations"
    train_rows, valid_rows, digest = load_demo(data_dir, args.max_replay_rows, args.max_data_mb)
    if smoke:
        train_rows, valid_rows = train_rows[:8], valid_rows[:8]
    out = args.artifacts / "policy_value"
    out.mkdir(parents=True, exist_ok=True)
    checkpoint = out / ("smoke.pt" if smoke else "model.pt")
    progress = out / ("smoke_progress.json" if smoke else "progress.json")
    if checkpoint.exists() and not args.resume:
        raise FileExistsError(f"Existing checkpoint: {checkpoint}; use --resume")
    if args.resume and checkpoint.exists():
        old = torch.load(checkpoint, map_location="cpu", weights_only=False)
        if old["dataset_sha256"] != digest:
            raise ValueError("Dataset changed since checkpoint")
        if old.get("features") != FEATURES or old.get("actions") != ACTIONS:
            raise ValueError("Checkpoint feature/action schema mismatch")
        model = build_model(old["hidden"])
        model.load_state_dict(old["model"])
        start_epoch = old["epoch"] + 1
        if start_epoch >= args.max_epochs:
            print(json.dumps({"checkpoint": str(checkpoint), "status": "already_complete",
                              "epochs_completed": start_epoch}))
            return
    else:
        torch.manual_seed(42)
        model = build_model(args.hidden)
        start_epoch = 0
    opt = torch.optim.Adam(model.parameters(), lr=args.learning_rate)
    if args.resume and checkpoint.exists() and "optimizer" in old:
        opt.load_state_dict(old["optimizer"])
    rng = random.Random(42 + start_epoch)
    began = time.monotonic()
    history = []
    best_loss = float("inf")
    stale = 0

    def batch_loss(rows):
        x = torch.tensor([r[0] for r in rows], dtype=torch.float32)
        p = torch.tensor([r[1] for r in rows], dtype=torch.float32)
        v = torch.tensor([r[2] for r in rows], dtype=torch.float32)
        legal = torch.tensor([r[3] for r in rows], dtype=torch.bool)
        logits, predicted = model(x)
        log_probs = torch.log_softmax(logits.masked_fill(~legal, -1e9), dim=-1)
        policy_loss = -(p * log_probs).sum(dim=-1).mean()
        value_loss = torch.nn.functional.mse_loss(predicted, v)
        return policy_loss + value_loss, policy_loss, value_loss

    try:
        for epoch in range(start_epoch, args.max_epochs):
            if time.monotonic() - began >= args.max_wall_seconds: break
            rng.shuffle(train_rows)
            model.train()
            for i in range(0, len(train_rows), args.batch_size):
                opt.zero_grad()
                loss, _, _ = batch_loss(train_rows[i:i + args.batch_size])
                loss.backward()
                opt.step()
            model.eval()
            with torch.no_grad():
                loss, pol, val = batch_loss(valid_rows)
            record = {"epoch": epoch, "validation_loss": loss.item(),
                      "policy_loss": pol.item(), "value_loss": val.item(),
                      "elapsed_seconds": time.monotonic() - began}
            history.append(record)
            if loss.item() < best_loss - 1e-5:
                best_loss = loss.item()
                stale = 0
            else:
                stale += 1
            payload = {"model": model.state_dict(), "optimizer": opt.state_dict(),
                       "epoch": epoch, "hidden": args.hidden if start_epoch == 0 else old["hidden"],
                       "features": FEATURES, "actions": ACTIONS,
                       "dataset_sha256": digest, "teacher": "oracle_search",
                       "value_target": "actual remaining survival / remaining horizon; capped is right-censored"}
            tmp = checkpoint.with_suffix(".tmp")
            torch.save(payload, tmp)
            with tmp.open("r+b") as stream: os.fsync(stream.fileno())
            atomic_replace(tmp, checkpoint)
            if checkpoint.stat().st_size > args.max_checkpoint_mb * 1048576:
                raise OSError("Checkpoint exceeded disk cap")
            import psutil
            rss = psutil.Process().memory_info().rss
            if rss > args.max_memory_mb * 1048576:
                raise MemoryError("Worker exceeded RSS cap")
            atomic_json(progress, {"status": "running", "latest": record,
                                   "train_rows": len(train_rows), "validation_rows": len(valid_rows),
                                   "dataset_sha256": digest, "checkpoint": str(checkpoint),
                                   "rss_bytes": rss})
            if stale >= args.patience:
                break
        atomic_json(progress, {"status": "bounded_complete", "history": history,
                               "train_rows": len(train_rows), "validation_rows": len(valid_rows),
                               "dataset_sha256": digest, "checkpoint": str(checkpoint)})
    except BaseException:
        atomic_json(progress, {"status": "failed", "traceback": traceback.format_exc(),
                               "checkpoint": str(checkpoint)})
        raise
    print(json.dumps({"checkpoint": str(checkpoint), "epochs_this_run": len(history),
                      "last": history[-1] if history else None}, indent=2))


def evaluate(args):
    policy = PolicyValuePolicy(args.checkpoint or args.artifacts / "policy_value/model.pt")
    out = args.artifacts / "policy_value"
    out.mkdir(parents=True, exist_ok=True)
    seeds = range(3000, 3000 + args.eval_seeds) if args.split == "final" else range(2000, 2000 + args.eval_seeds)
    rows = []
    began = time.monotonic()
    for seed in seeds:
        for scenario in SCENARIOS:
            for name in ("wait", "threshold", "network"):
                if time.monotonic() - began >= args.max_wall_seconds:
                    break
                cfg = make_config(scenario, years=args.years, seed=seed,
                                  decision_days=args.decision_days, randomized_start=True,
                                  record_events=False, record_daily=False,
                                  record_actions=False, record_transitions=False)
                env = PortableSimulator(cfg)
                obs, _ = env.reset(seed=seed)
                agent = policy if name == "network" else PortableThresholdPolicy() if name == "threshold" else None
                if agent: agent.reset(obs, cfg.as_dict())
                start = time.perf_counter()
                done = capped = False
                while not (done or capped):
                    action = agent.act(obs) if agent else {"type": "WAIT"}
                    obs, _, done, capped, _ = env.step(action)
                m = env.sim.report()["metrics"]
                rows.append({"seed": seed, "scenario": scenario, "policy": name,
                             "survival_days": m["survival_objective_days"], "capped": capped,
                             "food_unmet": m["food_unmet_dwarf_days"],
                             "hydration_unmet": m["hydration_unmet_dwarf_days"],
                             "invalid_actions": m["actions_rejected"],
                             "wall_seconds": time.perf_counter() - start,
                             "search_transitions": 0})
                atomic_json(out / f"eval_{args.split}_{scenario}_{seed}_{name}.json", rows[-1])
    summary = {name: {"episodes": len(xs), "mean": statistics.mean(x["survival_days"] for x in xs),
                      "median": statistics.median(x["survival_days"] for x in xs),
                      "capped_fraction": statistics.mean(x["capped"] for x in xs),
                      "wall_seconds": sum(x["wall_seconds"] for x in xs)}
               for name in ("wait", "threshold", "network")
               if (xs := [x for x in rows if x["policy"] == name])}
    atomic_json(out / f"eval_{args.split}_summary.json", summary)
    print(json.dumps(summary, indent=2))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("smoke", "train", "evaluate", "report"))
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path)
    p.add_argument("--max-epochs", type=int, default=30)
    p.add_argument("--max-wall-seconds", type=float, default=120)
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--hidden", type=int, default=64)
    p.add_argument("--learning-rate", type=float, default=0.001)
    p.add_argument("--years", type=float, default=0.25)
    p.add_argument("--decision-days", type=int, default=7)
    p.add_argument("--eval-seeds", type=int, default=2)
    p.add_argument("--split", choices=("validation", "final"), default="validation")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--max-replay-rows", type=int, default=100000)
    p.add_argument("--max-data-mb", type=int, default=256)
    p.add_argument("--max-checkpoint-mb", type=int, default=64)
    p.add_argument("--max-memory-mb", type=int, default=3072)
    p.add_argument("--patience", type=int, default=15)
    args = p.parse_args()
    args.artifacts = args.artifacts.resolve()
    if args.mode == "report":
        print((args.artifacts / "policy_value/eval_validation_summary.json").read_text(encoding="utf-8"))
    elif args.mode == "evaluate": evaluate(args)
    else: train(args, smoke=args.mode == "smoke")


if __name__ == "__main__": main()
