"""Análisis global de los genéticos: contra los demás bots y todos contra todos, con estadísticas de cómo pierden."""
import argparse
import itertools
import json
import sys
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor, as_completed
from math import sqrt
from pathlib import Path

CANDIDATES = ["genetic:Duelo", "genetic:Grupo", "genetic:S45g400", "genetic:S46g300", "genetic:S47g025",
              "genetic:S47g100", "genetic:S48g186", "genetic:S48g230", "genetic:S48g800sin"]
MATCHUPS = {
    "brawler:1": ["brawler:1"],
    "brawler:2": ["brawler:2"],
    "brawler:3": ["brawler:3"],
    "NN_V5_10M": ["model5:NN_V5_10M"],
    "jaguar": ["jaguar"],
    "grupo de 3": ["brawler:2", "brawler:3"],
    "grupo de 4": ["brawler:2", "brawler:3", "model5:NN_V5_10M"],
    "grupo con Jaguar": ["jaguar", "brawler:3", "model5:NN_V5_10M"],
}
STATS = ["noqueado", "eliminado", "cayo_solo", "noqueos", "lanzados", "eliminaciones", "ko_fuera", "ko_lanza_fuera"]


def combos(path, me=0):
    """Lógica de CombatTracker para el asiento `me`, más cómo termina su ronda (noqueado, eliminado, cayó solo)."""
    ko, throw = {}, {}
    c = dict.fromkeys(STATS, 0)
    for line in open(path, encoding="utf-8"):
        e = json.loads(line)
        t, tick, slot, other = e["type"], e.get("tick", 0), e.get("slot", -1), e.get("other", -1)
        if t == "ko" and slot == me:
            c["noqueado"] += 1
        elif t == "ko" and other == me and slot != me:
            c["noqueos"] += 1; ko[slot] = tick
        elif t == "throw" and slot == me and other >= 0 and other != me:
            c["lanzados"] += 1
            if tick - ko.get(other, -10**9) <= 150: throw[other] = tick
        elif t == "elimination" and slot == me:
            c["eliminado"] += 1
            if other < 0 or other == me: c["cayo_solo"] += 1
        elif t == "elimination" and other == me:
            c["eliminaciones"] += 1
            if tick - throw.get(slot, -10**9) <= 150: c["ko_lanza_fuera"] += 1
            elif tick - ko.get(slot, -10**9) <= 200: c["ko_fuera"] += 1
    return c


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--repo", type=Path, required=True)
    cli.add_argument("--player", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--rounds", type=int, default=75)
    cli.add_argument("--jobs", type=int, default=10)
    cli.add_argument("--seed", type=int, default=777001)
    cli.add_argument("--only", help="corre solo las rondas de este candidato y las agrega a analisis.json")
    a = cli.parse_args()
    sys.path.insert(0, str(a.repo / "training" / "evaluation"))
    import evaluate  # noqa: E402

    def args_for(roles, out):
        out.mkdir(parents=True, exist_ok=True)
        return Namespace(player=a.player.resolve(), roles=roles, output=out, seed=a.seed, fan=0,
                         half_size=5 * sqrt(1.5), timeout=60, process_timeout=240, record=False,
                         zero_simulations=32, brawl=True)

    jobs = []  # (tipo, candidato, enfrentamiento, args, número)
    for c in CANDIDATES:
        for m, rivals in MATCHUPS.items():
            roles = [c] + rivals
            args = args_for(roles, a.output / "bots" / c[8:] / m.replace(" ", "_").replace(":", ""))
            jobs += [("bots", c, m, args, n) for n in range(a.rounds - a.rounds % len(roles))]
    for x, y in itertools.combinations(CANDIDATES, 2):
        args = args_for([x, y], a.output / "duelos" / f"{x[8:]}-vs-{y[8:]}")
        jobs += [("duelos", x, y, args, n) for n in range(a.rounds - a.rounds % 2)]

    if a.only:
        jobs = [j for j in jobs if a.only in (j[1], j[2])]

    bots = {c: {m: dict(ganadas=0, jugadas=0, tiempo_agotado=0, **dict.fromkeys(STATS, 0)) for m in MATCHUPS}
            for c in CANDIDATES}
    duels = {}
    failures = done = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        futures = {pool.submit(evaluate.run_round, j[3], j[4]): j for j in jobs}
        for future in as_completed(futures):
            kind, c, m, args_, number = futures[future]
            done += 1
            try:
                record = future.result()
            except Exception as error:
                failures += 1
                print(f"FALLA {kind} {c} {m}: {error}", flush=True)
                continue
            events = args_.output / f"round-{number:04d}.jsonl"
            if kind == "bots":
                cell = bots[c][m]
                cell["ganadas"] += record["winner"] == 0
                cell["jugadas"] += 1
                cell["tiempo_agotado"] += record["outcome"] == "timeout"
                for k, v in combos(events).items():
                    cell[k] += v
            else:
                d = duels.setdefault(f"{c[8:]}|{m[8:]}", dict(a=0, b=0, empate=0, jugadas=0))
                d["jugadas"] += 1
                d["a" if record["winner"] == 0 else "b" if record["winner"] == 1 else "empate"] += 1
            if done % 250 == 0:
                print(f"{done}/{len(jobs)} rondas", flush=True)

    for c in bots.values():
        for cell in c.values():
            n = max(1, cell["jugadas"])
            cell["tasa"] = cell["ganadas"] / n
            cell["wilson_95"] = evaluate.wilson(cell["ganadas"], n)
    if a.only:  # agrega lo nuevo al análisis existente
        old = json.loads((a.output / "analisis.json").read_text(encoding="utf-8"))
        old["bots"][a.only] = bots[a.only]
        old["duelos"].update(duels)
        old["rondas"] += len(jobs); old["fallas"] += failures
        bots, duels, jobs, failures = old["bots"], old["duelos"], range(old["rondas"]), old["fallas"]
    report = {"rondas": len(jobs), "fallas": failures, "rondas_por_enfrentamiento": a.rounds, "bots": bots,
              "duelos": duels}
    (a.output / "analisis.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"fallas": failures}))


if __name__ == "__main__":
    main()
