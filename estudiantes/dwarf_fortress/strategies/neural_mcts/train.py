"""Optional bounded self-improvement from actual PUCT simulator trajectories."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time
import traceback

import psutil
import torch

SIMULATOR = Path(__file__).resolve().parents[2] / "simulator"
STRATEGIES = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SIMULATOR), str(STRATEGIES)]
from mcts.policy import ACTIONS, action_mask
from policy_value.policy import FEATURES, build_model, encode


def atomic_replace(temp, path):
    for n in range(20):
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if n == 19: raise
            time.sleep((n + 1) * 0.1)


def atomic_json(path, data):
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with temp.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    atomic_replace(temp, path)


def load_rows(folder, source_hash, max_rows, max_data_mb, seed_start):
    files = sorted(folder.glob("demo_*_puct.jsonl"))
    if not files: raise FileNotFoundError("No generated PUCT demonstrations")
    if sum(f.stat().st_size for f in files) > max_data_mb * 1048576:
        raise OSError("PUCT data exceeds disk cap")
    train, valid = [], []
    digest = hashlib.sha256()
    for file in files:
        raw = file.read_bytes()
        parsed = [json.loads(line) for line in raw.splitlines()]
        if not parsed or not seed_start <= parsed[0]["seed"] < seed_start + 100:
            continue
        digest.update(raw)
        for row in parsed:
            expected_version = "puct-demo-v2" if seed_start >= 1300 else "puct-demo-v1"
            if (row["schema_version"] != expected_version or
                row["teacher"] != "oracle_search_puct" or
                tuple(row["action_order"]) != ACTIONS or
                row["source_checkpoint_sha256"] != source_hash or
                not seed_start <= row["seed"] < seed_start + 100):
                raise ValueError("Invalid PUCT demonstration provenance")
            legal = action_mask(row["observation"])
            target = row["policy_target"]
            if (row["action_mask"] != legal or abs(sum(target) - 1) > 1e-8 or
                any(target[i] and not legal[i] for i in range(5)) or
                not 0 <= row["value_target"] <= 1):
                raise ValueError("Invalid PUCT target")
            item = (encode(row["observation"]), target, row["value_target"], legal)
            (valid if row["seed"] % 8 >= 6 else train).append(item)
            if len(train) + len(valid) > max_rows:
                raise MemoryError("Replay cap exceeded")
    if not train or not valid: raise ValueError("Need disjoint PUCT train/validation seeds")
    return train, valid, digest.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--source-checkpoint", type=Path)
    p.add_argument("--max-epochs", type=int, default=30)
    p.add_argument("--max-wall-seconds", type=float, default=120)
    p.add_argument("--max-replay-rows", type=int, default=100000)
    p.add_argument("--max-data-mb", type=int, default=256)
    p.add_argument("--max-memory-mb", type=int, default=3072)
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--learning-rate", type=float, default=0.0002)
    p.add_argument("--patience", type=int, default=12)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--seed-start", type=int, default=1300)
    p.add_argument("--output", default="improved.pt")
    args = p.parse_args()
    torch.set_num_threads(1)
    out = args.artifacts.resolve() / "neural_mcts"
    source = (args.source_checkpoint or args.artifacts.resolve() / "policy_value/model.pt").resolve()
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    train, valid, data_hash = load_rows(out, source_hash, args.max_replay_rows,
                                        args.max_data_mb, args.seed_start)
    checkpoint = out / args.output
    progress = out / (Path(args.output).stem + "_progress.json")
    if checkpoint.exists() and not args.resume:
        raise FileExistsError(f"Existing checkpoint: {checkpoint}; use --resume")
    if args.resume and checkpoint.exists():
        initial = torch.load(checkpoint, map_location="cpu", weights_only=False)
        if initial["dataset_sha256"] != data_hash or initial["source_checkpoint_sha256"] != source_hash:
            raise ValueError("Resume provenance mismatch")
        epoch_start = initial["epoch"] + 1
        if epoch_start >= args.max_epochs:
            print(json.dumps({"checkpoint": str(checkpoint), "status": "already_complete",
                              "epochs_completed": epoch_start}))
            return
    else:
        initial = torch.load(source, map_location="cpu", weights_only=False)
        epoch_start = 0
    if initial["features"] != FEATURES or initial["actions"] != ACTIONS:
        raise ValueError("Source checkpoint schema mismatch")
    model = build_model(initial["hidden"])
    model.load_state_dict(initial["model"])
    opt = torch.optim.Adam(model.parameters(), lr=args.learning_rate)
    if args.resume and checkpoint.exists(): opt.load_state_dict(initial["optimizer"])
    rng = random.Random(217 + epoch_start)
    began = time.monotonic()
    best = float("inf")
    stale = 0
    history = []

    def loss_on(rows):
        x = torch.tensor([r[0] for r in rows], dtype=torch.float32)
        target_policy = torch.tensor([r[1] for r in rows], dtype=torch.float32)
        target_value = torch.tensor([r[2] for r in rows], dtype=torch.float32)
        legal = torch.tensor([r[3] for r in rows], dtype=torch.bool)
        logits, value = model(x)
        logits = logits.masked_fill(~legal, -1e9)
        pl = -(target_policy * torch.log_softmax(logits, dim=-1)).sum(dim=-1).mean()
        vl = torch.nn.functional.mse_loss(value, target_value)
        return pl + vl, pl, vl

    try:
        for epoch in range(epoch_start, args.max_epochs):
            if time.monotonic() - began >= args.max_wall_seconds: break
            rng.shuffle(train)
            model.train()
            for i in range(0, len(train), args.batch_size):
                opt.zero_grad()
                loss, _, _ = loss_on(train[i:i + args.batch_size])
                loss.backward()
                opt.step()
            model.eval()
            with torch.no_grad():
                loss, pl, vl = loss_on(valid)
            record = {"epoch": epoch, "validation_loss": loss.item(),
                      "policy_loss": pl.item(), "value_loss": vl.item(),
                      "wall_seconds": time.monotonic() - began}
            history.append(record)
            payload = {"model": model.state_dict(), "optimizer": opt.state_dict(),
                       "hidden": initial["hidden"], "features": FEATURES, "actions": ACTIONS,
                       "epoch": epoch, "dataset_sha256": data_hash,
                       "source_checkpoint_sha256": source_hash,
                       "teacher": "oracle_search_puct"}
            temp = checkpoint.with_name(checkpoint.name + ".tmp")
            torch.save(payload, temp)
            with temp.open("r+b") as stream: os.fsync(stream.fileno())
            atomic_replace(temp, checkpoint)
            rss = psutil.Process().memory_info().rss
            if rss > args.max_memory_mb * 1048576:
                raise MemoryError("Worker exceeded RSS cap")
            atomic_json(progress, {"status": "running", "latest": record,
                                   "train_rows": len(train), "validation_rows": len(valid),
                                   "dataset_sha256": data_hash, "peak_rss_bytes": rss})
            if loss.item() < best - 1e-5:
                best, stale = loss.item(), 0
            else: stale += 1
            if stale >= args.patience: break
        atomic_json(progress, {"status": "bounded_complete", "history": history,
                               "train_rows": len(train), "validation_rows": len(valid),
                               "dataset_sha256": data_hash})
    except BaseException:
        atomic_json(progress, {"status": "failed", "traceback": traceback.format_exc()})
        raise
    print(json.dumps({"checkpoint": str(checkpoint), "epochs_this_run": len(history),
                      "latest": history[-1] if history else None}, indent=2))


if __name__ == "__main__": main()
