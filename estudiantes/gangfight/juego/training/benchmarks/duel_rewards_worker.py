"""Transfer the recurrent duel policy and run a cut within its sealed PPO schedule."""

import json
from pathlib import Path
import sys
import tempfile

import object_lstm_worker as recurrent
from object_input_worker import train


BEHAVIOR = "GangFightFighterV6"
BASE_WIDTH, WIDTH = 565, 566
BASE_STEP = 30_000_134


def load_config(stage):
    return recurrent.load_config(stage, expected_behavior=BEHAVIOR, width=WIDTH)


def bootstrap(teacher, stage):
    recurrent.register_trainer_plugins()
    source, base_step = recurrent.read_checkpoint(teacher, BASE_WIDTH)
    if base_step != BASE_STEP:
        raise ValueError(f"Se esperaba el paso {BASE_STEP} en {teacher}, se obtuvo {base_step}.")
    behavior, width, settings, _ = load_config(stage)
    original = recurrent.make_policy(BASE_WIDTH, settings, source)
    expanded = recurrent.make_policy(width, settings, source)
    equivalence = recurrent.compare_initial_policies(original, expanded, base_width=BASE_WIDTH, width=width)
    with tempfile.TemporaryDirectory(prefix=".transferencia-", dir=stage) as scratch:
        saver = recurrent.TorchModelSaver(settings, scratch)
        for module in expanded:
            saver.register(module)
        model_path, (checkpoint_path,) = saver.save_checkpoint(behavior, 0)
        model, checkpoint = Path(model_path), Path(checkpoint_path)
        initial, step = recurrent.read_checkpoint(checkpoint, width)
        recurrent.check_onnx(model, width)
        if step != 0 or initial["Optimizer:value_optimizer"]["state"]:
            raise ValueError("La rama debe empezar en el paso cero con Adam nuevo.")
        for name in recurrent.POLICY_MODULES:
            new_column = initial[name][f"{recurrent.ENCODER}0.weight"][:, BASE_WIDTH:]
            if int(recurrent.torch.count_nonzero(new_column)):
                raise ValueError(f"La columna del reloj debe empezar en cero: {name}")
        recurrent.archive_milestone(stage, 0, 0, checkpoint, model, base_step=base_step)
    recurrent.write_json(stage / "transferencia.json",
                         dict(checkpoint=str(teacher), source_step=base_step, width=width, adam="nuevo",
                              schedule=settings.max_steps, equivalence=equivalence))
    print(json.dumps(equivalence), flush=True)


def main():
    recurrent.torch.set_num_interop_threads(1)
    if recurrent.torch.get_num_threads() != 1:
        raise RuntimeError("El piloto requiere un hilo de PyTorch.")
    command, *args = sys.argv[1:]
    if command == "bootstrap":
        bootstrap(*(Path(arg).resolve() for arg in args))
    elif command == "train" and args[2] == "--target":
        stage, attempt = (Path(arg).resolve() for arg in args[:2])
        train(stage, attempt, int(args[3]), args[4:], load_stage=load_config,
              inspect_checkpoint=recurrent.read_checkpoint, check_model=recurrent.check_onnx,
              base_step=BASE_STEP, archive_cutoff=True)
    else:
        raise SystemExit("Orden inválida para el trabajador de duelo.")


if __name__ == "__main__":
    main()
