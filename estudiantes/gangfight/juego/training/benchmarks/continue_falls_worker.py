"""Continue the V6 policy at its saved absolute optimiser step."""

import json
from pathlib import Path
import sys

import yaml

from duel_rewards_worker import BEHAVIOR, WIDTH, load_config, recurrent
from object_input_worker import copy_atomic, train, write_json


ORIGIN = 2_083_386
TOTAL = 30_000_000
TARGET = ORIGIN + TOTAL
HORIZON = TARGET + 16_384
FLOORS = {"learning_rate": 1e-10, "beta": 1e-5, "epsilon": .1}


def prepare(stage, teacher, model, source_config):
    checkpoint, step = recurrent.read_checkpoint(teacher, WIDTH)
    recurrent.check_onnx(model, WIDTH)
    if step != ORIGIN:
        raise ValueError(f"Checkpoint de origen inesperado: {step}, se esperaba {ORIGIN}")

    source = yaml.safe_load(source_config.read_text())
    settings = source["behaviors"][BEHAVIOR]
    hyper = settings["hyperparameters"]
    old_horizon = settings["max_steps"]
    old_params = {key: hyper[key] for key in FLOORS}
    groups = checkpoint["Optimizer:value_optimizer"]["param_groups"]
    old_lr, = {group["lr"] for group in groups}
    if any(hyper.get(f"{key}_schedule") != "linear" for key in FLOORS):
        raise ValueError("La receta de origen debe usar los tres calendarios lineales.")
    lr_floor = FLOORS["learning_rate"]
    # Adam saves the rate at the last update. The other two decays used that same step.
    fraction_left = (old_lr - lr_floor) / (old_params["learning_rate"] - lr_floor)
    if not 0 < fraction_left <= 1:
        raise ValueError("Tasa de aprendizaje inválida en Adam.")
    last_update = old_horizon * (1 - fraction_left)
    if not 0 <= ORIGIN - last_update <= settings["hyperparameters"]["buffer_size"] * 2:
        raise ValueError(f"La tasa guardada no corresponde al paso de origen: {last_update}")
    effective = {key: floor + (old_params[key] - floor) * fraction_left for key, floor in FLOORS.items()}
    anchored = {key: floor + (effective[key] - floor) / (1 - ORIGIN / HORIZON)
                for key, floor in FLOORS.items()}
    hyper.update(anchored)
    settings["max_steps"] = HORIZON
    new_config = {key: source[key] for key in ("behaviors", "engine_settings", "torch_settings")}
    (stage / "config.yaml").write_text(yaml.safe_dump(new_config, sort_keys=False))
    load_continuation(stage)

    folder = stage / "run" / BEHAVIOR
    folder.mkdir(parents=True)
    copy_atomic(teacher, folder / "checkpoint.pt")
    recurrent.archive_milestone(stage, 0, ORIGIN, teacher, model, base_step=ORIGIN, origin_step=ORIGIN)
    write_json(stage / "continuacion.json", dict(source=str(teacher), origin=ORIGIN, target=TARGET,
        old_horizon=old_horizon, new_horizon=HORIZON, last_update_step=round(last_update),
        initial_old=old_params, effective_at_source=effective, reanchored_initial=anchored, floors=FLOORS,
        adam_state_entries=len(checkpoint["Optimizer:value_optimizer"]["state"])))
    print(json.dumps(effective), flush=True)


def load_continuation(stage):
    loaded = load_config(stage)
    if loaded[2].max_steps != HORIZON:
        raise ValueError("El horizonte configurado debe conservar el tramo completo de 30 M.")
    return loaded


def main():
    recurrent.torch.set_num_interop_threads(1)
    if recurrent.torch.get_num_threads() != 1:
        raise RuntimeError("PyTorch debe usar un hilo.")
    command, *args = sys.argv[1:]
    if command == "prepare":
        recurrent.register_trainer_plugins()
        prepare(*(Path(arg).resolve() for arg in args))
    elif command == "train" and args[2:4] == ["--target", str(TARGET)]:
        stage, attempt = (Path(arg).resolve() for arg in args[:2])
        train(stage, attempt, TARGET, args[4:], load_stage=load_continuation,
              inspect_checkpoint=recurrent.read_checkpoint, check_model=recurrent.check_onnx,
              base_step=ORIGIN, origin_step=ORIGIN)
    else:
        raise SystemExit("Operación u objetivo inválido para la continuación.")


if __name__ == "__main__":
    main()
