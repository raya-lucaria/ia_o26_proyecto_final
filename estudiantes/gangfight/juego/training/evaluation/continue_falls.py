"""Post-training paired evaluation and recovery bank for the V6 continuation."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import itertools
import json
import shlex
from pathlib import Path
import subprocess

import duel_rewards as duel
import object_input as paired
from evaluate import read_events


VALIDATION = (335001, 335051)
TEST = (337001, 337101)
CONFIRMATION = (336001, 336101)
DEVELOPMENT = (339001, 339011)
RECOVERY = (338001, 338026)
CUTS = (0, 2_000_000, 5_000_000, 10_000_000, 20_000_000, 30_000_000)
RIVALS = ("brawler:3", "genetic:Duelo")
MAPS = ("plataforma", "cenote")
THROW = 1.08
FALL_FIELDS = ("fall_eligible", "fall_reason", "fall_credit", "last_pressure", "pressure_age_ticks",
               "terminal_reward", "fall_charge_hypothetical", "fall_charge_applied")


def case(cut, stage, rival, seed, side):
    return duel.Duel(stage, rival, "completa", 41, cut, seed, side, 10_000_000 + seed)


def parse_round(events, match, plan):
    row = duel.parse_round(events, match, plan)
    finish, = (event for event in events if event["type"] == "duel_round")
    row.update({key: finish[key] for key in FALL_FIELDS})
    if row["fall_charge_applied"]:
        raise ValueError("La evaluación mide el cargo hipotético.")
    row["fast_loss"] = row["outcome"] == "loss" and row["seconds"] <= 10
    row["pressured_fall"] = row["own_fall"] and (
        row["fall_credit"] not in (None, -1) or
        row["pressure_age_ticks"] is not None and row["pressure_age_ticks"] <= 200 or
        row["fall_reason"] in ("ko", "held"))
    return row


def play_suite(run, name, player, manifest, plan, cuts, seeds, crosses=None):
    directory = run / name
    directory.mkdir(exist_ok=True)
    crosses = crosses or tuple(itertools.product(MAPS, RIVALS))
    compiled = paired.sha256(player)
    fingerprints = {
        name: hashlib.sha256(json.dumps((compiled, entry, plan, "fall-classifier-v1"), sort_keys=True).encode()).hexdigest()
        for name, entry in manifest.items()
    }
    matches = (case(cut, stage, rival, seed, side)
               for cut, (stage, rival), seed, side in itertools.product(cuts, crosses, range(*seeds), (0, 1)))

    def play(match):
        extra = (*duel.unity_profile("completa"), "--gf-track-duel-falls")
        return paired.run_round(match, player, directory, plan, fingerprints[match.role.split(":")[1]],
                                parser=parse_round, extra_args=extra)

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(play, matches))
    save_rows(directory / "rondas.csv", rows)
    return rows


def save_rows(path, rows):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def aggregates(rows):
    result = duel.metrics(rows)
    result["eligible_falls"] = sum(r["fall_eligible"] for r in rows)
    result["pressured_falls"] = sum(r["pressured_fall"] for r in rows)
    result["fall_reasons"] = dict(Counter(r["fall_reason"] for r in rows if r["own_fall"]))
    return result


def summaries(rows):
    per_case = defaultdict(list)
    for row in rows:
        cut = str(row["cutoff"])
        per_case[cut, "global"].append(row)
        per_case[cut, f'{row["stage"]}/{row["rival"]}'].append(row)
    results = defaultdict(dict)
    for (cut, name), subset in per_case.items():
        results[cut][name] = aggregates(subset)
    return dict(results)


def differences(rows, candidate, plan, cross=None):
    pairs = defaultdict(dict)
    for row in rows:
        location = (row["stage"], row["rival"])
        if cross is not None and location != cross:
            continue
        group = pairs[row["match_seed"]]
        key = (location, row["side"], row["cutoff"])
        if key in group:
            raise ValueError(f"Duplicado en los pares de evaluación: {row}")
        group[key] = row
    expected = (2 if cross else 8)
    blocks = []
    for group in pairs.values():
        if len(group) != 2 * expected:
            raise ValueError("Bloque de semilla incompleto.")
        pairs_for_seed = [(r, group[location, side, candidate])
                          for (location, side, cut), r in group.items() if cut == 0]
        blocks.append((expected, *(sum(int(b[key]) - int(a[key]) for a, b in pairs_for_seed)
                                    for key in ("win", "fall_eligible", "own_fall"))))
    return {label: paired.paired_interval(blocks, lambda sample, i=i:
            sum(block[i] for block in sample) / sum(block[0] for block in sample), plan["bootstrap"])
            for i, label in enumerate(("wins", "eligible", "own_fall"), 1)}


def compare(rows, candidate, plan):
    compare_rows = [{**row, "win": row["outcome"] == "win"} for row in rows if row["cutoff"] in (0, candidate)]
    result = dict(global_changes=differences(compare_rows, candidate, plan), crosses={})
    for scope in itertools.product(MAPS, RIVALS):
        if any((r["stage"], r["rival"]) == scope for r in compare_rows):
            result["crosses"]["/".join(scope)] = differences(compare_rows, candidate, plan, cross=scope)
    baseline = [r["fall_eligible"] for r in compare_rows if r["cutoff"] == 0]
    trained = [r["fall_eligible"] for r in compare_rows if r["cutoff"] == candidate]
    base_count, trained_count = sum(baseline), sum(trained)
    result["eligible_relative_reduction"] = (
        1 - (trained_count / len(trained)) / (base_count / len(baseline)) if base_count else None)
    result["eligible_counts"] = [[base_count, len(baseline)], [trained_count, len(trained)]]
    return result


def decision(data):
    global_changes = data["global_changes"]
    win = global_changes["wins"]
    platform = data["crosses"]["plataforma/brawler:3"]["wins"]
    falls = global_changes["eligible"]
    reduction = data["eligible_relative_reduction"]
    scope = None
    if platform["interval_95"][1] < 0:
        return "conservar", "Regresión clara en Plataforma contra CPU difícil.", None
    if platform["value"] <= -.05 and platform["interval_95"][1] >= 0:
        scope = [("plataforma", "brawler:3")]
        return "ampliar", "Caída de al menos 5 pp en Plataforma contra CPU difícil con incertidumbre.", scope
    if win["value"] < 0:
        if win["interval_95"][0] <= -.05 and win["interval_95"][1] >= 0:
            return "ampliar", "El intervalo global admite una pérdida relevante.", scope
        return "conservar", "La tasa de victorias global observada bajó.", None
    if win["interval_95"][0] <= -.05:
        return "ampliar", "El intervalo global admite una pérdida relevante.", scope
    if reduction is None or falls["interval_95"][1] >= 0:
        return "ampliar", "La reducción de caídas elegibles sigue abierta.", scope
    if reduction < .25 or global_changes["own_fall"]["value"] >= 0:
        return "conservar", "La reducción observada de caídas queda por debajo del criterio.", None
    return "promover", "Se alcanzaron los criterios de victorias y caídas.", None


def recovery_round(player, directory, role, seed, side, condition, settings, scripted=False):
    directory.mkdir(parents=True, exist_ok=True)
    events = directory / "events.jsonl"
    if not events.is_file():
        args = [str(player), "-batchmode", "-nographics", "-job-worker-count", "1", "-logFile", str(directory/"unity.log"),
                "--gf-mode", "evaluate", "--gf-roles", f"{role},passive", "--gf-stage", "plataforma",
                "--gf-brawl", "--gf-timeout", "45", "--gf-throw-multiplier", str(THROW),
                "--gf-fan", "0", "--gf-duel-reward", "completa", "--gf-events", str(events),
                "--gf-seed", str(seed), "--gf-seat-offset", str(side), "--gf-edge-recovery", condition]
        for key, value in settings.items():
            args.extend(("--gf-edge-" + key.replace("_", "-"), str(value)))
        if scripted:
            args.append("--gf-edge-script")
        subprocess.run(args, check=True, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    row, = (event for event in read_events(events) if event["type"] == "edge_recovery")
    return row


def calibrate(player, output):
    bank = output / "banco-recuperacion.json"
    if bank.is_file():
        return paired.load_json(bank)
    calibrated = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode, velocities in (("free", ((.10, 2., 0), (.25, 2.4, 0), (.05, 1.5, 0), (.1, 2.8, 0), (.2, 3.2, 0))),
                                 ("impulse", ((.25, .75, 1.8), (.35, 1., 2.4), (.1, .5, 1.6), (.2, .8, 2.), (.35, .5, 1.5)))):
            for index, (inset, speed, impulse) in enumerate(velocities):
                params = dict(inset=inset, speed=speed, impulse=impulse, impulse_tick=0)

                def sample(task):
                    seed, side, scripted = task
                    directory = output / "calibracion" / mode / str(index) / f"{seed}-{side}-{int(scripted)}"
                    return scripted, recovery_round(player, directory, "passive", seed, side, mode, params, scripted)

                trials = list(pool.map(sample, itertools.product(range(DEVELOPMENT[0], DEVELOPMENT[0]+2), (0, 1), (False, True))))
                if not all((row["result"] == "recovered") == scripted for scripted, row in trials):
                    continue
                trials = list(pool.map(sample, itertools.product(range(*DEVELOPMENT), (0, 1), (False, True))))
                if all((row["result"] == "recovered") == scripted and row["result"] != "invalid"
                       for scripted, row in trials):
                    calibrated[mode] = dict(settings=params, reference_recovered=20, passive_recovered=0)
                    break
            else:
                raise RuntimeError(f"El banco de desarrollo no separó control activo y pasivo en {mode}.")
    data = dict(conditions=calibrated, development=list(range(*DEVELOPMENT)), reserved=list(range(*RECOVERY)),
                inset_success=.75, deadline_ticks=250, stable_ticks=25,
                start="X desde el borde; Z uniforme de -1 a 1 por semilla, espejado; frente al centro; altura de spawn")
    paired.write_json(bank, data, frozen=True)
    return data


def measure_recovery(run, player, bank, cuts):
    def measure(item):
        cut, seed, side, condition = item
        role = case(cut, "plataforma", "passive", seed, side).role
        directory = run / "recuperacion" / str(cut) / condition / f"{seed}-{side}"
        row = recovery_round(player, directory, role, seed, side, condition, bank["conditions"][condition]["settings"])
        return dict(cutoff=cut, **row)

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(measure, itertools.product(cuts, bank["reserved"], (0, 1), bank["conditions"])))
    save_rows(run / "recuperacion/rondas.csv", rows)
    results = {str(cut): {m: dict(Counter(r["result"] for r in rows if r["cutoff"] == cut and r["condition"] == m))
                          for m in bank["conditions"]} for cut in cuts}
    paired.write_json(run / "recuperacion/resumen.json", results)
    return results


def evaluate(run, unity):
    experiment = paired.load_json(run / "plan.json")
    plan = paired.load_json(run / experiment["evaluation"])
    status = paired.load_json(run / "estado.json")
    checkpoint = status["stages"]["completa-s41"].get("final", 0)
    if checkpoint < experiment["target"]:
        raise RuntimeError("La evaluación se abre al alcanzar +30 M.")
    plan.update(opportunity=paired.protocol()["opportunity"], perturbation=paired.protocol()["perturbation"])
    output = run / "evaluacion"
    output.mkdir(exist_ok=True)
    player, manifest = duel.build_player(run, "continuacion", output, [("completa", 41, cut) for cut in CUTS], experiment, unity)
    validation = play_suite(run, "validacion", player, manifest, plan, CUTS, VALIDATION)
    val_summary = summaries(validation)
    candidate = max(CUTS[1:], key=lambda cut: (val_summary[str(cut)]["global"]["win_rate"], -cut))
    paired.write_json(run / "validacion/resumen.json", val_summary)
    paired.write_json(run / "seleccion.json",
                      dict(cut=candidate, validation_sha256=paired.sha256(run/"validacion/rondas.csv")), frozen=True)
    test = play_suite(run, "prueba", player, manifest, plan, (0, candidate), TEST)
    paired.write_json(run / "prueba/resumen.json", summaries(test))
    primary = compare(test, candidate, plan)
    resolution, why, scope = decision(primary)
    expanded = confirmation = None
    if resolution == "ampliar":
        additional = play_suite(run, "confirmacion", player, manifest, plan, (0, candidate), CONFIRMATION, scope)
        paired.write_json(run / "confirmacion/resumen.json", summaries(additional))
        if scope is None:
            confirmation = compare(additional, candidate, plan)
            expanded = compare([*test, *additional], candidate, plan)
        else:
            platform = "plataforma/brawler:3"
            def cross_changes(rows):
                marked = [{**r, "win": r["outcome"] == "win"} for r in rows]
                return differences(marked, candidate, plan, scope[0])
            confirmation = {platform: cross_changes(additional)}
            expanded = {**primary, "crosses": {**primary["crosses"], platform: cross_changes([*test, *additional])}}
        resolution, why, _ = decision(expanded)
    bank = paired.load_json(run / "banco-recuperacion.json")
    recovery = measure_recovery(run, player, bank, sorted({0, candidate, CUTS[-1]}))
    paired.write_json(output/"resultado.json", dict(candidate=candidate, actual_final_step=checkpoint, primary=primary,
                      confirmation=confirmation, expanded=expanded, recovery=recovery, decision=resolution, reason=why,
                      training_mix=duel.distribution(run)))
    (run/"resumen.md").write_text(final_report(
        run, checkpoint-experiment["origin"], checkpoint, candidate,
        val_summary[str(CUTS[-1])]["global"]["wins"], primary, expanded, scope, resolution, why))


def comparison_sentence(label, results):
    win = results["global_changes"]["wins"]
    low, high = win["interval_95"]
    relative = results["eligible_relative_reduction"]
    reduction = "indeterminada" if relative is None else f"{100*relative:.2f} %"
    return (f"{label} dio **{100*win['value']:+.2f} pp** en victorias "
            f"con IC del 95 % de {100*low:+.2f} a {100*high:+.2f} pp "
            f"y una reducción relativa de caídas elegibles de **{reduction}**.")


def final_report(run, additional, checkpoint, candidate, final_wins, primary, expanded, scope, resolution, why):
    sections = [
        "# GangFight · continuación de Recompensa completa",
        f"Se entrenaron **{additional:,} decisiones nuevas**, hasta el paso {checkpoint:,}.",
        f"El candidato seleccionado fue **+{candidate//1_000_000} M**. El hito +30 M ganó "
        f"**{final_wins}/400** en validación.",
        comparison_sentence("La prueba reservada", primary),
    ]
    if expanded is not None and scope is None:
        sections.append(comparison_sentence("La prueba reservada junto con la confirmación", expanded))
    elif expanded is not None:
        win = expanded["crosses"]["plataforma/brawler:3"]["wins"]
        low, high = win["interval_95"]
        sections.append("Con la confirmación en Plataforma contra CPU difícil, la diferencia de victorias "
                        f"en ese cruce fue de **{100*win['value']:+.2f} pp** con IC del 95 % de "
                        f"{100*low:+.2f} a {100*high:+.2f} pp.")
    sections.extend([
        f"**Decisión · {resolution}.** {why}",
        "[Validación por cruce](validacion/resumen.json) · [Prueba por cruce](prueba/resumen.json) · "
        "[Recuperación de borde](recuperacion/resumen.json) · [Comparación e intervalos](evaluacion/resultado.json)",
        "Reanudación operativa desde el checkpoint conservado mediante "
        f"`.venv/bin/python training/benchmarks/continue_falls_run.py resume {shlex.quote(str(run))}`.",
    ])
    return "\n\n".join(sections) + "\n"
