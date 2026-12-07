"""Transfer the trained recurrent policy to object inputs and run its continuation."""

import json
from pathlib import Path
import sys
import tempfile

import onnx
import yaml

from object_input_worker import (
    BRANCHES,
    ENCODER,
    POLICY_MODULES,
    SEED,
    WIDTHS,
    TorchModelSaver,
    TrainerSettings,
    archive_milestone,
    copy_atomic,
    make_policy,
    register_trainer_plugins,
    torch,
    train,
    write_json,
)


BASE_STEP = 10_000_050
BASE_WIDTH = WIDTHS["GangFightFighterV4"]
BEHAVIOR = "GangFightFighterV5"
WIDTH = WIDTHS[BEHAVIOR]
HIDDEN = 512
MEMORY = 256
SEQUENCE = 32


def read_checkpoint(path, width):
    state = torch.load(path, map_location="cpu", weights_only=True)
    policy = state["Policy"]
    branches = tuple(policy["discrete_act_size_vector"].flatten().tolist())
    if (branches != BRANCHES or policy["memory_size_vector"].item() != MEMORY
            or policy["continuous_act_size_vector"].item() != 0):
        raise ValueError(f"El contrato de acciones o memoria recurrente es incompatible: {path}")
    gates = 4 * (MEMORY // 2)
    recurrent = "network_body.lstm.lstm."
    expected = {
        f"{ENCODER}0.weight": (HIDDEN, width),
        f"{ENCODER}2.weight": (HIDDEN, HIDDEN),
        f"{recurrent}weight_ih_l0": (gates, HIDDEN),
        f"{recurrent}weight_hh_l0": (gates, MEMORY // 2),
        f"{recurrent}bias_ih_l0": (gates,),
        f"{recurrent}bias_hh_l0": (gates,),
    }
    for name in POLICY_MODULES:
        weights = state[name]
        shapes = {key: tuple(value.shape) for key, value in weights.items()
                  if key.startswith(recurrent) or (key.startswith(ENCODER) and key.endswith(".weight"))}
        if shapes != expected or not all(torch.isfinite(value).all() for value in weights.values()):
            raise ValueError(f"La red recurrente {width}×512×2 con LSTM 128 es incompatible: {path} ({name})")
    step, = state["global_step"].values()
    step = int(step.item())
    if step < 0 or (step > 0 and not state["Optimizer:value_optimizer"]["state"]):
        raise ValueError(f"El paso o el estado del optimizador es inválido: {path}")
    return state, step


def load_config(stage, *, expected_behavior=BEHAVIOR, width=WIDTH):
    config = yaml.safe_load((stage / "config.yaml").read_text())
    (behavior, data), = config["behaviors"].items()
    if behavior != expected_behavior or data["trainer_type"] != "ppo":
        raise ValueError(f"Se esperaba PPO con {expected_behavior}: {stage}")
    settings = TrainerSettings.structure(data, TrainerSettings)
    net = settings.network_settings
    if (net.normalize or (net.hidden_units, net.num_layers) != (HIDDEN, 2)
            or net.memory is None or (net.memory.memory_size, net.memory.sequence_length) != (MEMORY, SEQUENCE)
            or settings.hyperparameters.shared_critic):
        raise ValueError(f"Se esperaba 2×512 con LSTM 128 y críticos independientes: {stage}")
    if settings.hyperparameters.learning_rate <= 0 or settings.checkpoint_interval > 1_000_000:
        raise ValueError(f"Se requiere una tasa de aprendizaje inicial positiva y checkpoints periódicos: {stage}")
    return behavior, width, settings, config


def compare_initial_policies(original, expanded, *, base_width=BASE_WIDTH, width=WIDTH):
    generator = torch.Generator().manual_seed(SEED + 1)
    batches = 4
    actor_memory = torch.randn(1, batches, MEMORY, generator=generator) * 0.2
    critic_memory = torch.randn(1, batches, MEMORY, generator=generator) * 0.2

    def predictions(pair, obs, masks, length):
        policy, optimizer = pair
        encoding, actor_next = policy.actor.network_body([obs], memories=actor_memory, sequence_length=length)
        distributions = policy.actor.action_model._get_dists(encoding, masks).discrete
        values, critic_next = optimizer.critic.critic_pass([obs], memories=critic_memory, sequence_length=length)
        return (torch.cat([part.logits for part in distributions], dim=1),
                torch.cat([part.probs for part in distributions], dim=1),
                torch.stack([values[key] for key in sorted(values)]), actor_next, critic_next)

    labels = ("logits", "probabilities", "value", "actor_next_memory", "critic_next_memory")
    differences = {}
    with torch.no_grad():
        for length in (1, SEQUENCE):
            count = batches * length
            obs = torch.rand(count, base_width, generator=generator) * 2 - 1
            extra = torch.rand(count, width - base_width, generator=generator) * 2 - 1
            extra[::2].zero_()
            masks = torch.ones(count, sum(BRANCHES))
            masks[::4, 0] = 0
            masks[1::4, 4] = 0
            before = predictions(original, obs, masks, length)
            after = predictions(expanded, torch.cat((obs, extra), dim=1), masks, length)
            for label, expected, actual in zip(labels, before, after):
                torch.testing.assert_close(expected, actual, rtol=1e-5, atol=5e-6,
                                           msg=f"Equivalencia recurrente ({length} pasos): {label}")
                differences.setdefault(str(length), {})[f"max_abs_{label}"] = float((expected - actual).abs().max())
    return dict(batch_size=batches, sequences=[1, SEQUENCE], nonzero_actor_and_critic_memory=True,
                half_nonzero_new_columns=True, tested_action_masks=True, differences=differences)


def check_object_history_gradients(expanded):
    policy, optimizer = expanded
    actor, critic = policy.actor, optimizer.critic
    actor_input = dict(actor.named_parameters())[f"{ENCODER}0.weight"]
    critic_input = dict(critic.named_parameters())[f"{ENCODER}0.weight"]
    generator = torch.Generator().manual_seed(SEED + 2)
    batches = 4
    base = torch.rand(batches, SEQUENCE, BASE_WIDTH, generator=generator) * 2 - 1
    props = torch.zeros(batches, SEQUENCE, 3, 13)
    history = props[:, -9:-1]
    history[..., 0] = 1
    history[..., 1:7] = torch.rand(history[..., 1:7].shape, generator=generator) * 2 - 1
    for offset in (7, 10):
        choices = torch.randint(3, history.shape[:-1], generator=generator)
        history[..., offset:offset + 3] = torch.nn.functional.one_hot(choices, num_classes=3)

    memory = torch.zeros(1, batches, MEMORY)
    labels = torch.arange(batches) % BRANCHES[0]
    masks = torch.ones(batches * SEQUENCE, sum(BRANCHES))
    results = {}
    for sample, objects in (("history_only", props), ("absent_control", torch.zeros_like(props))):
        obs = torch.cat((base, objects.flatten(2)), dim=2).flatten(0, 1)
        encoding, _ = actor.network_body([obs], memories=memory, sequence_length=SEQUENCE)
        logits = actor.action_model._get_dists(encoding, masks).discrete[0].logits
        actor_loss = torch.nn.functional.cross_entropy(logits[SEQUENCE - 1::SEQUENCE], labels)
        values, _ = critic.critic_pass([obs], memories=memory, sequence_length=SEQUENCE)
        critic_loss = (values["extrinsic"][SEQUENCE - 1::SEQUENCE] - 1.0).square().mean()
        gradients = torch.autograd.grad(actor_loss + critic_loss, (actor_input, critic_input))
        columns = [gradient[:, BASE_WIDTH:] for gradient in gradients]
        counts = [int(torch.count_nonzero(gradient.abs().amax(dim=0))) for gradient in columns]
        expected = WIDTH - BASE_WIDTH if sample == "history_only" else 0
        if counts != [expected, expected] or not all(torch.isfinite(gradient).all() for gradient in columns):
            raise ValueError(f"Gradiente de objetos inesperado en actor o crítico: {sample} {counts}")
        results[sample] = {
            name: dict(nonzero_columns=count, l2_norm=float(gradient.norm()))
            for name, count, gradient in zip(("actor", "critic"), counts, columns)
        }
    return results


def check_onnx(path, width):
    model = onnx.load(path)
    onnx.checker.check_model(model)
    inputs = {port.name: port.type.tensor_type.shape.dim for port in model.graph.input}
    outputs = {port.name: port.type.tensor_type.shape.dim for port in model.graph.output}
    expected_inputs = {"obs_0": (width,), "action_masks": (sum(BRANCHES),), "recurrent_in": (1, MEMORY)}
    expected_outputs = {"discrete_actions": (len(BRANCHES),),
                        "deterministic_discrete_actions": (len(BRANCHES),),
                        "recurrent_out": (1, MEMORY)}
    for ports, expected in ((inputs, expected_inputs), (outputs, expected_outputs)):
        for name, shape in expected.items():
            if name not in ports or tuple(dim.dim_value for dim in ports[name][1:]) != shape:
                raise ValueError(f"El ONNX exportado tiene una forma incorrecta para {name}: {path}")
    if "memory_size" not in outputs or "version_number" not in outputs:
        raise ValueError(f"Faltan los metadatos de ML-Agents en el ONNX recurrente: {path}")


def bootstrap(teacher, stage):
    register_trainer_plugins()
    base, base_step = read_checkpoint(teacher, BASE_WIDTH)
    if base_step != BASE_STEP:
        raise ValueError(f"El checkpoint de origen tiene {base_step:,} decisiones y se esperaban {BASE_STEP:,}.")
    behavior, width, settings, _ = load_config(stage)
    folder = stage / "run" / behavior
    if (stage / "inicio.pt").exists() or (folder / "checkpoint.pt").exists():
        raise FileExistsError(f"El experimento ya tiene pesos preparados: {stage}")
    original = make_policy(BASE_WIDTH, settings, base)
    expanded = make_policy(width, settings, base)
    equivalence = compare_initial_policies(original, expanded)
    object_gradients = check_object_history_gradients(expanded)
    with tempfile.TemporaryDirectory(prefix=".transferencia-", dir=stage) as scratch:
        saver = TorchModelSaver(settings, scratch)
        for module in expanded:
            saver.register(module)
        model_path, (checkpoint_path,) = saver.save_checkpoint(behavior, 0)
        model, checkpoint = Path(model_path), Path(checkpoint_path)
        check_onnx(model, width)
        initial, step = read_checkpoint(checkpoint, width)
        if step != 0 or initial["Optimizer:value_optimizer"]["state"]:
            raise ValueError("El checkpoint inicial debe tener cero decisiones nuevas y Adam sin historial.")
        folder.mkdir(parents=True, exist_ok=True)
        copy_atomic(checkpoint, folder / checkpoint.name)
        copy_atomic(model, folder / model.name)
        copy_atomic(checkpoint, folder / "checkpoint.pt")
        copy_atomic(checkpoint, stage / "inicio.pt")
        archive_milestone(stage, 0, 0, checkpoint, model, base_step=base_step)
    write_json(stage / "transferencia.json",
               dict(base=str(teacher), base_step=base_step, behavior=behavior, observations=width,
                    new_zero_input_columns=width - BASE_WIDTH, actor_and_critic=True, lstm_hidden=MEMORY // 2,
                    memory_size=MEMORY, sequence_length=SEQUENCE, optimizer="fresh",
                    initial_learning_rate=settings.hyperparameters.learning_rate,
                    learning_rate_schedule=settings.hyperparameters.learning_rate_schedule.value,
                    schedule_decisions=settings.max_steps, actions=list(BRANCHES), equivalence=equivalence,
                    object_history_gradients=object_gradients))
    print(json.dumps(equivalence), flush=True)


def main():
    torch.set_num_interop_threads(1)
    if torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1:
        raise RuntimeError("PyTorch no pudo fijar un solo hilo de ejecución.")
    command, *args = sys.argv[1:]
    if command == "bootstrap":
        bootstrap(*(Path(value).resolve() for value in args))
    elif command == "inspect":
        _, step = read_checkpoint(Path(args[0]), int(args[1]))
        print(step)
    elif command == "train" and args[2] == "--target":
        train(Path(args[0]).resolve(), Path(args[1]).resolve(), int(args[3]), args[4:],
              load_stage=load_config, inspect_checkpoint=read_checkpoint, check_model=check_onnx, base_step=BASE_STEP)
    else:
        raise ValueError("Usa bootstrap TEACHER STAGE, inspect CHECKPOINT WIDTH o train STAGE ATTEMPT --target N CONFIG.")


if __name__ == "__main__":
    main()
