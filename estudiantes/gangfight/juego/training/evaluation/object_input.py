"""Run the frozen, paired GangFight object-observation benchmark."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import asdict, dataclass
import fcntl
import json
from math import hypot, isfinite
from pathlib import Path
from random import Random
from shutil import copyfile
import subprocess
from tempfile import mkdtemp

from evaluate import read_events, sha256, summarize_round


ROOT = Path(__file__).resolve().parents[2]
REFERENCE = (ROOT / "results/overnight-2026-11-30-10m-10m/nn/hitos/08M-16860129.onnx")
MILESTONES = (0, 2, 5, 10)
RIVALS = ("brawler:3", "genetic:Duelo")
PRIMARY = RIVALS[0]
STAGES = ("plataforma", "cenote")
FIRST_SEED = 265_601
FIRST_PLACEMENT = 193_001
SEED_COUNT = 50
TARGET_PROP = 2
WIN_MARGIN = 0.05


def write_json(path, value, frozen=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    if frozen:
        if path.exists():
            if path.read_text(encoding="utf-8") != encoded:
                raise ValueError(f"El plan ya existe con otros valores: {path}")
            return
        with path.open("x", encoding="utf-8") as handle:
            handle.write(encoded)
        return
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(encoded, encoding="utf-8")
    temporary.replace(path)


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def protocol():
    return {
        "version": 1,
        "milestones_m": list(MILESTONES),
        "stages": list(STAGES),
        "rivals": list(RIVALS),
        "primary_rival": PRIMARY,
        "both_sides": [0, 1],
        "seed_pairs": [
            {"match": FIRST_SEED + n, "placement": FIRST_PLACEMENT + n}
            for n in range(SEED_COUNT)
        ],
        "physics": {"brawl": True, "fan": 0, "throw_multiplier": 1.2, "timeout_seconds": 45},
        "opportunity": {
            "unit": "one free object per fighter and round",
            "planar_distance_m": 1.1,
            "vertical_distance_m": 0.85,
            "position_sample_ticks": 5,
        },
        "perturbation": {"prop_id": TARGET_PROP, "at_seconds": 2, "milestone_m": 10},
        "video": {
            "stage": "cenote", "rival": PRIMARY, "milestone_m": 5, "side": 0,
            "match_seed": FIRST_SEED, "placement_seed": FIRST_PLACEMENT,
        },
        "bootstrap": {"replicates": 10000, "seed": 4118, "confidence": 0.95},
        "win_rate_margin": WIN_MARGIN,
        "minimum_aiming_sample": {"throws_per_branch": 20, "hits_combined": 10},
    }


def roles(branch, milestone):
    if branch == "referencia":
        return "model:NN16860129", "V4", "NN16860129"
    label = f"NN_{branch.upper()}_{milestone:02d}M"
    prefix = "model" if branch == "v4" else "model5"
    return f"{prefix}:{label}", branch.upper(), label


def checkpoint(run, branch, milestone):
    milestones = run / f"nn-{branch}" / "hitos"
    metadata = load_json(milestones / f"{milestone:02d}M.json")
    if metadata["objective"] != milestone * 1_000_000 or metadata["base_step"] != 18_860_266:
        raise ValueError(f"El manifiesto del hito tiene una genealogía distinta: {metadata}")
    export = milestones / metadata["onnx"]
    if not export.is_file():
        raise FileNotFoundError(export)
    return export, metadata["decisions"]


def stage_models(args):
    project = args.project.resolve()
    if project == ROOT or not (project / "ProjectSettings/ProjectVersion.txt").is_file():
        raise ValueError("--project debe señalar un proyecto Unity aislado del proyecto de trabajo.")
    files = [
        (branch, milestone, *checkpoint(args.run, branch, milestone))
        for milestone in args.milestones for branch in ("v4", "v5")
    ]
    files.append(("referencia", -1, args.reference, 16_860_129))
    manifest = {}
    for branch, milestone, path, step in files:
        role, version, label = roles(branch, milestone)
        destination = project / "Assets/GangFight/Resources/Policies" / version / f"{label}.onnx"
        destination.parent.mkdir(parents=True, exist_ok=True)
        source = path.resolve()
        if source != destination:
            copyfile(source, destination)
        manifest[role] = {
            "source": str(source.relative_to(ROOT) if source.is_relative_to(ROOT) else source),
            "asset": str(destination.relative_to(project)),
            "sha256": sha256(destination),
            "step": step,
            "observations": 565 if version == "V5" else 526,
        }
    write_json(args.manifest, manifest)
    print(f"Preparados {len(manifest)} recursos ONNX en {project}")


@dataclass(frozen=True)
class Round:
    stage: str
    rival: str
    branch: str
    milestone_m: int
    match_seed: int
    side: int
    placement_seed: int
    variant: str = "base"

    @property
    def role(self):
        return roles(self.branch, self.milestone_m)[0]

    def directory(self, base):
        rival = self.rival.replace(":", "-")
        return (base / self.stage / rival / self.branch / f"{self.milestone_m:02d}M" /
                self.variant / f"{self.match_seed}-{self.side}")


def cases(plan, milestones):
    for stage in plan["stages"]:
        for rival in plan["rivals"]:
            comparisons = [(branch, milestone) for milestone in milestones for branch in ("v4", "v5")]
            if stage == "cenote":
                comparisons.append(("referencia", -1))
            for pair in plan["seed_pairs"]:
                for side in plan["both_sides"]:
                    for branch, milestone in comparisons:
                        key = stage, rival, branch, milestone, pair["match"], side, pair["placement"]
                        yield Round(*key)
                        if (stage == "cenote" and rival == plan["primary_rival"] and
                                branch != "referencia" and milestone == plan["perturbation"]["milestone_m"]):
                            yield Round(*key, variant="moved")


def position(event):
    coordinates = event["position"]
    if len(coordinates) != 3 or any(not isfinite(value) for value in coordinates):
        raise ValueError(f"Posición inválida: {event}")
    return coordinates


def summarize_objects(events, slot, plan):
    commands = {
        event["elapsed_ticks"]: position(event) for event in events
        if event["type"] == "command" and event["slot"] == slot
    }
    initial_props = {}
    labels = {}
    opportunities = set()
    approached = set()
    grabs = Counter()
    launches = set()
    impacts = Counter()
    hits = set()
    knockouts = set()
    opportunity = plan["opportunity"]
    lost_at = next(
        (event["elapsed_ticks"] for event in events
         if event["type"] == "elimination" and event["slot"] == slot),
        float("inf"),
    )
    for event in events:
        kind = event["type"]
        if not kind.startswith("prop_") or "prop_id" not in event:
            continue
        prop_id = event["prop_id"]
        labels[prop_id] = event.get("prop_kind", "other")
        tick = event["elapsed_ticks"]
        if kind == "prop_sample":
            prop_pos = position(event)
            if tick == 0:
                initial_props[prop_id] = prop_pos
            previous_tick = tick - tick % 2  # the model emits one decision every two physics ticks
            if tick >= lost_at or previous_tick not in commands:
                continue
            px, py, pz = commands[previous_tick]
            x, y, z = prop_pos
            if hypot(px - x, pz - z) <= opportunity["planar_distance_m"] and abs(py - y) <= opportunity["vertical_distance_m"]:
                approached.add(prop_id)
                if event["held_mask"] == 0:
                    opportunities.add(prop_id)
        elif event["slot"] == slot:
            if kind == "prop_grab":
                grabs[prop_id] += 1
                if event["held_mask_before"] == 0:
                    opportunities.add(prop_id)
                    approached.add(prop_id)
            elif kind == "prop_throw":
                launches.add((prop_id, event["throw_id"]))
            elif kind == "prop_hit" and "throw_id" in event:
                launch = prop_id, event["throw_id"]
                impacts[prop_id] += 1
                hits.add(launch)
                if event.get("ko", False):
                    knockouts.add(launch)
    if hits - launches:
        raise ValueError("Un impacto hace referencia a un lanzamiento desconocido.")
    launch_counts = Counter(prop for prop, _ in launches)
    hit_counts = Counter(prop for prop, _ in hits)
    ko_counts = Counter(prop for prop, _ in knockouts)
    per_object = {
        str(prop): dict(kind=label, approach=prop in approached, opportunity=prop in opportunities,
                        grips=grabs[prop], throws=launch_counts[prop], hits=impacts[prop],
                        throws_with_hit=hit_counts[prop], knockouts=ko_counts[prop])
        for prop, label in sorted(labels.items())
    }
    return {
        "approaches": len(approached),
        "opportunities": len(opportunities),
        "grabs": sum(grabs.values()),
        "objects_grabbed": len(grabs),
        "opportunities_grabbed": len(grabs.keys() & opportunities),
        "throws": len(launches),
        "hits": sum(impacts.values()),
        "throws_with_hit": len(hits),
        "object_ko": len(knockouts),
        "per_object": per_object,
    }, commands, initial_props


def parse_round(events, case, plan):
    starts = [event for event in events if event["type"] == "layout"]
    expected = [case.side, 1 - case.side]
    if len(starts) != 1 or starts[0]["order"] != expected:
        raise ValueError(f"Lados inesperados para {case}: {starts}")
    if {event["slot"] for event in events if event["type"] == "command"} != {0, 1}:
        raise ValueError("Faltaron comandos de uno de los luchadores.")
    result = summarize_round(events, case.match_seed, case.side)
    outcome = result["outcome"]
    if outcome == "winner":
        outcome = "win" if result["winner"] == 0 else "loss"
    stats, commands, props = summarize_objects(events, 0, plan)
    target = plan["perturbation"]["prop_id"]
    if case.stage == "cenote" and target not in props:
        raise ValueError("Falta la muestra inicial del objeto de Cenote.")
    if case.stage == "plataforma" and props:
        raise ValueError("Plataforma de evaluación esperaba una arena sin objetos.")
    horizon = plan["perturbation"]["at_seconds"] * 50
    route = commands[max(t for t in commands if t <= horizon)]
    return {
        **asdict(case), "outcome": outcome, "seconds": result["seconds"], **stats,
        "target_x": props[target][0] if target in props else None,
        "target_z": props[target][2] if target in props else None,
        "initial_props": {str(key): value for key, value in props.items()},
        "route_x": route[0], "route_z": route[2],
        "start_x": commands[0][0], "start_z": commands[0][2],
        "observed_route_seconds": max(commands) / 50,
    }


def unity_command(case, player, events, log, plan, frame_directory=None, *, extra_args=()):
    physics = plan["physics"]
    command = [str(player), "-batchmode", "-job-worker-count", "1",
               "-logFile", str(log), "--gf-mode", "evaluate", "--gf-stage", case.stage,
               "--gf-roles", f"{case.role},{case.rival}", "--gf-brawl", "--gf-seed", str(case.match_seed),
               "--gf-seat-offset", str(case.side), "--gf-events", str(events),
               "--gf-track-props", "--gf-record-commands", "--gf-fan", str(physics["fan"]),
               "--gf-timeout", str(physics["timeout_seconds"]),
               "--gf-throw-multiplier", str(physics["throw_multiplier"])]
    if frame_directory is None:
        command.append("-nographics")
    else:
        command.extend(["--gf-frame-dir", str(frame_directory)])
    if case.stage == "cenote":
        command.extend(["--gf-placement-seed", str(case.placement_seed)])
    if case.variant == "moved":
        command.extend(["--gf-perturb-prop-id", str(plan["perturbation"]["prop_id"])])
    return [*command, *extra_args]


def run_round(case, player, output, plan, fingerprint, *, parser=parse_round, extra_args=()):
    directory = case.directory(output)
    directory.mkdir(parents=True, exist_ok=True)
    stored = directory / "result.json"
    if stored.is_file():
        payload = load_json(stored)
        if payload["fingerprint"] != fingerprint:
            raise ValueError(f"La ronda existente pertenece a otra compilación: {directory}")
        return payload["row"]
    attempt = Path(mkdtemp(prefix="run-", dir=directory))
    events = attempt / "events.jsonl"
    log = attempt / "unity.log"
    command = unity_command(case, player, events, log, plan, extra_args=extra_args)
    try:
        subprocess.run(command, check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        row = parser(read_events(events), case, plan)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        raise RuntimeError(f"Falló {case}; consulta {log} y {events}.") from error
    row["events"] = str(events.relative_to(output))
    write_json(stored, {"fingerprint": fingerprint, "row": row})
    return row


def paired_interval(pairs, statistic, options):
    target = options["replicates"]
    if not pairs:
        return {"value": None, "interval_95": None, "seeds": 0, "valid_resamples": 0}
    rng = Random(options["seed"])
    draws = []
    for _ in range(target):
        selected = rng.choices(pairs, k=len(pairs))
        value = statistic(selected)
        if value is not None:
            draws.append(value)
    draws.sort()
    confidence = options["confidence"]
    lo = (1 - confidence) / 2
    interval = [draws[int((len(draws) - 1) * p)] for p in (lo, 1 - lo)] if draws else None
    return {"value": statistic(pairs), "interval_95": interval, "seeds": len(pairs),
            "valid_resamples": len(draws)}


def clustered_pairs(v4, v5):
    left = {(r["match_seed"], r["side"]): r for r in v4}
    right = {(r["match_seed"], r["side"]): r for r in v5}
    if not left or left.keys() != right.keys():
        raise ValueError("Faltan rondas pareadas de ambas políticas.")
    seeds = defaultdict(list)
    for key in sorted(left):
        if left[key]["initial_props"] != right[key]["initial_props"] or any(
            abs(left[key][f"start_{axis}"] - right[key][f"start_{axis}"]) > .001 for axis in "xz"
        ):
            raise ValueError(f"La pareja empezó con posiciones distintas: {key}")
        seeds[key[0]].append((left[key], right[key]))
    if any(len(sides) != 2 for sides in seeds.values()):
        raise ValueError("Falta un lado en una de las semillas.")
    return list(seeds.values())


def average_win_difference(pairs):
    observations = [
        (v5["outcome"] == "win") - (v4["outcome"] == "win")
        for seed in pairs for v4, v5 in seed
    ]
    return sum(observations) / len(observations)


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def rate_difference(pairs, numerator, denominator):
    totals = [Counter(), Counter()]
    for seed in pairs:
        for pair in seed:
            for index, row in enumerate(pair):
                for field in (numerator, denominator):
                    totals[index][field] += row[field]
    values = [ratio(total[numerator], total[denominator]) for total in totals]
    return values[1] - values[0] if None not in values else None


def metrics(rows):
    counts = Counter(row["outcome"] for row in rows)
    columns = ("approaches", "opportunities", "grabs", "objects_grabbed", "opportunities_grabbed",
               "throws", "hits", "throws_with_hit", "object_ko")
    totals = {column: sum(row[column] for row in rows) for column in columns}
    return {"rounds": len(rows), **{name: counts[name] for name in ("win", "loss", "draw", "timeout")},
            "win_rate": ratio(counts["win"], len(rows)), **totals,
            "grabs_per_opportunity": ratio(totals["opportunities_grabbed"], totals["opportunities"]),
            "hits_per_launch": ratio(totals["throws_with_hit"], totals["throws"])}


def route_shift(base, moved, seconds, target):
    props_before = {key: value for key, value in base["initial_props"].items() if int(key) != target}
    props_after = {key: value for key, value in moved["initial_props"].items() if int(key) != target}
    if props_before != props_after:
        raise ValueError("La intervención cambió más de un objeto.")
    start_error = hypot(moved["start_x"] - base["start_x"], moved["start_z"] - base["start_z"])
    if start_error > .001:
        raise ValueError(f"El desplazamiento cambió también la posición inicial del modelo: {start_error} m")
    dx = moved["target_x"] - base["target_x"]
    dz = moved["target_z"] - base["target_z"]
    distance = hypot(dx, dz)
    if distance < .2:
        raise ValueError("La posición del objeto cambió menos de 20 cm.")
    if min(base["observed_route_seconds"], moved["observed_route_seconds"]) < seconds:
        return None
    return ((moved["route_x"] - base["route_x"]) * dx + (moved["route_z"] - base["route_z"]) * dz) / distance


def mean(values):
    nums = [value for value in values if value is not None]
    return sum(nums) / len(nums) if nums else None


def perturbation(rows, plan):
    settings = plan["perturbation"]
    selected = [r for r in rows if r["stage"] == "cenote" and r["rival"] == plan["primary_rival"]
                and r["milestone_m"] == settings["milestone_m"]]
    if not selected:
        return None
    by_key = {(r["branch"], r["match_seed"], r["side"], r["variant"]): r for r in selected}
    values = defaultdict(list)
    for row in selected:
        if row["variant"] != "base":
            continue
        key = row["branch"], row["match_seed"], row["side"], "moved"
        moved = by_key[key]
        shift = route_shift(row, moved, settings["at_seconds"], settings["prop_id"])
        values[row["match_seed"]].append((row["branch"], row["side"], shift))
    eligible = {}
    for seed, group in values.items():
        indexed = {(branch, side): shift for branch, side, shift in group}
        pairs = [(indexed["v4", side], indexed["v5", side]) for side in plan["both_sides"]]
        eligible[seed] = [(v4, v5) for v4, v5 in pairs if None not in (v4, v5)]
    scope = [pairs for _, pairs in sorted(eligible.items()) if pairs]
    total_sides = len(plan["both_sides"]) * len(values)
    return {
        "matched_sides_before_cutoff": sum(map(len, scope)),
        "total_sides": total_sides,
        "route_shift_toward_object_m": {
            branch: mean(shift for group in values.values() for name, _, shift in group if name == branch)
            for branch in ("v4", "v5")
        },
        "route_shift_difference_m": paired_interval(
            scope, lambda pairs: mean(v5 - v4 for seed in pairs for v4, v5 in seed), plan["bootstrap"]
        ),
    }


def win_conclusion(interval, margin, stage):
    if not interval:
        return "inconclusive"
    lo, hi = interval
    if stage == "plataforma":
        if lo > -margin:
            return "meets_platform_retention_margin"
        if hi < -margin:
            return "platform_loss_exceeds_margin"
    else:
        if lo > margin:
            return "cenote_gain_exceeds_margin"
        if hi < margin:
            return "cenote_gain_below_margin"
    return "inconclusive"


def summarize(rows, plan):
    groups = defaultdict(list)
    for row in rows:
        if row["variant"] == "base":
            groups[row["stage"], row["rival"], row["milestone_m"], row["branch"]].append(row)
    results = []
    for (stage, rival, milestone, branch), v4 in sorted(groups.items()):
        if branch != "v4":
            continue
        v5 = groups[stage, rival, milestone, "v5"]
        pairs = clustered_pairs(v4, v5)
        win = paired_interval(pairs, average_win_difference, plan["bootstrap"])
        entry = {"stage": stage, "rival": rival, "milestone_m": milestone,
                 "v4": metrics(v4), "v5": metrics(v5), "v5_minus_v4_win_rate": win,
                 "win_conclusion": win_conclusion(win["interval_95"], plan["win_rate_margin"], stage)}
        if stage == "cenote":
            entry["v5_minus_v4_grabs_per_opportunity"] = paired_interval(
                pairs, lambda p: rate_difference(p, "opportunities_grabbed", "opportunities"), plan["bootstrap"]
            )
            entry["v5_minus_v4_hits_per_launch"] = paired_interval(
                pairs, lambda p: rate_difference(p, "throws_with_hit", "throws"), plan["bootstrap"]
            )
            sample = plan["minimum_aiming_sample"]
            entry["aiming_sample_insufficient"] = (
                min(entry[b]["throws"] for b in ("v4", "v5")) < sample["throws_per_branch"] or
                sum(entry[b]["throws_with_hit"] for b in ("v4", "v5")) < sample["hits_combined"]
            )
        results.append(entry)
    return {
        "comparisons": results,
        "cenote_reference": {
            rival: metrics(groups["cenote", rival, -1, "referencia"]) for rival in plan["rivals"]
        },
        "perturbation": perturbation(rows, plan),
    }


def run_locked(args):
    plan = load_json(args.plan)
    if plan.get("version") != 1:
        raise ValueError("Versión de protocolo desconocida.")
    manifest = load_json(args.models)
    rounds = list(cases(plan, args.milestones))
    missing = {item.role for item in rounds} - manifest.keys()
    if missing:
        raise ValueError(f"Faltan modelos en el manifiesto: {sorted(missing)}")
    player = args.player.resolve()
    assembly = player.parent.parent / "Resources/Data/Managed/Assembly-CSharp.dll"
    resources = player.parent.parent / "Resources/Data/resources.assets"
    fingerprints = {
        "player": sha256(player),
        "assembly": sha256(assembly),
        "resources": sha256(resources),
        "resource_data": sha256(resources.with_suffix(".assets.resS")),
        "plan": sha256(args.plan),
        "models": sha256(args.models),
        "evaluator": sha256(Path(__file__)),
        "milestones": list(args.milestones),
    }
    write_json(args.output / "inputs.json", fingerprints, frozen=True)
    rows = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for row in pool.map(lambda item: run_round(item, player, args.output, plan, fingerprints), rounds):
            rows.append(row)
            if len(rows) % 50 == 0 or len(rows) == len(rounds):
                print(f"{len(rows)}/{len(rounds)} rondas verificadas", flush=True)
    if len({tuple(asdict(item).values()) for item in rounds}) != len(rows):
        raise ValueError("El tamaño de la muestra no coincide con el plan.")
    with (args.output / "rondas.csv").open("w", newline="", encoding="utf-8") as handle:
        table = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        table.writeheader()
        table.writerows(dict(row, initial_props=json.dumps(row["initial_props"]),
                             per_object=json.dumps(row["per_object"])) for row in rows)
    results = summarize(rows, plan)
    write_json(args.output / "resumen.json", {**results, "inputs": fingerprints})
    video = plan["video"]
    scene = [
        row for row in rows if row["stage"] == video["stage"] and row["rival"] == video["rival"] and
        row["milestone_m"] == video["milestone_m"] and row["side"] == video["side"] and
        row["match_seed"] == video["match_seed"] and row["placement_seed"] == video["placement_seed"]
    ]
    if scene:
        write_json(args.output / "video.json", {"scenario": video, "rounds": scene})


def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / ".lock").open("a", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError(f"Ya hay una evaluación activa en {args.output}.") from error
        run_locked(args)


def capture(args):
    plan = load_json(args.plan)
    scenario = plan["video"]
    output = args.output.resolve()
    if output.suffix.lower() != ".mp4" or output.exists():
        raise ValueError("--output debe señalar un MP4 nuevo.")
    output.parent.mkdir(parents=True, exist_ok=True)
    captures = Path(mkdtemp(prefix="captura-v4-v5-", dir=output.parent))
    results = []
    for branch in ("v4", "v5"):
        case = Round(branch=branch, **scenario)
        destination = captures / branch
        destination.mkdir()
        frames = destination / "frames"
        events_file, unity_log = destination / "events.jsonl", destination / "unity.log"
        command = unity_command(case, args.player.resolve(), events_file, unity_log, plan, frames)
        subprocess.run(command, check=True, timeout=900, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        row = parse_round(read_events(events_file), case, plan)
        results.append(row)
        print(f"Captura {branch.upper()} completada en {destination}", flush=True)
    # Reuse the normal pair-layout verification for a single seat as well.
    if results[0]["initial_props"] != results[1]["initial_props"] or any(
        abs(results[0][f"start_{axis}"] - results[1][f"start_{axis}"]) > .001 for axis in "xz"
    ):
        raise ValueError(f"Las capturas no usaron el mismo inicio: {captures}")

    comparison = {}
    if args.results:
        scored = load_json(args.results / "video.json")
        if scored["scenario"] != scenario:
            raise ValueError("La evaluación de referencia se tomó con otro escenario.")
        for row in results:
            original = next(item for item in scored["rounds"] if item["branch"] == row["branch"])
            properties = ("initial_props", "start_x", "start_z", "outcome", "seconds", "grabs", "throws",
                          "hits", "object_ko")
            comparison[row["branch"]] = {key: row[key] == original[key] for key in properties}
    encoder = Path(__file__).with_name("encode_object_input_movie.swift")
    title = f"Cenote  ·  CPU difícil  ·  semilla {scenario['match_seed']}  ·  lado {scenario['side']}"
    subprocess.run(["/usr/bin/swift", str(encoder), str(captures / "v4/frames"),
                    str(captures / "v5/frames"), str(output), title], check=True, timeout=600)
    write_json(output.with_suffix(".json"), {
        "scenario": scenario, "capture_rounds": results, "same_as_scored_fields": comparison,
        "native_captures": str(captures),
    })
    print(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser("freeze", help="Guardar el plan antes de observar resultados.")
    freeze.add_argument("--output", type=Path, required=True)
    setup = commands.add_parser("stage-models", help="Copiar los ONNX a un proyecto de compilación aislado.")
    setup.add_argument("--run", type=Path, required=True)
    setup.add_argument("--project", type=Path, required=True)
    setup.add_argument("--manifest", type=Path, required=True)
    setup.add_argument("--reference", type=Path, default=REFERENCE)
    benchmark = commands.add_parser("run", help="Ejecutar la evaluación headless desde el plan congelado.")
    benchmark.add_argument("--plan", type=Path, required=True)
    benchmark.add_argument("--models", type=Path, required=True)
    benchmark.add_argument("--player", type=Path, required=True)
    benchmark.add_argument("--output", type=Path, required=True)
    benchmark.add_argument("--jobs", type=int, default=4)
    video = commands.add_parser("capture", help="Grabar el vídeo nativo de la pareja fijada a 5 M.")
    video.add_argument("--plan", type=Path, required=True)
    video.add_argument("--player", type=Path, required=True)
    video.add_argument("--output", type=Path, required=True)
    video.add_argument("--results", type=Path)
    for command in (setup, benchmark):
        command.add_argument("--milestones", nargs="+", type=int, choices=MILESTONES, default=MILESTONES)
    args = parser.parse_args()
    if args.command == "freeze":
        write_json(args.output, protocol(), frozen=True)
    elif args.command == "stage-models":
        stage_models(args)
    elif args.command == "capture":
        capture(args)
    else:
        if not 1 <= args.jobs <= 6 or len(set(args.milestones)) != len(args.milestones):
            parser.error("Usa de 1 a 6 simuladores y selecciona hitos únicos.")
        run(args)


if __name__ == "__main__":
    main()
