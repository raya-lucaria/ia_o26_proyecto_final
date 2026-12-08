"""Estrategia (b): algoritmo genetico sobre los numeros de una politica de reglas.

Genoma y politica: ver `politica.py` (18 genes, incluido el ritmo de decision;
rafagas de 0 a 6 ordenes segun lo que haga falta). Poblacion inicial aleatoria.

Protocolo, el mismo de `rl/`:
  - Aptitud en semillas de entrenamiento (0-899): en cada generacion se sortean
    K semillas, las mismas para todos los individuos (comparacion justa) y
    distintas en cada generacion (para no sobreajustar a unas cuantas). La
    elite tambien se reevalua, asi que un individuo con suerte no se perpetua.
  - Cada generacion, el mejor se evalua en validacion (2000-2031). Si supera
    el record (mas escapes y, a igualdad, mayor mediana) se guarda en el acto.
  - Al terminar, prueba (1000-1031) una sola vez: el record y el mejor de la
    ultima generacion contra los mejores heuristicos y el agente C.

Aptitud = promedio de (dias sobrevividos + bono por cada anio completo): la
misma meta de la estrategia (a). Los dias se topan en el horizonte.

Uso (desde estudiantes/dwarf_fortress/):
    python3 ga/evolucion.py --out ga/runs/principal
    python3 ga/evolucion.py --out ga/runs/principal --reanudar   # tras un corte
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for _p in (str(AQUI.parent / "rl"), str(AQUI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import trabajo  # noqa: E402
from evaluar_ga import evaluar_en_prueba  # noqa: E402
from politica import aleatorio, cruzar, describir, mutar, reparar  # noqa: E402
from stats import summarize  # noqa: E402

TRAIN_SEEDS = range(0, 900)
VAL_SEEDS = list(range(2000, 2032))
DAYS_PER_YEAR = 336


def aptitud(dias, bono: float) -> float:
    return sum(d + bono * (d // DAYS_PER_YEAR) for d in dias) / len(dias)


def torneo(pob, apt, rng, k):
    idx = rng.sample(range(len(pob)), k)
    return pob[max(idx, key=apt.__getitem__)]


def criar(pob, apt, rng, a):
    """Elitismo + torneo + cruce uniforme + mutacion gaussiana."""
    orden = sorted(range(len(pob)), key=lambda i: -apt[i])
    nueva = [dict(pob[i]) for i in orden[:a.elite]]
    while len(nueva) < a.poblacion:
        p1, p2 = torneo(pob, apt, rng, a.torneo), torneo(pob, apt, rng, a.torneo)
        hijo = cruzar(p1, p2, rng) if rng.random() < a.prob_cruce else dict(p1)
        nueva.append(mutar(hijo, rng, a.prob_mutacion, a.escala_mutacion))
    return nueva


def limite_epoch(valor: str) -> float:
    """'HH:MM' -> proxima vez que el reloj marque esa hora; un numero -> epoch."""
    if ":" not in valor:
        return float(valor)
    from datetime import datetime, timedelta
    h, m = (int(x) for x in valor.split(":"))
    ahora = datetime.now()
    t = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
    return (t if t > ahora else t + timedelta(days=1)).timestamp()


def guardar_json(path: Path, obj) -> None:
    """Escritura atomica: un corte a la mitad no deja un archivo roto."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    os.replace(tmp, path)


def main() -> None:
    p = argparse.ArgumentParser(description="Algoritmo genetico (estrategia b)")
    p.add_argument("--poblacion", type=int, default=40)
    p.add_argument("--generaciones", type=int, default=40)
    p.add_argument("--semillas-gen", type=int, default=16,
                   help="semillas de entrenamiento por generacion")
    p.add_argument("--elite", type=int, default=2)
    p.add_argument("--torneo", type=int, default=3)
    p.add_argument("--prob-cruce", type=float, default=0.9)
    p.add_argument("--prob-mutacion", type=float, default=0.15, help="por gen")
    p.add_argument("--escala-mutacion", type=float, default=0.15,
                   help="desviacion del salto, como fraccion del rango del gen")
    p.add_argument("--bono-anual", type=float, default=200.0)
    p.add_argument("--escenario", default="combined_scarcity")
    p.add_argument("--dificultad", default="hard")
    p.add_argument("--anios", type=float, default=10.0)
    p.add_argument("--procesos", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    p.add_argument("--semilla", type=int, default=0, help="semilla del propio AG")
    p.add_argument("--reanudar", action="store_true",
                   help="seguir desde progreso.json (con los mismos argumentos)")
    p.add_argument("--sin-prueba", action="store_true",
                   help="no evaluar en prueba al terminar")
    p.add_argument("--hasta", default=None,
                   help="HH:MM (o epoch): no empezar una generacion que no termine antes")
    p.add_argument("--poblacion-inicial", default=None,
                   help="JSON con una lista de genomas para sembrar la poblacion "
                        "(si faltan, se completa al azar)")
    p.add_argument("--out", default=str(AQUI / "runs" / "principal"))
    a = p.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    prog_path = out / "progreso.json"
    tope = int(round(a.anios * DAYS_PER_YEAR))
    rng = random.Random(a.semilla)
    historia, record, gen0, mejor = [], None, 0, None

    if a.reanudar and prog_path.exists():
        prog = json.loads(prog_path.read_text())
        s = prog["rng"]
        rng.setstate((s[0], tuple(s[1]), s[2]))
        historia, record, gen0 = prog["historia"], prog["record"], prog["gen"]
        apt = prog["aptitudes"]
        mejor = prog["poblacion"][max(range(len(apt)), key=apt.__getitem__)]
        pob = criar(prog["poblacion"], apt, rng, a)
        print(f"reanudando tras la generacion {gen0}", flush=True)
    elif a.poblacion_inicial:
        sem = [reparar(g) for g in json.loads(Path(a.poblacion_inicial).read_text())]
        sem = sem[:a.poblacion]
        pob = sem + [aleatorio(rng) for _ in range(a.poblacion - len(sem))]
        print(f"poblacion sembrada con {len(sem)} genomas de {a.poblacion_inicial}", flush=True)
    else:
        pob = [aleatorio(rng) for _ in range(a.poblacion)]
    limite = limite_epoch(a.hasta) if a.hasta else None
    dur_gen = (historia[-1]["segundos"] - historia[-2]["segundos"]
               if len(historia) >= 2 else None)

    print(f"{a.escenario}/{a.dificultad} enemies=off horizonte={tope}d  "
          f"poblacion={a.poblacion} generaciones={a.generaciones} "
          f"semillas/gen={a.semillas_gen} procesos={a.procesos}", flush=True)
    print("semillas: entrenamiento 0-899, validacion 2000-2031, prueba 1000-1031 "
          "(una sola vez, al final)", flush=True)

    t0 = time.time() - (historia[-1]["segundos"] if historia else 0.0)
    K = a.semillas_gen
    with Pool(a.procesos, initializer=trabajo.iniciar,
              initargs=(a.escenario, a.dificultad, a.anios)) as pool:
        ultima = gen0
        for gen in range(gen0 + 1, a.generaciones + 1):
            ahora = time.time()
            if limite is not None and (ahora > limite or (
                    dur_gen is not None and ahora + 1.5 * dur_gen > limite)):
                print(f"alto antes de la generacion {gen}: no terminaria antes del "
                      f"limite ({time.strftime('%H:%M', time.localtime(limite))})", flush=True)
                break
            t_gen = ahora
            semillas = rng.sample(TRAIN_SEEDS, K)
            dias = pool.map(trabajo.episodio,
                            [("ga", g, s) for g in pob for s in semillas], chunksize=1)
            dias_ind = [dias[i * K:(i + 1) * K] for i in range(len(pob))]
            apt = [aptitud(d, a.bono_anual) for d in dias_ind]
            im = max(range(len(pob)), key=apt.__getitem__)
            mejor = pob[im]

            val = pool.map(trabajo.episodio,
                           [("ga", mejor, s) for s in VAL_SEEDS], chunksize=1)
            sv = summarize(val, tope)
            esc_train = sum(d >= tope for d in dias_ind[im])
            ritmos = Counter(g["ritmo"] for g in pob).most_common(3)
            seg = time.time() - t0
            historia.append({"gen": gen, "apt_mejor": apt[im],
                             "apt_media": sum(apt) / len(apt),
                             "esc_train_mejor": esc_train, "ritmo_mejor": mejor["ritmo"],
                             "ritmos": ritmos, "val": sv, "segundos": seg})
            print(f"gen {gen:3d}  apt mejor {apt[im]:6.0f} media {sum(apt) / len(apt):6.0f}"
                  f"  esc(train) {esc_train:2d}/{K}  ritmo {mejor['ritmo']:2d}"
                  f"  ritmos {' '.join(f'{r}x{n}' for r, n in ritmos):14s}"
                  f"  VAL med {sv['median']:5.0f}d esc {sv['capped']:2d}/{len(val)}"
                  f"  {seg:7.0f}s", flush=True)

            if record is None or (sv["capped"], sv["median"]) > (
                    record["val"]["capped"], record["val"]["median"]):
                antes = record
                record = {"gen": gen, "genoma": mejor, "val": sv, "val_dias": val,
                          "apt_train": apt[im]}
                guardar_json(out / "mejor.json", record)
                if antes:
                    print(f"*** NUEVO RECORD en gen {gen}: esc {sv['capped']}/{len(val)}, "
                          f"mediana {sv['median']:.0f}d  (antes: esc "
                          f"{antes['val']['capped']}/{len(val)}, mediana "
                          f"{antes['val']['median']:.0f}d en gen {antes['gen']})"
                          f"  -> mejor.json", flush=True)
                else:
                    print(f"*** primer record en gen {gen}: esc {sv['capped']}/{len(val)}, "
                          f"mediana {sv['median']:.0f}d -> mejor.json", flush=True)

            guardar_json(prog_path, {"args": vars(a), "gen": gen, "poblacion": pob,
                                     "aptitudes": apt, "semillas": semillas,
                                     "rng": list(rng.getstate()), "historia": historia,
                                     "record": record})
            ultima, dur_gen = gen, time.time() - t_gen
            if gen < a.generaciones:
                pob = criar(pob, apt, rng, a)

        if record is None:
            print("no hay record: no corrio ninguna generacion")
            return
        print(f"\nrecord (gen {record['gen']}, elegido en validacion):\n"
              f"{describir(record['genoma'])}", flush=True)
        if not a.sin_prueba:
            genomas = {f"AG record (gen {record['gen']})": record["genoma"],
                       f"AG ultima gen ({ultima})": mejor}
            res = evaluar_en_prueba(pool, genomas, tope)
            res["genomas"] = genomas
            guardar_json(out / "resultado.json", res)
            print(f"\nartefactos en {out}/", flush=True)


if __name__ == "__main__":
    main()
