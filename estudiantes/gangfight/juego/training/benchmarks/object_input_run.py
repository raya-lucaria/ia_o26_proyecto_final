"""Prepare, start, resume, and inspect the paired native GangFight experiment."""

import argparse
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import traceback

import yaml

PROJECT = Path(__file__).resolve().parents[2]
WORKER_NAME = "object_input_worker.py"
SUPERVISOR_NAME = "object_input_run.py"
SOURCE = Path("results/overnight-2026-11-30-10m-10m/nn")
BASE_STEP = 18_860_266
INTERMEDIATE_STEP = 16_860_129
PHASES = ("nn-v4", "nn-v5")
SIMULATORS = 2
ARENAS = 4
PAUSE_CPU, RESUME_CPU, SAMPLE_SECONDS = 85, 70, .25
TRAIN_SEED, PLACEMENT_SEED = 41, 61041
OPPONENTS = (f"model:NN{BASE_STEP}", f"model:NN{INTERMEDIATE_STEP}")
THREAD_LIMITS = {key: "1" for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                                      "VECLIB_MAXIMUM_THREADS")}
ENV = dict(os.environ, **THREAD_LIMITS, PYTHONUNBUFFERED="1")


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    os.replace(temporary, path)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def policy_path(project, relative):
    assets = project / "Assets/GangFight"
    resource = assets / "Resources/Policies" / relative
    archived = assets / "Editor/ArchivedPolicies" / relative
    return archived if not resource.is_file() and archived.is_file() else resource


def prepare(output, player, total, project_snapshot, arenas):
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise RuntimeError("El entrenamiento requiere Python nativo macOS ARM64.")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    base = PROJECT / SOURCE
    teacher = base / "run/GangFightFighterV4/checkpoint.pt"
    teacher_onnx = base / "run/GangFightFighterV4.onnx"
    intermediate = base / f"hitos/08M-{INTERMEDIATE_STEP}.onnx"
    executable = player / "Contents/MacOS/GangFight"
    data = player / "Contents/Resources/Data"
    binary_files = [executable, data / "Managed/Assembly-CSharp.dll", data / "resources.assets"]
    if not os.access(executable, os.X_OK):
        raise RuntimeError(f"Falta el ejecutable nativo: {executable}")
    integrity = {str(path): sha256(path) for path in [*binary_files, teacher, teacher_onnx, intermediate]}
    with tempfile.TemporaryDirectory(prefix=".objetos-prepare-", dir=output.parent) as temporary:
        scratch = Path(temporary) / "plan"
        runtime = scratch / "runtime"
        runtime.mkdir(parents=True)
        for filename in (SUPERVISOR_NAME, WORKER_NAME):
            shutil.copyfile(Path(__file__).with_name(filename), runtime / filename)
        revision = (player.parent / "revision.txt").read_text().strip()
        shutil.copyfile(player.parent / "unity.diff", scratch / "unity.diff")
        for phase, version in zip(PHASES, (4, 5)):
            cfg = yaml.safe_load((base / "config.yaml").read_text())
            settings = cfg["behaviors"]["GangFightFighterV4"]
            cfg["behaviors"] = {f"GangFightFighterV{version}": settings}
            settings.update(max_steps=total + settings["hyperparameters"]["buffer_size"], checkpoint_interval=250_000,
                            keep_checkpoints=8)
            stage = scratch / phase
            stage.mkdir()
            (stage / "config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
        subprocess.run([sys.executable, str(runtime / WORKER_NAME), "bootstrap", str(teacher),
                        *(str(scratch / phase) for phase in PHASES)], cwd=PROJECT, env=ENV, check=True)
        evaluation = scratch / "evaluation/plan.json"
        if total == 10_000_000:
            subprocess.run([sys.executable, str(PROJECT / "training/evaluation/object_input.py"),
                            "freeze", "--output", str(evaluation)], cwd=PROJECT, env=ENV, check=True)
        for path in [*runtime.iterdir(), scratch / "unity.diff",
                     evaluation,
                     *(scratch / phase / name for phase in PHASES for name in ("config.yaml", "inicio.pt"))]:
            if path.is_file():
                integrity[str(path.relative_to(scratch))] = sha256(path)
        write_json(scratch / "plan.json", dict(
            project=str(PROJECT), project_snapshot=str(project_snapshot), player=str(player),
            game_commit=revision, integrity=integrity, source_checkpoint=str(teacher),
            source_checkpoint_step=BASE_STEP, phases=list(PHASES), training_seed=TRAIN_SEED,
            placement_seed=PLACEMENT_SEED, opponents=list(OPPONENTS), maps=["plataforma", "cenote"],
            decisions_per_phase=total, simulators=SIMULATORS, arenas_per_simulator=arenas, pytorch_threads=1,
            evaluation="evaluation/plan.json", checkpoint_interval=1_000_000, cpu_pause_percent=PAUSE_CPU,
            cpu_resume_percent=RESUME_CPU, checkpoint_counts_additional=True,
        ))
        write_json(scratch / "estado.json", dict(
            sequence="preparada", active=None, supervisor_pid=None, process_group=None, pids=[], error=None,
            stages={phase: dict(status="pendiente", source_checkpoint=BASE_STEP, initial=0, target=total,
                                checkpoint=0, simulators=SIMULATORS) for phase in PHASES},
        ))
        scratch.rename(output)
    print(f"Plan preparado en {output}", flush=True)


class HostResources:
    """Read total CPU load as a percentage across all macOS logical processors."""

    def __init__(self):
        self.lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        self.lib.mach_host_self.restype = ctypes.c_uint
        self.lib.host_processor_info.argtypes = (ctypes.c_uint, ctypes.c_int, ctypes.POINTER(ctypes.c_uint),
                                                  ctypes.POINTER(ctypes.POINTER(ctypes.c_int)),
                                                  ctypes.POINTER(ctypes.c_uint))
        self.lib.vm_deallocate.argtypes = (ctypes.c_uint, ctypes.c_size_t, ctypes.c_size_t)
        self.host = self.lib.mach_host_self()
        self.task = ctypes.c_uint.in_dll(self.lib, "mach_task_self_").value
        self.previous = self.ticks()

    def ticks(self):
        processors = ctypes.c_uint()
        count = ctypes.c_uint()
        values = ctypes.POINTER(ctypes.c_int)()
        result = self.lib.host_processor_info(self.host, 2, ctypes.byref(processors),
                                              ctypes.byref(values), ctypes.byref(count))
        if result:
            raise RuntimeError(f"Error del contador de CPU de macOS: {result}")
        try:
            if not processors.value or count.value != processors.value * 4:
                raise RuntimeError("El contador de CPU no devolvió los cuatro estados por núcleo.")
            return tuple(sum(values[index] & 0xFFFFFFFF for index in range(kind, count.value, 4))
                         for kind in range(4))
        finally:
            address = ctypes.cast(values, ctypes.c_void_p).value
            self.lib.vm_deallocate(self.task, address, count.value * ctypes.sizeof(ctypes.c_int))

    def cpu(self):
        try:
            current = self.ticks()
        except RuntimeError:
            return None
        elapsed = tuple((tick - old) % (2 ** 32) for tick, old in zip(current, self.previous))
        self.previous = current
        total = sum(elapsed)
        return 100 * (1 - elapsed[2] / total) if total else None

    @staticmethod
    def memory():
        try:
            return int(subprocess.check_output(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                                               text=True, timeout=.75))
        except (subprocess.SubprocessError, OSError, ValueError):
            return None

    @staticmethod
    def memory_available():
        try:
            output = subprocess.check_output(["/usr/bin/memory_pressure", "-Q"], text=True, timeout=.75)
        except (subprocess.SubprocessError, OSError):
            return None
        percent = re.search(r"memory free percentage:\s*(\d+)%", output)
        return int(percent.group(1)) if percent else None


def memory_ready(level, available, arenas):
    # Under a warning, start only the smaller paired workload and only with reclaimable headroom.
    return level == 1 or (level == 2 and arenas <= 2 and available is not None and available >= 30)


def signal_group(group, value):
    try:
        os.killpg(group, value)
        return True
    except ProcessLookupError:
        return False


def process_info(group):
    try:
        listing = subprocess.check_output(["/bin/ps", "-axo", "pid=,pgid=,rss=,comm="], text=True, timeout=1)
    except (subprocess.SubprocessError, OSError):
        return []
    members = []
    for line in listing.splitlines():
        parts = line.strip().split(maxsplit=3)
        if len(parts) == 4 and int(parts[1]) == group:
            members.append(dict(pid=int(parts[0]), rss_kib=int(parts[2]), binary=parts[3]))
    return members


def free_port_pair():
    for port in range(62680, 62720, SIMULATORS):
        with socket.socket() as first, socket.socket() as second:
            try:
                first.bind(("127.0.0.1", port))
                second.bind(("127.0.0.1", port + 1))
            except OSError:
                continue
            return port
    raise RuntimeError("No hay dos puertos consecutivos libres para los simuladores.")


def update_progress(output, phase, attempt, state):
    entry = state["stages"][phase]
    progress = attempt / "progreso.json"
    if progress.is_file():
        entry["progress"] = read_json(progress)
    durable = output / phase / "checkpoint-actual.json"
    if durable.is_file():
        entry["checkpoint"] = read_json(durable)["decisions"]
    diagnostic = output / phase / "diagnostico-02M.json"
    if diagnostic.is_file():
        entry["diagnostic_at_2m"] = str(diagnostic)
    write_json(output / "estado.json", state)


def watch(output, phase, attempt, child, resources, state, arenas):
    paused_at = stop_at = None
    paused_total = 0.
    pauses = 0
    peak = 0.
    pressure = available = None
    last_cpu = next_memory = next_report = time.monotonic()
    while child.poll() is None:
        time.sleep(SAMPLE_SECONDS)
        now = time.monotonic()
        cpu = resources.cpu()
        if cpu is not None:
            last_cpu = now
            peak = max(peak, cpu)
        if now >= next_memory:
            pressure = resources.memory()
            available = resources.memory_available() if pressure == 2 and arenas <= 2 else None
            next_memory = now + 1
        stop_requested = (output / "detener").exists()
        if stop_requested and stop_at is None:
            (attempt / "parar").touch()
            stop_at = now
        memory_ok = memory_ready(pressure, available, arenas)
        unsafe = (cpu is not None and cpu >= PAUSE_CPU) or now - last_cpu >= 1 or not memory_ok
        if paused_at is None and unsafe and not stop_requested:
            signal_group(child.pid, signal.SIGSTOP)
            paused_at = now
            pauses += 1
            next_report = now
        elif paused_at is not None and (stop_requested or (cpu is not None and cpu <= RESUME_CPU and memory_ok)):
            paused_total += time.monotonic() - paused_at
            write_json(attempt / "reloj-pausa.json", dict(paused_seconds=paused_total))
            signal_group(child.pid, signal.SIGCONT)
            paused_at = None
            next_report = now
        if now >= next_report:
            members = process_info(child.pid)
            state.update(paused=paused_at is not None, cpu_percent=round(cpu, 1) if cpu is not None else None,
                         cpu_peak_attempt_percent=round(peak, 1), pause_count=pauses,
                         paused_seconds=round(paused_total + (now - paused_at if paused_at is not None else 0), 1),
                         memory_pressure_level=pressure, memory_available_percent=available, pids=members,
                         combined_rss_mib=round(sum(proc["rss_kib"] for proc in members) / 1024, 1))
            update_progress(output, phase, attempt, state)
            with (output / "recursos.jsonl").open("a") as log:
                fields = ("paused", "cpu_percent", "memory_pressure_level", "memory_available_percent",
                          "combined_rss_mib", "pause_count")
                log.write(json.dumps(dict(time=time.time(), stage=phase, **{key: state[key] for key in fields})) + "\n")
            next_report = now + 5
        if stop_at is not None and now - stop_at >= 120:
            signal_group(child.pid, signal.SIGKILL)
    return child.wait(), stop_at is not None


def phase_command(output, phase, attempt, plan, port):
    stage = output / phase
    settings = plan.get("phase_settings", {}).get(phase, {})
    command = [
        "/usr/bin/nice", "-n", "8", sys.executable, str(output / "runtime" / plan.get("worker", WORKER_NAME)), "train",
        str(stage), str(attempt), "--target", str(settings.get("target", plan["decisions_per_phase"])), str(stage / "config.yaml"),
        "--env", plan["player"], "--run-id", "run", "--results-dir", str(stage), "--resume",
        "--num-envs", str(plan["simulators"]), "--seed", str(settings.get("seed", plan["training_seed"])), "--base-port", str(port),
        "--timeout-wait", "600", "--max-lifetime-restarts", "0", "--torch-device", "cpu", "--no-graphics",
        "--env-args", "-job-worker-count", "1", "--gf-mode", "ffa", "--gf-opponents", plan["opponents"][0],
        "--gf-opponent-pool", ",".join(plan["opponents"]), "--gf-brawl", "--gf-fan", "0",
        "--gf-timeout", "45", "--gf-throw-multiplier", str(plan.get("throw_multiplier", 1.2)),
        "--gf-arenas", str(plan["arenas_per_simulator"]),
        "--gf-observations", str(settings.get("observations", phase[-1])), "--gf-placement-seed",
        str(settings.get("placement_seed", plan["placement_seed"])),
    ]
    command.extend(settings.get("unity_args", []))
    return command


def run_phase(output, phase, plan, state, resources):
    state.update(active=phase, paused=False)
    entry = state["stages"][phase]
    entry["status"] = "esperando_recursos"
    write_json(output / "estado.json", state)
    good = 0
    arenas = plan["arenas_per_simulator"]
    next_report = 0.
    while good < 4:
        if (output / "detener").exists():
            return False
        time.sleep(SAMPLE_SECONDS)
        cpu = resources.cpu()
        pressure = resources.memory()
        available = resources.memory_available() if pressure == 2 and arenas <= 2 else None
        good = good + 1 if cpu is not None and cpu <= RESUME_CPU and memory_ready(pressure, available, arenas) else 0
        if time.monotonic() >= next_report:
            state.update(cpu_percent=round(cpu, 1) if cpu is not None else None,
                         memory_pressure_level=pressure, memory_available_percent=available)
            write_json(output / "estado.json", state)
            next_report = time.monotonic() + 5
    attempt = Path(tempfile.mkdtemp(prefix="intento-", dir=output / phase))
    write_json(attempt / "reloj-pausa.json", {"paused_seconds": 0})
    command = phase_command(output, phase, attempt, plan, free_port_pair())
    write_json(attempt / "comando.json", command)
    entry.update(status="ejecutando", attempt=str(attempt), log=str(attempt / "train.log"))
    entry.pop("progress", None)
    with (attempt / "train.log").open("w") as log:
        child = subprocess.Popen(command, cwd=plan["project"], env=ENV, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    state["process_group"] = child.pid
    write_json(output / "estado.json", state)
    code, stopped = watch(output, phase, attempt, child, resources, state, arenas)
    for _ in range(20):
        if not signal_group(child.pid, 0):
            break
        time.sleep(SAMPLE_SECONDS)
    else:
        signal_group(child.pid, signal.SIGKILL)
        raise RuntimeError(f"{phase} dejó procesos Unity abiertos. Revisa {entry['log']}")
    state.update(process_group=None, pids=[], paused=False)
    update_progress(output, phase, attempt, state)
    result = read_json(attempt / "salida.json") if (attempt / "salida.json").is_file() else {}
    if code == 0 and result.get("reason") == "target" and result["checkpoint_decisions"] >= entry["target"]:
        entry.update(status="completa", final=result["checkpoint_decisions"])
        write_json(output / "estado.json", state)
        return True
    if stopped:
        return False
    raise RuntimeError(f"{phase} cerró con código {code} antes de completar el objetivo. Revisa {entry['log']}")


def supervise(output, lock_fd):
    with os.fdopen(lock_fd, "a"):
        state = read_json(output / "estado.json")
        plan = read_json(output / "plan.json")
        if state.get("process_group") and signal_group(state["process_group"], 0):
            raise RuntimeError(f"El grupo anterior {state['process_group']} sigue activo.")
        selection = output / "solicitud.json"
        if selection.is_file():
            requested = read_json(selection)
            plan["phases"] = list(requested)
            for phase, target in requested.items():
                plan["phase_settings"][phase]["target"] = target
                entry = state["stages"][phase]
                if target > entry["target"]:
                    entry.update(target=target, status="pendiente")
        if all(state["stages"][phase]["status"] == "completa" for phase in plan["phases"]):
            return
        state.update(sequence="ejecutando", supervisor_pid=os.getpid(), error=None, process_group=None,
                     cpu_policy=dict(pause_percent=PAUSE_CPU, resume_percent=RESUME_CPU,
                                     sample_seconds=SAMPLE_SECONDS))
        write_json(output / "estado.json", state)
        caffeinate = None
        try:
            for file, expected in plan["integrity"].items():
                if sha256(output / file) != expected:
                    raise RuntimeError(f"El archivo del plan cambió: {file}")
            resources = HostResources()
            caffeinate = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())],
                                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL)
            state["caffeinate_pid"] = caffeinate.pid
            for phase in plan["phases"]:
                if state["stages"][phase]["status"] == "completa":
                    continue
                if not run_phase(output, phase, plan, state, resources):
                    state["stages"][phase]["status"] = "detenida"
                    state["sequence"] = "detenida"
                    break
            else:
                state["sequence"] = "completa"
                state["evaluation"] = {"status": "pendiente", "plan": str(output / plan["evaluation"])}
        except (Exception, KeyboardInterrupt) as error:
            state.update(sequence="fallida", error=str(error) or type(error).__name__)
            if state.get("active"):
                state["stages"][state["active"]]["status"] = "fallida"
            traceback.print_exc()
            raise
        finally:
            if state.get("process_group"):
                signal_group(state["process_group"], signal.SIGKILL)
            if caffeinate is not None and caffeinate.poll() is None:
                caffeinate.terminate()
                caffeinate.wait(timeout=5)
            state.update(active=None, process_group=None, pids=[], supervisor_pid=None, caffeinate_pid=None, paused=False)
            write_json(output / "estado.json", state)


def launch(output, selection=None):
    with (output / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (output / "detener").unlink(missing_ok=True)
        request = output / "solicitud.json"
        if selection is None:
            request.unlink(missing_ok=True)
        else:
            write_json(request, selection)
        with (output / "supervisor.log").open("a") as log:
            command = [sys.executable, str(output / "runtime" / SUPERVISOR_NAME), "supervise", str(output),
                       "--lock-fd", str(lock.fileno())]
            child = subprocess.Popen(command, env=ENV, stdin=subprocess.DEVNULL, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(lock.fileno(),))
    print(f"Supervisor {child.pid}. Estado: {output / 'estado.json'}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("prepare", "start", "status", "stop", "supervise"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--player", type=Path)
    cli.add_argument("--project-snapshot", type=Path)
    cli.add_argument("--decisions", type=int, default=10_000_000)
    cli.add_argument("--arenas", type=int, choices=(1, 2, 4), default=ARENAS)
    cli.add_argument("--lock-fd", type=int, help=argparse.SUPPRESS)
    args = cli.parse_args()
    output = args.output.resolve()
    state = output / "estado.json"
    if args.command == "prepare":
        if not args.player or not args.project_snapshot or args.decisions <= 0:
            cli.error("prepare requiere --player, --project-snapshot y un objetivo positivo.")
        prepare(output, args.player.resolve(), args.decisions, args.project_snapshot.resolve(), args.arenas)
    elif not state.is_file():
        cli.error(f"Falta preparar la corrida: {output}")
    elif args.command == "start":
        launch(output)
    elif args.command == "status":
        print(state.read_text(), end="")
    elif args.command == "stop":
        (output / "detener").touch()
        print(f"Parada solicitada: {state}")
    else:
        if args.lock_fd is None:
            cli.error("Usa start para adquirir el bloqueo antes de arrancar.")
        for signum in (signal.SIGINT, signal.SIGTERM):
            signal.signal(signum, lambda *_: (output / "detener").touch())
        supervise(output, args.lock_fd)


if __name__ == "__main__":
    main()
