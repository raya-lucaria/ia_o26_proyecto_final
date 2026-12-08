"""Initialize and train the matched dense V4/V5 policies on two native Unity workers."""

from functools import partial
import json
import os
from pathlib import Path
from queue import Empty
import shutil
from statistics import mean
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import onnx
import yaml

# ML-Agents initializes native PyTorch's intra-op pool at import time. Its CPU
# heuristic chooses half the reported cores, and this pool cannot be resized later.
with patch.object(os, "cpu_count", return_value=2):
    from mlagents.torch_utils import torch

from mlagents.plugins.trainer_type import register_trainer_plugins
from mlagents.trainers import learn
from mlagents.trainers.model_saver.torch_model_saver import TorchModelSaver
from mlagents.trainers.policy.torch_policy import TorchPolicy
from mlagents.trainers.ppo.optimizer_torch import TorchPPOOptimizer
from mlagents.trainers.settings import TrainerSettings
from mlagents.trainers.subprocess_env_manager import EnvironmentCommand, SubprocessEnvManager
from mlagents.trainers.torch_entities.networks import SimpleActor
from mlagents.trainers.trainer_controller import TrainerController
from mlagents_envs import env_utils
from mlagents_envs.base_env import ActionSpec, BehaviorSpec, DimensionProperty, ObservationSpec, ObservationType
from mlagents_envs.exception import UnityTimeOutException
from mlagents_envs.rpc_communicator import RpcCommunicator


TEACHER_STEP = 18_860_266
WIDTHS = {"GangFightFighterV4": 526, "GangFightFighterV5": 565}
BRANCHES = (3, 3, 2, 2, 2, 2, 2, 2)
MAPS = ("plataforma", "cenote")
ENCODER = "network_body._body_endoder.seq_layers."
FIRST_WEIGHT = f"{ENCODER}0.weight"
POLICY_MODULES = ("Policy", "Optimizer:critic")
NATIVE_FACTORY = learn.create_environment_factory
MILLION = 1_000_000
SEED = 41


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    os.replace(temporary, path)


def read_checkpoint(path, width):
    state = torch.load(path, map_location="cpu", weights_only=True)
    policy = state["Policy"]
    branches = tuple(int(value) for value in policy["discrete_act_size_vector"].flatten().tolist())
    if branches != BRANCHES or int(policy["memory_size_vector"].item()) != 0:
        raise ValueError(f"El contrato de acciones o memoria es incompatible: {path}")
    for name in POLICY_MODULES:
        weights = state[name]
        actual = {key: tuple(value.shape) for key, value in weights.items()
                  if key.startswith(ENCODER) and key.endswith(".weight")}
        expected = {f"{ENCODER}{i}.weight": (512, width if i == 0 else 512) for i in (0, 2, 4)}
        if actual != expected or not all(torch.isfinite(value).all() for value in weights.values()):
            raise ValueError(f"El contrato denso {width}×512×3 o los pesos son inválidos: {path} ({name})")
    step, = state["global_step"].values()
    step = int(step.item())
    if step < 0 or (step > 0 and not state["Optimizer:value_optimizer"]["state"]):
        raise ValueError(f"El paso o el estado del optimizador es inválido: {path}")
    return state, step


def load_config(stage):
    config = yaml.safe_load((stage / "config.yaml").read_text())
    (behavior, data), = config["behaviors"].items()
    width = WIDTHS[behavior]
    settings = TrainerSettings.structure(data, TrainerSettings)
    net = settings.network_settings
    if net.memory is not None or net.normalize or net.hidden_units != 512 or net.num_layers != 3:
        raise ValueError(f"Se esperaba una red densa 3×512 sin normalizador: {stage}")
    return behavior, width, settings, config


def make_policy(width, settings, base):
    torch.manual_seed(SEED)
    spec = BehaviorSpec([ObservationSpec((width,), (DimensionProperty.NONE,), ObservationType.DEFAULT, "VectorSensor")],
                        ActionSpec.create_discrete(BRANCHES))
    policy = TorchPolicy(SEED, spec, settings.network_settings, SimpleActor,
                         dict(conditional_sigma=False, tanh_squash=False))
    optimizer = TorchPPOOptimizer(policy, settings)
    modules = {**policy.get_modules(), **optimizer.get_modules()}
    for name in POLICY_MODULES:
        weights = dict(base[name])
        if width > WIDTHS["GangFightFighterV4"]:
            original = weights[FIRST_WEIGHT]
            weights[FIRST_WEIGHT] = torch.nn.functional.pad(original, (0, width - original.shape[1]))
        modules[name].load_state_dict(weights, strict=True)
    if policy.get_current_step() != 0 or optimizer.optimizer.state:
        raise ValueError("Se esperaba un contador en cero y un optimizador sin historial.")
    return policy, optimizer


def compare_initial_policies(control, candidate):
    generator = torch.Generator().manual_seed(SEED + 1)
    count = 128
    observations = torch.rand(count, WIDTHS["GangFightFighterV4"], generator=generator) * 2 - 1
    extra = torch.rand(count, WIDTHS["GangFightFighterV5"] - observations.shape[1], generator=generator) * 2 - 1
    observations[0].zero_()
    extra[::2].zero_()
    expanded = torch.cat((observations, extra), dim=1)
    masks = torch.ones(count, sum(BRANCHES))
    # Test both unrestricted and masked action distributions.
    masks[::4, 0] = 0
    masks[1::4, 4] = 0

    def predictions(pair, obs):
        policy, optimizer = pair
        encoding, _ = policy.actor.network_body([obs])
        action_dist = policy.actor.action_model._get_dists(encoding, masks).discrete
        values, _ = optimizer.get_modules()["Optimizer:critic"].critic_pass([obs])
        return (torch.cat([part.logits for part in action_dist], dim=1),
                torch.cat([part.probs for part in action_dist], dim=1),
                torch.stack([values[key] for key in sorted(values)]))

    with torch.no_grad():
        left = predictions(control, observations)
        right = predictions(candidate, expanded)
    differences = {}
    for label, expected, actual in zip(("logits", "probabilities", "value"), left, right):
        torch.testing.assert_close(expected, actual, rtol=1e-5, atol=2e-6, msg=f"Equivalencia inicial: {label}")
        differences[f"max_abs_{label}"] = float((expected - actual).abs().max())
    return dict(samples=count, half_nonzero_new_columns=True, **differences)


def check_onnx(path, width):
    model = onnx.load(path)
    onnx.checker.check_model(model)
    vector, = [spec for spec in model.graph.input if spec.name == "obs_0"]
    if vector.type.tensor_type.shape.dim[1].dim_value != width:
        raise ValueError(f"El tamaño de observación del ONNX no coincide: {path}")


def copy_atomic(source, destination):
    temporary = destination.with_name(f".{destination.name}.tmp")
    shutil.copyfile(source, temporary)
    os.replace(temporary, destination)


def archive_milestone(stage, number, step, weights, onnx_model, *, base_step=TEACHER_STEP,
                      origin_step=0):
    directory = stage / "hitos"
    directory.mkdir(exist_ok=True)
    prefix = f"{number:02d}M-{step}"
    checkpoint_name = f"{prefix}.pt"
    onnx_name = f"{prefix}.onnx"
    copy_atomic(weights, directory / checkpoint_name)
    copy_atomic(onnx_model, directory / onnx_name)
    write_json(directory / f"{number:02d}M.json",
               dict(objective=number * MILLION, decisions=step, additional=step-origin_step, base_step=base_step,
                    origin_step=origin_step, checkpoint=checkpoint_name, onnx=onnx_name))


def bootstrap(teacher, control_stage, candidate_stage):
    register_trainer_plugins()
    base, teacher_step = read_checkpoint(teacher, WIDTHS["GangFightFighterV4"])
    if teacher_step != TEACHER_STEP:
        raise ValueError(f"El checkpoint de origen tiene {teacher_step} pasos; se esperaban {TEACHER_STEP}.")
    stages = (control_stage, candidate_stage)
    specs = tuple(load_config(stage) for stage in stages)
    if tuple(spec[0] for spec in specs) != tuple(WIDTHS):
        raise ValueError("Se esperaba V4 como control y V5 como candidata.")
    control_config, candidate_config = (dict(spec[3]) for spec in specs)
    candidate_config["behaviors"] = {specs[0][0]: candidate_config["behaviors"][specs[1][0]]}
    if control_config != candidate_config:
        raise ValueError("Los ajustes de ambas ramas deben ser iguales.")
    pairs = tuple(make_policy(width, settings, base) for _, width, settings, _ in specs)
    equivalence = compare_initial_policies(*pairs)
    for stage, (behavior, width, settings, _), (policy, optimizer) in zip(stages, specs, pairs):
        folder = stage / "run" / behavior
        if (stage / "inicio.pt").exists() or (folder / "checkpoint.pt").exists():
            raise FileExistsError(f"La rama ya tiene pesos preparados: {stage}")
        saver = TorchModelSaver(settings, str(folder))
        saver.register(policy)
        saver.register(optimizer)
        path, (checkpoint,) = saver.save_checkpoint(behavior, 0)
        check_onnx(Path(path), width)
        _, step = read_checkpoint(Path(checkpoint), width)
        if step != 0:
            raise ValueError(f"El contador del checkpoint inicial no está en cero: {checkpoint}")
        copy_atomic(Path(checkpoint), stage / "inicio.pt")
        archive_milestone(stage, 0, 0, Path(checkpoint), Path(path))
        write_json(stage / "transferencia.json",
                   dict(base=str(teacher), base_step=teacher_step, behavior=behavior, observations=width,
                        new_zero_input_columns=width - WIDTHS["GangFightFighterV4"], optimizer="fresh",
                        actions=list(BRANCHES), equivalence=equivalence))
    print(json.dumps(equivalence), flush=True)


def launch_grouped_unity(file_name, args):
    binary = env_utils.validate_environment_path(file_name)
    if not binary:
        raise ValueError(f"No se encontró el jugador nativo: {file_name}")
    # Keep the trainer, workers and native simulations in the same signal group.
    return subprocess.Popen([binary, *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def pause_aware_poll(pause_clock):
    def active_time():
        return time.monotonic() - read_json(pause_clock)["paused_seconds"]

    def poll(self, poll_callback=None):
        connection = self.unity_to_external.parent_conn
        deadline = active_time() + self.timeout_wait
        interval = max(.1, self.timeout_wait / 10)
        while True:
            remaining = deadline - active_time()
            if connection.poll(max(0, min(remaining, interval))):
                return
            if remaining <= 0:
                raise UnityTimeOutException("Unity no respondió dentro del plazo de ejecución activa.")
            if poll_callback:
                poll_callback()

    return poll


def paired_factory(attempt, env_path, no_graphics, no_graphics_monitor, seed, num_areas,
                   timeout_wait, start_port, env_args, log_folder):
    common = list(env_args or [])
    if any(flag in common for flag in ("--gf-stage", "--gf-seed", "-logFile", "-logfile", "--gf-duel-log")):
        raise ValueError("El trabajador fija el mapa, la semilla de simulación y el log por proceso.")
    duel = "--gf-duel-reward" in common

    def map_args(worker, map_name):
        args = [*common, "--gf-stage", map_name, "--gf-seed", str(seed + worker)]
        if duel:
            args.extend(("--gf-duel-log", str(attempt / f"duelos-{map_name}.jsonl")))
        return args

    factories = [
        NATIVE_FACTORY(env_path, no_graphics, no_graphics_monitor, seed, num_areas, timeout_wait,
                       start_port, map_args(worker, map_name),
                       str(attempt))
        for worker, map_name in enumerate(MAPS)
    ]

    def create(worker_id, side_channels):
        env_utils.launch_executable = launch_grouped_unity
        RpcCommunicator.poll_for_timeout = pause_aware_poll(attempt / "reloj-pausa.json")
        write_json(attempt / f"simulador-{worker_id}.json",
                   dict(worker=worker_id, stage=MAPS[worker_id], seed=seed + worker_id,
                        log=str(attempt / f"Player-{worker_id}.log")))
        return factories[worker_id](worker_id, side_channels)

    return create


def paired_step(self):
    # Consume an equal number of environment steps per map, in stable worker order.
    if len(self.env_workers) != len(MAPS):
        raise RuntimeError("La comparación requiere un simulador por mapa.")
    self._queue_steps()
    responses = {}
    while len(responses) < len(MAPS):
        try:
            step = self.step_queue.get(timeout=1)
        except Empty:
            failed = [worker.worker_id for worker in self.env_workers if not worker.process.is_alive()]
            if failed:
                raise RuntimeError(f"Se cerró el proceso de simulación: {failed}.")
            continue
        if step.cmd == EnvironmentCommand.ENV_EXITED:
            self._restart_failed_workers(step)
            raise RuntimeError(f"Se interrumpió el simulador {step.worker_id}.")
        if step.cmd != EnvironmentCommand.STEP or step.worker_id in responses:
            raise RuntimeError(f"Respuesta de Unity fuera de secuencia: {step.cmd} / {step.worker_id}.")
        responses[step.worker_id] = step
        self.env_workers[step.worker_id].waiting = False
    return self._postprocess_steps([responses[index] for index in range(len(MAPS))])


def atomic_checkpoint(self, behavior, step):
    folder = Path(self.model_path)
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{behavior}-{step}"
    with tempfile.TemporaryDirectory(prefix=".saving-", dir=folder) as scratch_path:
        scratch = Path(scratch_path)
        weights = scratch / f"{stem}.pt"
        model = scratch / f"{stem}.onnx"
        torch.save({name: module.state_dict() for name, module in self.modules.items()}, weights)
        self.export(str(scratch / stem), behavior)
        latest = scratch / "checkpoint.pt"
        shutil.copyfile(weights, latest)
        for path in (weights, model, latest):
            os.replace(path, folder / path.name)
    write_json(folder.parent.parent / "checkpoint-actual.json",
               dict(decisions=step, weights=str(folder / "checkpoint.pt"), onnx=str(folder / model.name)))
    return str(folder / model.name), [str(folder / weights.name)]


def diagnostic(stage, attempt, behavior, step, started_at, *, origin_step=0):
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

    stats = dict(
        wins="GangFight/LearnerWin",
        timeouts="GangFight/Timeout",
        round_seconds="GangFight/RoundSeconds",
        reward="Environment/Cumulative Reward",
    )
    end = origin_step + 2 * MILLION
    beginning = end - 100_000
    windows = {name: {} for name in stats}
    try:
        events = EventAccumulator(str(stage / "run" / behavior), size_guidance={"scalars": 0})
        events.Reload()
        scalar_tags = set(events.Tags()["scalars"])
        for name, tag in stats.items():
            if tag in scalar_tags:
                for event in events.Scalars(tag):
                    if beginning < event.step <= end:
                        windows[name][event.step] = event.value
        error = None
    except (OSError, ValueError, KeyError) as exception:
        error = str(exception)
    paused = read_json(attempt / "reloj-pausa.json")["paused_seconds"]
    write_json(stage / "diagnostico-02M.json",
               dict(decisions=step, window_decisions_exclusive=beginning, window_decisions_inclusive=end,
                    active_attempt_seconds=round(time.monotonic() - started_at - paused, 1),
                    metrics={name: dict(mean=mean(window.values()) if window else None,
                                        reporting_intervals=len(window), source=stats[name])
                             for name, window in windows.items()},
                    error=error))


def train(stage, attempt, target, cli_args, *, load_stage=load_config,
          inspect_checkpoint=read_checkpoint, check_model=check_onnx, base_step=TEACHER_STEP,
          archive_cutoff=False, origin_step=0):
    register_trainer_plugins()
    behavior, width, settings, _ = load_stage(stage)
    if not 0 <= origin_step < target < settings.max_steps:
        raise ValueError("El objetivo debe ser positivo y quedar dentro del horizonte PPO.")
    if "--resume" not in cli_args:
        raise ValueError("Se requiere --resume para cargar el checkpoint preparado.")
    folder = stage / "run" / behavior
    checkpoint = folder / "checkpoint.pt"
    _, start = inspect_checkpoint(checkpoint, width)
    if start < origin_step or start > target + 16384:
        raise ValueError(f"El checkpoint {start} supera el objetivo declarado {target}.")
    pending = [number for number in range(1, (target - origin_step) // MILLION + 1)
               if not (stage / "hitos" / f"{number:02d}M.json").exists()]
    reason = "interrupted"
    original_advance = TrainerController.advance
    last_report = 0.0
    started_at = time.monotonic()

    def progress(step):
        write_json(attempt / "progreso.json",
                   dict(initial_attempt=start, decisions=step, additional=step-origin_step, target=target,
                        target_additional=target-origin_step, origin_step=origin_step,
                        base_step=base_step, attempt_seconds=time.monotonic() - started_at, pid=os.getpid()))

    def advance(controller, env_manager):
        nonlocal reason, last_report
        if (attempt / "parar").exists():
            reason = "stopped"
            raise KeyboardInterrupt
        trainer = controller.trainers.get(behavior)
        result = 0 if trainer and trainer.get_step >= target else original_advance(controller, env_manager)
        if set(controller.trainers) != {behavior}:
            raise RuntimeError(f"Contrato de Unity inesperado: {tuple(controller.trainers)}; se esperaba {behavior}.")
        trainer = controller.trainers[behavior]
        spec = trainer.policy.behavior_spec
        if ([obs.shape for obs in spec.observation_specs] != [(width,)]
                or tuple(spec.action_spec.discrete_branches) != BRANCHES or spec.action_spec.continuous_size):
            raise RuntimeError(f"Unity envió observaciones o acciones incompatibles con {behavior}: {spec}.")
        step = int(trainer.get_step)
        while pending and step >= origin_step + pending[0] * MILLION:
            number = pending.pop(0)
            saved = trainer._checkpoint()
            model = Path(saved.file_path)
            check_model(model, width)
            archive_milestone(stage, number, step, Path(saved.auxillary_file_paths[0]), model,
                              base_step=base_step, origin_step=origin_step)
            if number == 2:
                diagnostic(stage, attempt, behavior, step, started_at, origin_step=origin_step)
            print(f"Hito +{number}M: {step-origin_step:,} decisiones nuevas, paso {step:,}.", flush=True)
        if time.monotonic() - last_report >= 5:
            progress(step)
            last_report = time.monotonic()
        if step >= target:
            reason = "target"
            raise KeyboardInterrupt
        return result

    progress(start)
    TrainerController.advance = advance
    learn.create_environment_factory = partial(paired_factory, attempt)
    SubprocessEnvManager._step = paired_step
    TorchModelSaver.save_checkpoint = atomic_checkpoint
    sys.argv = [sys.argv[0], *cli_args]
    learn.main()
    _, durable = inspect_checkpoint(checkpoint, width)
    if reason == "target":
        if durable < target or pending:
            raise RuntimeError("La etapa terminó sin completar el presupuesto o guardar todos los hitos.")
        model = folder.parent / f"{behavior}.onnx"
        check_model(model, width)
        if archive_cutoff and target % MILLION != 0:
            cuts = stage / "cortes"
            cuts.mkdir(exist_ok=True)
            copy_atomic(checkpoint, cuts / f"{target}.pt")
            copy_atomic(model, cuts / f"{target}.onnx")
            write_json(cuts / f"{target}.json", {"objective": target, "decisions": durable})
    progress(durable)
    write_json(attempt / "salida.json", dict(reason=reason, checkpoint_decisions=durable))
    if reason not in ("target", "stopped"):
        raise RuntimeError(f"ML-Agents se cerró antes de tiempo: {durable:,}/{target:,}.")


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
        train(Path(args[0]).resolve(), Path(args[1]).resolve(), int(args[3]), args[4:])
    else:
        raise ValueError("Usa bootstrap, inspect o train STAGE ATTEMPT --target N CONFIG [argumentos de ML-Agents].")


if __name__ == "__main__":
    main()
