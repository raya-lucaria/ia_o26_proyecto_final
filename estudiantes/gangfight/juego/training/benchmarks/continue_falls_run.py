"""Prepare and launch a single 30 M V6 continuation, then evaluate the sealed checkpoints."""

import argparse
import fcntl
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time

import object_input_run as supervisor
from continue_falls_worker import ORIGIN, TARGET, TOTAL, HORIZON
from duel_rewards_run import OPPONENTS, PHYSICS, unity_profile, wait_for_training


PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "training/evaluation"))
import continue_falls as evaluation
from evaluate import read_events


BASE = PROJECT / "results/recompensas-duelo/20261205-ppo-25m/completa-s41"
BEHAVIOR = "GangFightFighterV6"
STAGE = "completa-s41"
SOURCE = BASE / "run" / BEHAVIOR / f"{BEHAVIOR}-{ORIGIN}.pt"
MODEL = PROJECT / "Assets/GangFight/Resources/Policies/V6/RecompensaCompleta.onnx"
CONFIG = BASE / "run/configuration.yaml"
UNITY = Path.home() / "Applications/Unity/Hub/Editor/6000.3.18f1/Unity.app/Contents/MacOS/Unity"


def prepare(output, player, snapshot):
    if output.exists():
        raise FileExistsError(output)
    executable = player / "Contents/MacOS/GangFight"
    if not os.access(executable, os.X_OK):
        raise FileNotFoundError(executable)
    revision = (player.parent / "revision.txt").read_text().strip()
    data = player / "Contents/Resources/Data"
    sealed_assets = data / "resources.assets.resS"
    if not (snapshot / "ProjectSettings/ProjectVersion.txt").is_file():
        raise ValueError("Se requiere el proyecto Unity aislado del jugador.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".completa-caidas-", dir=output.parent) as temporary:
        scratch = Path(temporary) / "run"
        runtime = scratch / "runtime"
        runtime.mkdir(parents=True)
        for name in ("continue_falls_run", "continue_falls_worker", "duel_rewards_run", "duel_rewards_worker",
                     "object_input_run", "object_input_worker", "object_lstm_worker"):
            shutil.copyfile(Path(__file__).with_name(name + ".py"), runtime / (name + ".py"))
        for name in ("continue_falls", "duel_rewards", "evaluate", "object_input"):
            shutil.copyfile(PROJECT / "training/evaluation" / (name + ".py"), runtime / (name + ".py"))
        stage = scratch / STAGE
        stage.mkdir()
        subprocess.run([sys.executable, str(runtime/"continue_falls_worker.py"), "prepare",
                        str(stage), str(SOURCE), str(MODEL), str(CONFIG)],
                       cwd=PROJECT, env=supervisor.ENV, check=True)
        bank_path = player.parent / "banco-recuperacion.json"
        if bank_path.is_file():
            shutil.copyfile(bank_path, scratch / bank_path.name)
        else:
            evaluation.calibrate(executable, scratch)
        evaluation_path = scratch / "evaluacion.json"
        bin_plan = dict(physics=PHYSICS, validation=list(evaluation.VALIDATION), test=list(evaluation.TEST),
                        confirmation=list(evaluation.CONFIRMATION), bootstrap=dict(replicates=10_000,
                        seed=4118, confidence=.95), placement_offset=10_000_000, cuts=evaluation.CUTS)
        supervisor.write_json(evaluation_path, bin_plan)
        policies = snapshot / "Assets/GangFight/Resources/Policies/V4"
        assets = [SOURCE, MODEL, CONFIG, executable, player.parent / "revision.txt",
                  policies / "NN16860129.onnx", policies / "NN_V4_10M.onnx",
                  data / "Managed/Assembly-CSharp.dll", data / "resources.assets"]
        if sealed_assets.is_file():
            assets.append(sealed_assets)
        integrity = {str(file): supervisor.sha256(file) for file in assets}
        runtime_sources = (snapshot / "Assets/GangFight/Runtime").rglob("*.cs")
        integrity.update({str(file): supervisor.sha256(file) for file in runtime_sources})
        fixed = [*runtime.glob("*.py"), stage/"config.yaml", stage/"continuacion.json", *stage.glob("hitos/*"),
                 evaluation_path, scratch/"banco-recuperacion.json"]
        integrity.update({str(file.relative_to(scratch)): supervisor.sha256(file) for file in fixed})

        supervisor.write_json(scratch/"plan.json", dict(
            project=str(PROJECT), player=str(player), snapshot=str(snapshot), game_commit=revision,
            source_checkpoint=str(SOURCE), source_checkpoint_step=ORIGIN, integrity=integrity,
            worker="continue_falls_worker.py", phases=[STAGE], phase_settings={STAGE: dict(
                seed=41, placement_seed=62041, observations=6, unity_args=[
                    *unity_profile("completa"), "--gf-charge-duel-falls"])},
            opponents=OPPONENTS, maps=evaluation.MAPS, training_seed=41, placement_seed=62041,
            origin=ORIGIN, target=TARGET, max_steps=HORIZON, target_additional=TOTAL, decisions_per_phase=TARGET,
            evaluation=evaluation_path.name, simulators=2, arenas_per_simulator=2,
            throw_multiplier=PHYSICS["throw_multiplier"], fall_charge=-.25))
        supervisor.write_json(scratch/"estado.json", dict(sequence="preparada", stages={STAGE: dict(
            status="pendiente", source_checkpoint=ORIGIN, initial=ORIGIN, target=TARGET, checkpoint=ORIGIN,
            simulators=2)}, pids=[], supervisor_pid=None, process_group=None, active=None, error=None))
        (scratch/"resumen.md").write_text("# GangFight · continuación de Recompensa completa\n\n"
              "Presupuesto de 30 M decisiones adicionales. Evaluación programada al completar el presupuesto.\n")
        scratch.rename(output)


def verify(output):
    plan = supervisor.read_json(output/"plan.json")
    native = Path(plan["player"]) / "Contents/MacOS/GangFight"
    directory = Path(tempfile.mkdtemp(prefix="verificacion-", dir=output))
    common = [str(native), "-batchmode", "-nographics", "-job-worker-count", "1"]
    with (directory/"stdout").open("w") as stdout:
        smoke = directory/"reglas.log"
        subprocess.run([*common, "-logFile", str(smoke), "--gf-mode", "brawlsmoke", "--gf-duel-smoke"],
                       check=True, timeout=120, stdout=stdout, stderr=subprocess.STDOUT)
        if "GANGFIGHT_DUEL_REWARD_OK" not in smoke.read_text():
            raise RuntimeError(f"Fallaron las pruebas de reglas de caídas: {smoke}")
        audit = {}
        for stage, rival, seed in (("plataforma", "brawler:3", 326006), ("cenote", "genetic:Duelo", 334001)):
            logs = []
            for track in (False, True):
                label = f"{stage}-{int(track)}"
                events = directory / f"{label}.jsonl"
                args = [*common, "-logFile", str(directory/f"{label}.log"), "--gf-mode", "evaluate",
                        "--gf-stage", stage, "--gf-roles", f"model6:RecompensaCompleta,{rival}",
                        "--gf-seed", str(seed), "--gf-seat-offset", "0", "--gf-placement-seed", str(10_000_000+seed),
                        "--gf-brawl", "--gf-timeout", "45", "--gf-fan", "0", "--gf-throw-multiplier", "1.08",
                        "--gf-record-commands", "--gf-events", str(events), *unity_profile("completa")]
                subprocess.run([*args, *(["--gf-track-duel-falls"] if track else [])], check=True, timeout=120,
                               stdout=stdout, stderr=subprocess.STDOUT)
                rows = read_events(events)
                logs.append(rows)
            untracked, tracked = logs
            def signature(rows):
                return [tuple(e[key] for key in ("elapsed_ticks","slot","x","z","buttons"))
                        for e in rows if e["type"] == "command"]
            def outcome(rows):
                return [(e["type"],e["slot"],e["elapsed_ticks"]) for e in rows
                        if e["type"] in ("winner","draw","timeout")]
            if not signature(tracked) or signature(untracked) != signature(tracked) or outcome(untracked) != outcome(tracked):
                raise RuntimeError(f"El registro cambió los comandos o el desenlace en {stage}.")
            row, = (e for e in tracked if e["type"] == "duel_round")
            if row["fall_charge_applied"] != 0:
                raise RuntimeError("El modo de registro cobró una penalización.")
            audit[stage] = dict(commands=len(signature(tracked)), outcome=outcome(tracked), fall_reason=row["fall_reason"])
    supervisor.write_json(output/"verificado.json", dict(player_sha256=supervisor.sha256(native),
                          smoke=str(smoke.relative_to(output)), neutral_logging=audit,
                          recovery_bank_sha256=supervisor.sha256(output/"banco-recuperacion.json")))


def pilot(output, unity, lock):
    with os.fdopen(lock, "a"):
        status = output/"piloto.json"
        try:
            plan = supervisor.read_json(output/"plan.json")
            request = {STAGE: TARGET}
            state = supervisor.read_json(output/"estado.json")
            if state["stages"][STAGE].get("final", 0) < TARGET:
                supervisor.write_json(status, dict(status="entrenamiento", origin=ORIGIN, target=TARGET))
                if not state.get("supervisor_pid"):
                    supervisor.launch(output, request)
                    time.sleep(2)
                elif supervisor.read_json(output/"solicitud.json") != request:
                    raise RuntimeError("La corrida activa tiene un objetivo distinto.")
                wait_for_training(output, request)
            supervisor.write_json(status, dict(status="evaluacion", target=TARGET))
            if supervisor.read_json(output/"estado.json")["stages"][STAGE]["final"] < plan["target"]:
                raise RuntimeError("Faltan decisiones del presupuesto completo.")
            evaluation.evaluate(output, unity)
            supervisor.write_json(status, dict(status="completo", report="resumen.md"))
        except (Exception, KeyboardInterrupt) as error:
            supervisor.write_json(status, dict(status="pendiente", error=str(error) or type(error).__name__))
            raise


def launch(output, unity):
    if not (output/"verificado.json").is_file():
        raise RuntimeError("Falta la verificación técnica del jugador.")
    if not (output/"banco-recuperacion.json").is_file():
        raise RuntimeError("Falta el banco de recuperación sellado.")
    with (output/"piloto.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (output/"piloto.log").open("a") as log:
            command = ["/usr/bin/caffeinate", "-i", sys.executable, "-u", str(output/"runtime/continue_falls_run.py"),
                       "pilot", str(output), "--unity", str(unity), "--lock", str(lock.fileno())]
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True, pass_fds=(lock.fileno(),), env=supervisor.ENV)
        supervisor.write_json(output/"piloto-pid.json", dict(pid=process.pid))
    print(f"Piloto {process.pid}. Estado: {output / 'estado.json'}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("prepare", "verify", "start", "resume", "status", "stop", "pilot"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--player", type=Path)
    cli.add_argument("--snapshot", type=Path)
    cli.add_argument("--unity", type=Path, default=UNITY)
    cli.add_argument("--lock", type=int, help=argparse.SUPPRESS)
    args = cli.parse_args()
    output = args.output.resolve()
    if args.command == "prepare":
        if args.player is None or args.snapshot is None:
            cli.error("prepare requiere --player y --snapshot.")
        prepare(output, args.player.resolve(), args.snapshot.resolve())
    elif args.command == "verify":
        verify(output)
    elif args.command in ("start", "resume"):
        launch(output, args.unity)
    elif args.command == "stop":
        (output/"detener").touch()
    elif args.command == "pilot":
        if args.lock is None:
            cli.error("Usa start o resume para adquirir el bloqueo del piloto.")
        pilot(output, args.unity, args.lock)
    else:
        print((output/"estado.json").read_text(), end="")


if __name__ == "__main__":
    main()
