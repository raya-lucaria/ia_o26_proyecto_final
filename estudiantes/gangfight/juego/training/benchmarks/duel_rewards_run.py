"""Prepare, verify, train and evaluate the paired PPO duel reward pilot."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import yaml

import object_input_run as supervisor


PROJECT = Path(__file__).resolve().parents[2]
HISTORICAL = PROJECT / "results/lstm-objetos-5018c07"
TEACHER = HISTORICAL / "nn-lstm-v5/hitos/30M-30000134.pt"
RECIPE = HISTORICAL / "revisiones/meta-10M-a-20M/anteriores/nn-lstm-v5/config.yaml"
WORKER = "duel_rewards_worker.py"
BEHAVIOR = "GangFightFighterV6"
PROFILES = ("control", "tiempo", "lanzamiento", "completa")
SEEDS = (41, 51, 61)
MAPS = ("plataforma", "cenote")
RIVALS = ("brawler:3", "genetic:Duelo")
OPPONENTS = ("model:NN_V4_10M", "model:NN16860129")
INITIAL_CUT = 2_000_000
SCHEDULE = 5_016_384
BUDGET = 25_000_000
FINAL_CUTS = {41: 2_083_334, 51: 2_083_333, 61: 2_083_333}
PHYSICS = dict(brawl=True, fan=0, throw_multiplier=1.08, timeout_seconds=45)
PROFILE_VALUES = dict(gamma=.995, timeout_penalty=-.75, active_potential=.02, ko_potential=.06,
                      active_conversion=.04, ko_conversion=.08)


def stage_name(profile, seed):
    return f"{profile}-s{seed}"


def unity_profile(profile, values=PROFILE_VALUES):
    args = ["--gf-duel-reward", profile]
    for key, number in values.items():
        args.extend(("--gf-duel-" + key.replace("_", "-"), str(number)))
    return args


def config():
    result = yaml.safe_load(RECIPE.read_text())
    settings = result["behaviors"]["GangFightFighterV5"]
    settings["max_steps"] = SCHEDULE
    settings["hyperparameters"].update(learning_rate=.0001, beta=.005, epsilon=.2,
                                      beta_schedule="linear", epsilon_schedule="linear")
    result["behaviors"] = {BEHAVIOR: settings}
    return result


def write_config(path):
    path.write_text(yaml.safe_dump(config(), sort_keys=False))


def materialize(stage, initial):
    stage.mkdir()
    shutil.copytree(initial / "hitos", stage / "hitos")
    shutil.copyfile(initial / "transferencia.json", stage / "transferencia.json")
    write_config(stage / "config.yaml")
    model = stage / "run" / BEHAVIOR
    model.mkdir(parents=True)
    shutil.copyfile(initial / "hitos/00M-0.pt", model / "checkpoint.pt")


def prepare(output, player, snapshot, initial):
    if output.exists():
        raise FileExistsError(output)
    executable = player / "Contents/MacOS/GangFight"
    if not os.access(executable, os.X_OK):
        raise FileNotFoundError(executable)
    if snapshot == PROJECT or not (snapshot / "ProjectSettings/ProjectVersion.txt").is_file():
        raise ValueError("Se requiere una copia aislada del proyecto Unity.")
    revision = (player.parent / "revision.txt").read_text().strip()
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".recompensas-", dir=output.parent) as temporary:
        scratch = Path(temporary) / "plan"
        runtime = scratch / "runtime"
        runtime.mkdir(parents=True)
        for filename in (supervisor.SUPERVISOR_NAME, "object_input_worker.py", "object_lstm_worker.py", WORKER):
            shutil.copyfile(Path(__file__).with_name(filename), runtime / filename)
        if initial is None:
            initial = scratch / "inicial"
            initial.mkdir()
            write_config(initial / "config.yaml")
            subprocess.run([sys.executable, str(runtime / WORKER), "bootstrap", str(TEACHER), str(initial)],
                           cwd=PROJECT, env=supervisor.ENV, check=True)
        if yaml.safe_load((initial / "config.yaml").read_text()) != config():
            raise ValueError("Los pesos iniciales se prepararon con otra receta.")

        phase_settings, stages = {}, {}
        for seed in SEEDS:
            for profile in PROFILES:
                phase = stage_name(profile, seed)
                materialize(scratch / phase, initial)
                phase_settings[phase] = dict(seed=seed, placement_seed=62000 + seed,
                                             observations=6, unity_args=unity_profile(profile))
                stages[phase] = dict(status="pendiente", source_checkpoint=30_000_134, initial=0,
                                     target=INITIAL_CUT, checkpoint=0, simulators=2)

        evaluation = scratch / "evaluacion.json"
        supervisor.write_json(evaluation, dict(maps=MAPS, rivals=RIVALS, sides=[0, 1],
            validation=list(range(325001, 325051)), test=list(range(326001, 326101)),
            placement_offset=10_000_000, physics=PHYSICS, bootstrap=dict(replicates=10_000, seed=4118, confidence=.95)))
        data = player / "Contents/Resources/Data"
        frozen = [TEACHER, RECIPE, executable, player.parent / "revision.txt",
                  data / "Managed/Assembly-CSharp.dll", data / "resources.assets",
                  PROJECT / "training/evaluation/duel_rewards.py", PROJECT / "training/evaluation/object_input.py",
                  snapshot / "Assets/GangFight/Resources/Policies/V4/NN_V4_10M.onnx",
                  snapshot / "Assets/GangFight/Resources/Policies/V4/NN16860129.onnx"]
        integrity = {str(path): supervisor.sha256(path) for path in frozen}
        for path in sorted((snapshot / "Assets/GangFight/Runtime").rglob("*.cs")):
            integrity[str(path)] = supervisor.sha256(path)
        initial_artifacts = [*runtime.glob("*.py"), evaluation]
        for phase in phase_settings:
            initial_artifacts.extend((scratch / phase / name) for name in ("config.yaml", "transferencia.json"))
            initial_artifacts.extend((scratch / phase / "hitos").iterdir())
        integrity.update({str(path.relative_to(scratch)): supervisor.sha256(path) for path in initial_artifacts})
        supervisor.write_json(scratch / "plan.json", dict(
            project=str(PROJECT), player=str(player), snapshot=str(snapshot), game_commit=revision,
            source_checkpoint=str(TEACHER), source_checkpoint_step=30_000_134, integrity=integrity,
            worker=WORKER, phases=list(phase_settings), phase_settings=phase_settings, opponents=OPPONENTS,
            maps=MAPS, training_seed=41, placement_seed=62041, decisions_per_phase=INITIAL_CUT,
            initial_cut=INITIAL_CUT, final_cuts=FINAL_CUTS, total_target=BUDGET, max_steps=SCHEDULE,
            profile_values=PROFILE_VALUES, evaluation=evaluation.name, simulators=2, arenas_per_simulator=2,
            throw_multiplier=PHYSICS["throw_multiplier"], decisions_are_trainer_steps=True))
        supervisor.write_json(scratch / "estado.json", dict(sequence="preparada", stages=stages, pids=[],
                              supervisor_pid=None, process_group=None, active=None, error=None))
        (scratch / "resumen.md").write_text(
            "# GangFight · piloto de recompensas en duelos\n\n"
            "Presupuesto total programado de 25 M de decisiones entre cuatro perfiles y tres semillas.\n\n"
            "El primer contraste evalúa control y penalización por tiempo a 2 M por semilla. "
            "La validación precede a las dos variantes que incorporan lanzamientos.\n")
        scratch.rename(output)


def verify(output):
    plan = supervisor.read_json(output / "plan.json")
    directory = Path(tempfile.mkdtemp(prefix="verificacion-", dir=output))
    executable = Path(plan["player"]) / "Contents/MacOS/GangFight"
    unity = [str(executable), "-batchmode", "-nographics", "-job-worker-count", "1"]
    smoke_log = directory / "reglas.log"
    subprocess.run([*unity, "-logFile", str(smoke_log), "--gf-mode", "brawlsmoke", "--gf-duel-smoke"],
                   check=True, timeout=120)
    if "GANGFIGHT_DUEL_REWARD_OK" not in smoke_log.read_text():
        raise RuntimeError(f"Falta la confirmación de las reglas: {smoke_log}")
    verification = {}
    for profile in PROFILES:
        for stage in MAPS:
            tag = f"{profile}-{stage}"
            events = directory / f"{tag}.jsonl"
            log = directory / f"{tag}.log"
            subprocess.run([*unity, "-logFile", str(log), "--gf-mode", "evaluate",
                            "--gf-roles", "model6:Inicial,brawler:3", "--gf-stage", stage,
                            "--gf-brawl", "--gf-events", str(events), "--gf-record-commands",
                            "--gf-timeout", "45", "--gf-fan", "0", "--gf-throw-multiplier", "1.08",
                            *unity_profile(profile)], check=True, timeout=120)
            rows = [json.loads(line) for line in events.read_text().splitlines()]
            finished = [row for row in rows if row["type"] == "duel_round"]
            commands = Counter(row["slot"] for row in rows if row["type"] == "command")
            contract = f"GANGFIGHT_INTERFACE {BEHAVIOR} observations=566"
            if contract not in log.read_text() or len(finished) != 1 or not all(commands[slot] > 0 for slot in (0, 1)):
                raise RuntimeError(f"Falló el duelo de prueba: {events}")
            verification[tag] = dict(path=str(events.relative_to(output)), decisions=commands[0])
    supervisor.write_json(output / "verificado.json", dict(smoke=str(smoke_log.relative_to(output)),
                          rounds=verification, player_sha256=supervisor.sha256(executable)))


def selection(output, wave, profile=None, seed=None, cutoff=None):
    if not (output / "verificado.json").is_file():
        raise RuntimeError("Ejecuta la verificación del jugador para los cuatro perfiles.")
    if wave == "final" or profile in PROFILES[2:]:
        review = output / "validacion-inicial" / "resumen.json"
        if not review.is_file():
            raise RuntimeError("Falta revisar la validación del primer contraste.")
    if cutoff is not None and not 0 < cutoff <= 5_000_000:
        raise ValueError("El corte debe estar entre 1 y 5 millones de decisiones.")
    variants = PROFILES if wave == "final" or profile else PROFILES[:2]
    return {stage_name(name, value): cutoff or (FINAL_CUTS[value] if wave == "final" else INITIAL_CUT)
            for value in SEEDS for name in variants if (profile is None or name == profile) and
            (seed is None or seed == value)}


def wait_for_training(output, requested):
    while True:
        state = supervisor.read_json(output / "estado.json")
        if all(state["stages"][phase].get("final", 0) >= step for phase, step in requested.items()) and not state["supervisor_pid"]:
            return
        if state["sequence"] == "fallida":
            raise RuntimeError(state["error"])
        if state["sequence"] == "detenida" and not state["supervisor_pid"]:
            raise InterruptedError("El operador detuvo el entrenamiento.")
        time.sleep(10)


def evaluate(output, phase, unity):
    evaluator = PROJECT / "training/evaluation/duel_rewards.py"
    subprocess.run([sys.executable, str(evaluator), str(output), phase, "--unity", str(unity)],
                   cwd=PROJECT, env=supervisor.ENV, check=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("prepare", "verify", "start", "resume", "status", "stop", "evaluate", "pilot"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--player", type=Path)
    cli.add_argument("--snapshot", type=Path)
    cli.add_argument("--initial", type=Path)
    cli.add_argument("--wave", choices=("first", "final"), default="first")
    cli.add_argument("--profile", choices=PROFILES)
    cli.add_argument("--seed", choices=SEEDS, type=int)
    cli.add_argument("--cutoff", type=int)
    cli.add_argument("--evaluation", choices=("validacion-inicial", "validacion-final", "prueba"), default="validacion-inicial")
    cli.add_argument("--unity", type=Path, default=Path.home() / "Applications/Unity/Hub/Editor/6000.3.18f1/Unity.app/Contents/MacOS/Unity")
    args = cli.parse_args()
    output = args.output.resolve()
    if args.command == "prepare":
        if args.player is None or args.snapshot is None:
            cli.error("prepare requiere --player y --snapshot.")
        prepare(output, args.player.resolve(), args.snapshot.resolve(), args.initial.resolve() if args.initial else None)
    elif args.command == "verify":
        verify(output)
    elif args.command in ("start", "resume"):
        supervisor.launch(output, selection(output, args.wave, args.profile, args.seed, args.cutoff))
    elif args.command == "status":
        print((output / "estado.json").read_text(), end="")
    elif args.command == "stop":
        (output / "detener").touch()
    elif args.command == "evaluate":
        evaluate(output, args.evaluation, args.unity)
    elif args.command == "pilot":
        status = output / "piloto.json"
        try:
            for wave, evaluation in (("first", "validacion-inicial"), ("final", "validacion-final")):
                requested = selection(output, wave)
                state = supervisor.read_json(output / "estado.json")
                if not all(value <= state["stages"][phase].get("final", 0) for phase, value in requested.items()):
                    supervisor.write_json(status, dict(status="entrenamiento", wave=wave, decisions=requested))
                    if not state["supervisor_pid"]:
                        supervisor.launch(output, requested)
                        time.sleep(1)
                    elif supervisor.read_json(output / "solicitud.json") != requested:
                        raise RuntimeError("Ya corre una selección distinta a la del piloto.")
                    wait_for_training(output, requested)
                supervisor.write_json(status, dict(status=evaluation))
                evaluate(output, evaluation, args.unity)
            supervisor.write_json(status, dict(status="prueba"))
            evaluate(output, "prueba", args.unity)
            supervisor.write_json(status, dict(status="completo", report="resumen.md"))
        except (Exception, KeyboardInterrupt) as error:
            supervisor.write_json(status, dict(status="pendiente", error=str(error) or type(error).__name__))
            raise


if __name__ == "__main__":
    main()
