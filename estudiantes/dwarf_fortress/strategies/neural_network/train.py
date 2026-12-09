"""Train the supervised portable MLP with episode/seed-disjoint validation."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import random

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

from .config import (
    ACTION_NAMES,
    DEFAULT_BATCH_SIZE,
    DEFAULT_LEARNING_RATE,
    DEFAULT_MAX_EPOCHS,
    DEFAULT_PATIENCE,
    DEFAULT_RANDOM_SEED,
)
from .features import FEATURE_NAMES, fit_normalization, save_normalization
from .model import ValueMLP, observed_action_mse


def _open_text(path: Path):
    return gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else path.open(
        "r", encoding="utf-8"
    )


def load_records(path: Path) -> list[dict]:
    records = []
    with _open_text(path) as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            features = record.get("features")
            if not isinstance(features, list) or len(features) != len(FEATURE_NAMES):
                raise ValueError(f"invalid features on dataset line {line_number}")
            action = record.get("action_index")
            if type(action) is not int or not 0 <= action < len(ACTION_NAMES):
                raise ValueError(f"invalid action on dataset line {line_number}")
            target = record.get("target_normalized")
            if not isinstance(target, (int, float)) or not 0 <= target <= 1:
                raise ValueError(f"invalid target on dataset line {line_number}")
            records.append(record)
    if not records:
        raise ValueError("dataset is empty")
    return records


def _array(records, key, dtype):
    return np.asarray([record[key] for record in records], dtype=dtype)


def _dataset_statistics(records: list[dict]) -> dict:
    labels = [float(record["target_normalized"]) for record in records]
    return {
        "transitions": len(records),
        "episodes": len({record["episode_id"] for record in records}),
        "simulator_seeds": sorted({int(record["simulator_seed"]) for record in records}),
        "action_counts": dict(sorted(Counter(record["action_name"] for record in records).items())),
        "scenario_counts": dict(sorted(Counter(record["scenario"] for record in records).items())),
        "label_minimum": min(labels),
        "label_mean": sum(labels) / len(labels),
        "label_maximum": max(labels),
        "censored_transitions": sum(bool(record["censored"]) for record in records),
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_torch_save(path: Path, state_dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    torch.save(state_dict, temporary)
    os.replace(temporary, path)


def train_model(
    dataset_path: Path,
    model_output: Path,
    normalization_output: Path,
    history_output: Path,
    *,
    learning_rate: float = DEFAULT_LEARNING_RATE,
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_epochs: int = DEFAULT_MAX_EPOCHS,
    patience: int = DEFAULT_PATIENCE,
    random_seed: int = DEFAULT_RANDOM_SEED,
) -> dict:
    if learning_rate <= 0 or batch_size < 1 or max_epochs < 1 or patience < 1:
        raise ValueError("training hyperparameters must be positive")
    random.seed(random_seed)
    np.random.seed(random_seed)
    torch.manual_seed(random_seed)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)

    records = load_records(dataset_path)
    training = [record for record in records if record.get("split") == "train"]
    validation = [
        record for record in records if record.get("split") == "internal_validation"
    ]
    if not training or not validation:
        raise ValueError("dataset must contain train and internal_validation records")
    training_episodes = {record["episode_id"] for record in training}
    validation_episodes = {record["episode_id"] for record in validation}
    training_seeds = {int(record["simulator_seed"]) for record in training}
    validation_seeds = {int(record["simulator_seed"]) for record in validation}
    if training_episodes & validation_episodes:
        raise ValueError("episode leakage between train and validation")
    if training_seeds & validation_seeds:
        raise ValueError("simulator seed leakage between train and validation")

    training_raw = _array(training, "features", np.float32)
    validation_raw = _array(validation, "features", np.float32)
    stats = fit_normalization(training_raw)
    training_features = stats.transform(training_raw)
    validation_features = stats.transform(validation_raw)
    normalization_metadata = {
        "fitted_split": "train",
        "dataset": str(dataset_path),
        "training_simulator_seeds": sorted(training_seeds),
        "internal_validation_simulator_seeds": sorted(validation_seeds),
        "random_seed": random_seed,
    }
    save_normalization(normalization_output, stats, normalization_metadata)

    train_dataset = TensorDataset(
        torch.from_numpy(training_features),
        torch.from_numpy(_array(training, "action_index", np.int64)),
        torch.from_numpy(_array(training, "target_normalized", np.float32)),
    )
    validation_dataset = TensorDataset(
        torch.from_numpy(validation_features),
        torch.from_numpy(_array(validation, "action_index", np.int64)),
        torch.from_numpy(_array(validation, "target_normalized", np.float32)),
    )
    generator = torch.Generator().manual_seed(random_seed)
    train_loader = DataLoader(
        train_dataset, batch_size=batch_size, shuffle=True, generator=generator,
        num_workers=0,
    )
    validation_loader = DataLoader(
        validation_dataset, batch_size=batch_size, shuffle=False, num_workers=0,
    )

    model = ValueMLP().cpu()
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    best_loss = float("inf")
    best_epoch = 0
    epochs_without_improvement = 0
    history = []

    for epoch in range(1, max_epochs + 1):
        model.train()
        training_loss_sum = 0.0
        training_examples = 0
        for features, actions, targets in train_loader:
            optimizer.zero_grad(set_to_none=True)
            loss = observed_action_mse(model(features), actions, targets)
            loss.backward()
            optimizer.step()
            count = len(features)
            training_loss_sum += float(loss.detach()) * count
            training_examples += count

        model.eval()
        validation_loss_sum = 0.0
        validation_examples = 0
        with torch.no_grad():
            for features, actions, targets in validation_loader:
                loss = observed_action_mse(model(features), actions, targets)
                count = len(features)
                validation_loss_sum += float(loss) * count
                validation_examples += count
        training_loss = training_loss_sum / training_examples
        validation_loss = validation_loss_sum / validation_examples
        improved = validation_loss < best_loss - 1e-12
        history.append({
            "epoch": epoch,
            "training_mse": training_loss,
            "validation_mse": validation_loss,
            "best": improved,
        })
        if improved:
            best_loss = validation_loss
            best_epoch = epoch
            epochs_without_improvement = 0
            _atomic_torch_save(model_output, model.state_dict())
        else:
            epochs_without_improvement += 1
            if epochs_without_improvement >= patience:
                break

    summary = {
        "schema_version": 1,
        "status": "complete",
        "device": "cpu",
        "architecture": {
            "input_dim": len(FEATURE_NAMES),
            "hidden_layers": [64, 32],
            "activation": "ReLU",
            "output_dim": len(ACTION_NAMES),
        },
        "objective": "MSE on the output for the observed action only",
        "optimizer": "Adam",
        "learning_rate": learning_rate,
        "batch_size": batch_size,
        "maximum_epochs": max_epochs,
        "patience": patience,
        "epochs_completed": len(history),
        "best_epoch": best_epoch,
        "best_validation_mse": best_loss,
        "random_seed": random_seed,
        "dataset_sha256": _sha256(dataset_path),
        "model": str(model_output),
        "model_sha256": _sha256(model_output),
        "normalization": str(normalization_output),
        "normalization_sha256": _sha256(normalization_output),
        "splits": {
            "train": _dataset_statistics(training),
            "internal_validation": _dataset_statistics(validation),
        },
        "history": history,
        "final_test_used": False,
    }
    history_output.parent.mkdir(parents=True, exist_ok=True)
    temporary = history_output.with_name(history_output.name + ".tmp")
    temporary.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    temporary.replace(history_output)
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument(
        "--model-output", type=Path,
        default=Path("modelos/neural_network/mlp_v1.pt"),
    )
    parser.add_argument(
        "--normalization-output", type=Path,
        default=Path("modelos/neural_network/normalization_v1.json"),
    )
    parser.add_argument(
        "--history-output", type=Path,
        default=Path("modelos/neural_network/training_history_v1.json"),
    )
    parser.add_argument("--learning-rate", type=float, default=DEFAULT_LEARNING_RATE)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument("--max-epochs", type=int, default=DEFAULT_MAX_EPOCHS)
    parser.add_argument("--patience", type=int, default=DEFAULT_PATIENCE)
    parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
    args = parser.parse_args(argv)
    summary = train_model(
        args.dataset,
        args.model_output,
        args.normalization_output,
        args.history_output,
        learning_rate=args.learning_rate,
        batch_size=args.batch_size,
        max_epochs=args.max_epochs,
        patience=args.patience,
        random_seed=args.seed,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
