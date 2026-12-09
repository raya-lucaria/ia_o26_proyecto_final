"""Evaluate frozen duel reward policies against paired benchmark opponents."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
import fcntl
from functools import partial
import hashlib
import itertools
import json
from pathlib import Path
from shutil import copyfile
from statistics import mean, median
import subprocess
import sys

import object_input as paired


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from duel_rewards_run import INITIAL_CUT, PROFILES, SEEDS, stage_name, unity_profile


@dataclass(frozen=True)
class Duel:
    stage: str
    rival: str
    branch: str
    seed: int
    cutoff: int
    match_seed: int
    side: int
    placement_seed: int
    variant: str = "base"

    @property
    def role(self):
        return "model6:Inicial" if self.cutoff == 0 else f"model6:Duel_{self.branch}_{self.seed}_{self.cutoff}"

    def directory(self, base):
        return base / "rondas" / self.stage / self.rival.replace(":", "-") / self.branch / str(self.seed) / str(
            self.cutoff) / f"{self.match_seed}-{self.side}"


def model_file(run, profile, seed, cutoff):
    stage = run / stage_name(profile, seed)
    if cutoff % 1_000_000 == 0:
        manifest = paired.load_json(stage / "hitos" / f"{cutoff // 1_000_000:02d}M.json")
        return stage / "hitos" / manifest["onnx"]
    path = stage / "cortes" / f"{cutoff}.onnx"
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def roster(run, phase, experiment):
    if phase == "validacion-inicial":
        return [("control", 0, 0), *itertools.product(PROFILES[:2], SEEDS, (INITIAL_CUT,))]
    if phase == "validacion-final":
        cuts = experiment["final_cuts"]
        return [("control", 0, 0), *((profile, seed, cut)
                 for profile in PROFILES for seed in SEEDS for cut in (INITIAL_CUT, cuts[str(seed)]))]
    frozen = paired.load_json(run / "seleccion.json")
    return [tuple(item) for item in frozen["models"]]


def build_player(run, phase, directory, models, experiment, unity):
    build = directory / "build"
    build.mkdir(exist_ok=True)
    original = Path(experiment["snapshot"])
    snapshot = build / "snapshot"
    assets = snapshot / "Assets/GangFight/Resources/Policies/V6"
    manifest = {}
    for profile, seed, cutoff in models:
        source = model_file(run, profile, seed or SEEDS[0], cutoff)
        asset = "Inicial" if cutoff == 0 else f"Duel_{profile}_{seed}_{cutoff}"
        manifest[asset] = {"source": str(source), "sha256": paired.sha256(source)}

    path = build / "modelos.json"
    native = snapshot / "builds/macOS-training/GangFight.app/Contents/MacOS/GangFight"
    if native.is_file() and path.is_file() and paired.load_json(path) == manifest:
        return native, manifest
    if path.is_file() and paired.load_json(path) != manifest:
        raise ValueError(f"Cambiaron los pesos congelados de {phase}.")
    if not snapshot.exists():
        snapshot.mkdir()
        subprocess.run(["rsync", "-a", *[str(original / name) for name in ("Assets", "Packages", "ProjectSettings")],
                        str(snapshot) + "/"], check=True)
        cache = original / "Library/ShaderCache"
        if cache.is_dir():
            (snapshot / "Library").mkdir()
            subprocess.run(["/bin/cp", "-cR", str(cache), str(snapshot / "Library/ShaderCache")], check=True)
    assets.mkdir(parents=True, exist_ok=True)
    for name, entry in manifest.items():
        copyfile(entry["source"], assets / (name + ".onnx"))
    paired.write_json(path, manifest, frozen=True)
    log = build / "unity-build.log"
    subprocess.run([str(unity), "-batchmode", "-nographics", "-quit", "-projectPath", str(snapshot),
                    "-executeMethod", "GangFight.Editor.BuildGangFight.MacTraining", "-logFile", str(log)],
                   check=True, timeout=1200)
    if not native.is_file() or "GANGFIGHT_BUILD_OK" not in log.read_text():
        raise RuntimeError(f"Unity no produjo el jugador de evaluación: {log}")
    return native, manifest


def parse_round(events, case, plan):
    row = paired.parse_round(events, case, plan)
    finishes = [event for event in events if event["type"] == "duel_round"]
    if len(finishes) != 1:
        raise ValueError("Falta el desenlace del perfil en el registro de evaluación.")
    own_fall = bool(finishes[0]["fallen"] & 1)
    row.update(own_fall=own_fall, fast_loss=own_fall and row["seconds"] <= 10)
    for event_type, field in (("fighter_throw", "launches"), ("fighter_throw_conversion", "ejections")):
        by_ko = Counter(event["was_ko"] for event in events if event["type"] == event_type and event["slot"] == 0)
        row[f"{field}_active"] = by_ko[False]
        row[f"{field}_ko"] = by_ko[True]
    return row


def metrics(rows):
    outcomes = Counter(row["outcome"] for row in rows)
    result = dict(rounds=len(rows), wins=outcomes["win"], losses=outcomes["loss"],
                  draws=outcomes["draw"], timeouts=outcomes["timeout"], win_rate=outcomes["win"] / len(rows))
    for key in ("fast_loss", "own_fall", "launches_active", "launches_ko", "ejections_active", "ejections_ko",
                "opportunities", "opportunities_grabbed", "throws", "throws_with_hit"):
        result[key] = sum(row[key] for row in rows)
    for label in ("active", "ko"):
        launches, ejections = result[f"launches_{label}"], result[f"ejections_{label}"]
        result[f"conversion_{label}"] = ejections / launches if launches else None
        result[f"ejections_per_100_{label}"] = 100 * ejections / len(rows)
    result["median_seconds_by_outcome"] = {
        outcome: median(r["seconds"] for r in rows if r["outcome"] == outcome) for outcome in outcomes}
    return result


def compare(rows, left, right, plan):
    by_seed = defaultdict(dict)
    for row in rows:
        if row["seed"] not in SEEDS or row["branch"] not in (left, right):
            continue
        key = (row["seed"], row["stage"], row["rival"], row["side"], row["cutoff"])
        by_seed[row["match_seed"]][key, row["branch"]] = int(row["outcome"] == "win")
    blocks = []
    per_train = defaultdict(list)
    for pairs in by_seed.values():
        block = []
        for (key, profile), value in pairs.items():
            if profile == left:
                difference = pairs[key, right] - value
                block.append(difference)
                per_train[key[0]].append(difference)
        if not block or len(block) * 2 != len(pairs):
            raise ValueError(f"Pares incompletos entre {left} y {right}.")
        blocks.append(block)
    estimate = paired.paired_interval(blocks, lambda batch: mean(map(mean, batch)), plan["bootstrap"])
    estimate["training_seed_differences"] = {seed: mean(values) for seed, values in per_train.items()}
    return estimate


def distribution(run):
    output = {}
    for profile, seed in itertools.product(PROFILES, SEEDS):
        stage = stage_name(profile, seed)
        groups = defaultdict(lambda: dict(rounds=0, decisions_complete=0, decisions_partial=0))
        for path in (run / stage).glob("intento-*/duelos-*.jsonl"):
            latest = {}
            for event in paired.read_events(path):
                if event["type"] in ("duel_round", "duel_partial"):
                    latest[event["arena"], event["round"]] = event
            for event in latest.values():
                key = "/".join(str(event[part]) for part in ("map", "rival", "side"))
                complete = event["type"] == "duel_round"
                groups[key]["rounds"] += complete
                groups[key]["decisions_complete" if complete else "decisions_partial"] += event["decisions"]
        if groups:
            output[stage] = dict(groups)
    return output


def report(run, phase, rows, protocol):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["branch"], row["seed"], row["cutoff"]].append(row)
    summary = {}
    for (profile, seed, cut), rounds in grouped.items():
        crossed = defaultdict(list)
        for row in rounds:
            crossed[row["stage"], row["rival"]].append(row)
        summary[f"{profile}/{seed}/{cut}"] = dict(global_metrics=metrics(rounds),
              crosses={f"{stage}/{rival}": metrics(group) for (stage, rival), group in crossed.items()})

    comparisons = {}
    profiles = PROFILES[:2] if phase == "validacion-inicial" else PROFILES
    for left, right in zip(profiles, profiles[1:]):
        if phase == "validacion-final":
            comparisons[f"{right} - {left} (2 M)"] = compare(
                [row for row in rows if row["cutoff"] == INITIAL_CUT], left, right, protocol)
            scope = [row for row in rows if row["cutoff"] > INITIAL_CUT]
            comparisons[f"{right} - {left} (corte ampliado)"] = compare(scope, left, right, protocol)
        else:
            comparisons[f"{right} - {left}"] = compare(rows, left, right, protocol)
    result = dict(phase=phase, models=summary, paired=comparisons, training_mix=distribution(run))
    paired.write_json(run / phase / "resumen.json", result)

    lines = ["# GangFight · piloto de recompensas en duelos", "", f"Evaluación **{phase}**.", "",
             "| Perfil | Semilla | Corte | Victorias | Derrotas rápidas | Por tiempo | Expulsiones activo / KO |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for name, item in summary.items():
        model = item["global_metrics"]
        profile, seed, cut = name.split("/")
        lines.append(f"| {profile} | {seed} | {cut} | {model['wins']}/{model['rounds']} | {model['fast_loss']} | "
                     f"{model['timeouts']} | {model['ejections_active']} / {model['ejections_ko']} |")
    lines.extend(["", "## Diferencias emparejadas", ""])
    for label, estimate in comparisons.items():
        low, high = estimate["interval_95"]
        value = estimate["value"]
        if low >= .05:
            conclusion = "El intervalo completo alcanza el margen de +5 pp."
        elif value >= .05 and low > 0:
            conclusion = "Mejora con un estimado de al menos +5 pp."
        elif high < 0:
            conclusion = "La tasa de victoria disminuyó."
        else:
            conclusion = "La mejora queda abierta con este criterio."
        lines.append(f"- **{label}** {value * 100:+.2f} pp, IC 95 % "
                     f"[{low * 100:+.2f}, {high * 100:+.2f}] pp. {conclusion}")
    lines.extend(["", f"El [resumen por cruce]({phase}/resumen.json) incluye duración por resultado, "
                  "conversiones por lanzamiento, conversiones por 100 rondas y reparto de rondas y decisiones emitidas por Unity, incluidas las rondas parciales registradas.", ""])
    solved = paired.load_json(run / "estado.json")["stages"]
    decisions = sum(item.get("final", 0) for item in solved.values())
    lines.extend([f"Decisiones acumuladas de PPO en los cortes completados · **{decisions:,}**.", ""])
    (run / "resumen.md").write_text("\n".join(lines))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path)
    cli.add_argument("phase", choices=("validacion-inicial", "validacion-final", "prueba"))
    cli.add_argument("--unity", type=Path, required=True)
    cli.add_argument("--jobs", type=int, default=4)
    args = cli.parse_args()
    run = args.run.resolve()
    phase = args.phase
    directory = run / phase
    directory.mkdir(exist_ok=True)
    with (directory / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        experiment = paired.load_json(run / "plan.json")
        protocol = paired.load_json(run / experiment["evaluation"])
        protocol.update(opportunity=paired.protocol()["opportunity"], perturbation=paired.protocol()["perturbation"])
        models = roster(run, phase, experiment)
        player, manifest = build_player(run, phase, directory, models, experiment, args.unity)
        fingerprints = {}
        compiled = paired.sha256(player)
        for model, data in manifest.items():
            fingerprints[model] = hashlib.sha256(json.dumps((compiled, data, protocol),
                                                          sort_keys=True).encode()).hexdigest()
        rounds = (Duel(stage, rival, profile, training_seed, cutoff, seed, side, protocol["placement_offset"] + seed)
                  for (profile, training_seed, cutoff), stage, rival, seed, side in itertools.product(
                      models, protocol["maps"], protocol["rivals"],
                      protocol["test" if phase == "prueba" else "validation"], protocol["sides"]))

        def play(case):
            return paired.run_round(case, player, directory, protocol, fingerprints[case.role.split(":")[1]],
                                    parser=parse_round, extra_args=unity_profile(case.branch, experiment["profile_values"]))

        with ThreadPoolExecutor(max_workers=args.jobs) as executor:
            rows = list(executor.map(play, rounds))
        with (directory / "rondas.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        report(run, phase, rows, protocol)
        if phase == "validacion-final":
            # Select one common decision cut per training seed from validation alone.
            chosen = []
            for seed in SEEDS:
                cutoffs = (INITIAL_CUT, experiment["final_cuts"][str(seed)])
                scores = {cut: mean(row["outcome"] == "win" for row in rows if row["seed"] == seed and row["cutoff"] == cut)
                          for cut in cutoffs}
                cut = max(cutoffs, key=lambda value: (scores[value], -value))
                chosen.extend((profile, seed, cut) for profile in PROFILES)
            paired.write_json(run / "seleccion.json", dict(models=chosen, validation_sha256=paired.sha256(directory / "rondas.csv")),
                              frozen=True)


if __name__ == "__main__":
    main()
