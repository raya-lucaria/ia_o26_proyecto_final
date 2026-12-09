"""Corre los agentes del proyecto en el simulador. Es el punto de entrada de Docker.

    python main.py finales       los siete agentes finales (lo que hace `docker compose up`)
    python main.py comparativa   reproduce la evaluación comparativa de 720 episodios

Condiciones de los dos modos: las de la evaluación comparativa de Ariadna
(evaluacion_comparativa/evidence/exploratory_168_v2): dificultad normal, sin
enemigos, inicio fijo, 168 días, cuatro escenarios y sus 20 semillas.

Los agentes finales son la versión elegida de cada línea del equipo; la
comparativa usa las versiones congeladas en evaluacion_comparativa/registry.py,
que el evaluador verifica contra su commit fuente con git.

Los modelos se leen de $ARTEFACTOS y los resultados se escriben en $RESULTADOS;
los dos quedan fuera del repositorio. El juego real no corre aquí.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

PROYECTO = Path(__file__).resolve().parent
for _ruta in (PROYECTO, PROYECTO / "simulator"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

ARTEFACTOS = Path(os.environ.get("ARTEFACTOS", "/artefactos"))
RESULTADOS = Path(os.environ.get("RESULTADOS", "/resultados"))
EVIDENCIA = PROYECTO / "evaluacion_comparativa/evidence/exploratory_168_v2"

ESCENARIOS = ("scarce_food", "scarce_drinks", "container_shortage", "combined_scarcity")
SEMILLAS = (42, 211, 223, 227, 229, 233, 239, 241, 251, 257,
            263, 269, 271, 277, 281, 283, 293, 307, 311, 313)
DIAS = 168
SIMULACIONES, PROFUNDIDAD = 96, 12   # búsqueda de los MCTS, como en la comparativa


# ----------------------------------------------------------------------------
# Agentes finales
# ----------------------------------------------------------------------------

def _heuristica(env):
    # `v2c_capability_aware`: V2C final más la construcción de talleres, con las
    # capacidades completas del simulador (real_game/v2c_calibration).
    from real_game.v2c_calibration.capability_variant import CapabilityAwareHybrid
    return CapabilityAwareHybrid("simulator_complete")


def _policy_value(env):
    from strategies.policy_value.policy import PolicyValuePolicy
    return PolicyValuePolicy(ARTEFACTOS / "policy_value/model.pt")


def _red(env):
    from strategies.neural_network.policy import OrderControlledNeuralNetworkPolicy
    nn = ARTEFACTOS / "modelos/neural_network"
    return OrderControlledNeuralNetworkPolicy(
        model_path=nn / "mlp_v3_relative.pt",
        normalization_path=nn / "normalization_v3_relative.json")


def _rl(env):
    from rl.agente_c import AgenteC
    return AgenteC()


def _ga(env):
    from ga.agente_ga_multi import AgenteGAMulti
    return AgenteGAMulti()


def _mcts(env):
    from strategies.mcts.policy import PureMCTSPolicy
    return PureMCTSPolicy(env.sim, simulations=SIMULACIONES, depth=PROFUNDIDAD, seed=0)


def _mcts_red(env):
    from strategies.neural_mcts.policy import NeuralGuidedMCTSPolicy
    return NeuralGuidedMCTSPolicy(ARTEFACTOS / "policy_value/model.pt", env.sim,
                                  simulations=SIMULACIONES, depth=PROFUNDIDAD, seed=0)


# nombre: (descripción, observación, decide cada X días, constructor)
# "completa" = SurvivalSimulator; "portable" = solo lo que también da DFHack.
# Mismas observaciones y ritmos con los que cada uno se evaluó.
FINALES = {
    "mcts_puro": ("MCTS puro (UCT, oráculo)", "portable", 7, _mcts),
    "mcts_con_red": ("MCTS guiado por la red policy-value (PUCT, oráculo)", "portable", 7, _mcts_red),
    "heuristica_v2c": ("Heurística V2C con talleres (v2c_capability_aware)", "completa", 1, _heuristica),
    "policy_value": ("Red policy-value", "portable", 7, _policy_value),
    "red_neuronal_v3": ("Red neuronal v3 con control de órdenes", "portable", 1, _red),
    "rl_agente_c": ("Q-learning, agente C", "completa", 2, _rl),
    "ga_multi": ("Algoritmo genético multiescenario", "completa", 2, _ga),
}


def _episodio(tarea):
    """(agente, escenario, semilla) -> resultado. Mismo ciclo que el evaluador comparativo."""
    from dwarf_sim import SurvivalSimulator, make_config
    from dwarf_sim.constants import DAYS_PER_YEAR
    from dwarf_sim.portable import PortableSimulator

    nombre, escenario, semilla = tarea
    _, observacion, ritmo, crear = FINALES[nombre]
    cfg = make_config(escenario, years=DIAS / DAYS_PER_YEAR, seed=semilla,
                      decision_days=ritmo, difficulty="normal", enemies="off",
                      randomized_start=False, record_events=False, record_daily=False,
                      record_transitions=False, record_actions=True)
    env = SurvivalSimulator(cfg) if observacion == "completa" else PortableSimulator(cfg)
    obs, _ = env.reset(seed=semilla)
    sim = env if observacion == "completa" else env.sim
    agente = crear(env)
    if hasattr(agente, "reset"):
        # La heurística lee su configuración como diccionario, como en su evaluación.
        agente.reset(obs, cfg.as_dict() if nombre == "heuristica_v2c" else cfg)
    inicio = time.perf_counter()
    fin = False
    while not fin:
        accion = agente.act(obs)
        sig, recompensa, terminado, truncado, info = env.step(accion)
        if hasattr(agente, "observe_transition"):
            agente.observe_transition(obs, accion, recompensa, sig, terminado, truncado, info)
        obs, fin = sig, terminado or truncado
    m = sim.report()["metrics"]
    return {"agente": nombre, "escenario": escenario, "semilla": semilla,
            "dias": m["survival_objective_days"],
            "llega": bool(m.get("all_original_alive_at_horizon", truncado)),
            "segundos": round(time.perf_counter() - inicio, 2)}


def finales(args) -> int:
    nombres = args.agentes or list(FINALES)
    semillas = SEMILLAS[:args.semillas]
    tareas = [(n, e, s) for n in nombres for e in ESCENARIOS for s in semillas]
    print(f"Agentes finales: {len(nombres)} agentes x {len(ESCENARIOS)} escenarios x "
          f"{len(semillas)} semillas = {len(tareas)} episodios de {DIAS} días "
          f"(normal, sin enemigos). Los MCTS son los lentos.\n", flush=True)
    filas = []
    with Pool(args.procesos) as pool:
        for i, fila in enumerate(pool.imap_unordered(_episodio, tareas), 1):
            filas.append(fila)
            if i % 10 == 0 or i == len(tareas):
                print(f"  {i}/{len(tareas)} episodios", flush=True)

    print(f"\nDías sobrevividos (media; máximo {DIAS}) y episodios que llegan a {DIAS} "
          "días con los 7 enanos:\n")
    cortos = [e.replace("_", " ")[:14] for e in ESCENARIOS]
    print(f"{'agente':18s}" + "".join(f"{c:>16s}" for c in cortos) + f"{'media':>8s}{'llegan':>9s}")
    for n in nombres:
        mias = [f for f in filas if f["agente"] == n]
        celdas = [sum(f["dias"] for f in mias if f["escenario"] == e) / len(semillas)
                  for e in ESCENARIOS]
        llegan = sum(f["llega"] for f in mias)
        print(f"{n:18s}" + "".join(f"{c:16.1f}" for c in celdas)
              + f"{sum(f['dias'] for f in mias) / len(mias):8.1f}{f'{llegan}/{len(mias)}':>9s}")
    print()
    for n in nombres:
        print(f"  {n:18s} {FINALES[n][0]}")

    RESULTADOS.mkdir(parents=True, exist_ok=True)
    salida = RESULTADOS / "finales.csv"
    with salida.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(sorted(filas, key=lambda r: (r["agente"], r["escenario"], r["semilla"])))
    print(f"\nEpisodio por episodio: {salida}")
    return 0


# ----------------------------------------------------------------------------
# Evaluación comparativa (evaluador de Ariadna, sin cambios)
# ----------------------------------------------------------------------------

# Las tres corridas que forman los 720 episodios, como en sus manifiestos.
CORRIDAS = {
    "nocturno_168_disponibles_v1": ("wait", "portable_threshold", "adaptive_score_v1",
                                    "neural_v3_controlled", "agente_c", "pure_mcts"),
    "nocturno_168_alondra_v1": ("policy_value", "neural_guided_mcts"),
    "exploratorio_168_ga_v1": ("agente_ga",),
}


def _evaluador(*argumentos, **kw):
    return subprocess.run([sys.executable, "-B", "-m", *argumentos], cwd=PROYECTO, **kw)


def comparativa(args) -> int:
    if not (PROYECTO.parents[1] / ".git").exists():
        print("La comparativa necesita el repositorio con git: el evaluador verifica cada "
              "agente contra su commit.\nCórrela con `docker compose run --rm app python "
              "main.py comparativa` desde estudiantes/dwarf_fortress/ (compose monta el repo).")
        return 2
    semillas = [str(s) for s in SEMILLAS[:args.semillas]]
    sufijo = "" if args.semillas == len(SEMILLAS) else f"_{args.semillas}semillas"
    base = RESULTADOS / "comparativa"
    base.mkdir(parents=True, exist_ok=True)
    total = sum(len(e) for e in CORRIDAS.values()) * len(ESCENARIOS) * len(semillas)
    print(f"Evaluación comparativa: 9 políticas x {len(ESCENARIOS)} escenarios x "
          f"{len(semillas)} semillas = {total} episodios, en 3 corridas en paralelo.\n"
          f"Resultados en {base}\n", flush=True)

    comunes = ["--artifact-root", str(ARTEFACTOS), "--output-root", str(base),
               "--scenarios", *ESCENARIOS, "--seeds", *semillas, "--policy-seeds", "0",
               "--horizon-days", str(DIAS), "--comparison-mode", "frozen-systems",
               "--difficulty", "normal", "--enemies", "off",
               "--search-simulations", str(SIMULACIONES), "--search-depth", str(PROFUNDIDAD),
               "--max-episodes", "1000", "--max-wall-seconds", "21600",
               "--max-episode-seconds", "300", "--max-memory-mb", "1024",
               "--max-decisions", "10000"]
    procesos = {}
    for corrida, estrategias in CORRIDAS.items():
        run_id = corrida + sufijo
        reanudar = ["--resume"] if (base / run_id / "manifest.json").exists() else []
        log = (base / f"{run_id}.log").open("w", encoding="utf-8")
        procesos[run_id] = subprocess.Popen(
            [sys.executable, "-B", "-m", "evaluacion_comparativa.runner", "run", *comunes,
             "--run-id", run_id, "--strategies", *estrategias, *reanudar],
            cwd=PROYECTO, stdout=log, stderr=subprocess.STDOUT)

    while any(p.poll() is None for p in procesos.values()):
        time.sleep(30)
        hechos = sum(len(list((base / r / "episodes").glob("*.json"))) for r in procesos)
        print(f"  {hechos}/{total} episodios", flush=True)
    for run_id, p in procesos.items():
        if p.returncode != 0:
            print(f"La corrida {run_id} terminó con código {p.returncode}; "
                  f"ver {base / (run_id + '.log')}")
        _evaluador("evaluacion_comparativa.runner", "aggregate", "--run-dir",
                   str(base / run_id), stdout=subprocess.DEVNULL)

    _contrastar(base, list(procesos), total)

    if not sufijo:   # las tablas y gráficas de Ariadna solo tienen sentido con todo
        salida = base / "evidencia"
        if salida.exists():
            shutil.rmtree(salida)
        r = _evaluador("evaluacion_comparativa.consolidate_results",
                       *sum((["--run", str(base / c)] for c in procesos), []),
                       "--model-root", str(ARTEFACTOS), "--repo-root", str(PROYECTO.parents[1]),
                       "--output", str(salida), capture_output=True, text=True)
        print(f"\nTablas y gráficas como las del reporte: {salida}" if r.returncode == 0
              else f"\nNo se pudieron generar las tablas y gráficas:\n{r.stderr[-1500:]}")
    return 0


def _contrastar(base: Path, corridas: list[str], total: int) -> None:
    """Compara cada episodio reproducido con el reportado en la evidencia."""
    reportados = {}
    with (EVIDENCIA / "data/episodes_720.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            reportados[(r["strategy"], r["scenario"], int(r["environment_seed"]))] = (
                int(r["restricted_survival_days"]), r["censored"] == "True")
    nuevos = {}
    for c in corridas:
        for p in (base / c / "episodes").glob("*.json"):
            e = json.loads(p.read_text(encoding="utf-8"))
            if e.get("status") == "complete":
                nuevos[(e["strategy"], e["scenario"], int(e["environment_seed"]))] = (
                    int(e["restricted_survival_days"]), bool(e["censored"]))

    print(f"\nEpisodios completos: {len(nuevos)}/{total}. Contra lo reportado en "
          f"{EVIDENCIA.relative_to(PROYECTO)}:\n")
    print(f"{'política':22s}{'n':>5s}{'media nueva':>13s}{'media reportada':>17s}"
          f"{'llegan':>9s}{'idénticos':>11s}")
    for estrategia in [e for es in CORRIDAS.values() for e in es]:
        claves = sorted(k for k in nuevos if k[0] == estrategia)
        if not claves:
            continue
        media = sum(nuevos[k][0] for k in claves) / len(claves)
        rep = [reportados[k][0] for k in claves if k in reportados]
        iguales = sum(nuevos[k] == reportados.get(k) for k in claves)
        llegan = sum(nuevos[k][1] for k in claves)
        print(f"{estrategia:22s}{len(claves):5d}{media:13.2f}"
              f"{(sum(rep) / len(rep) if rep else float('nan')):17.2f}"
              f"{llegan:9d}{f'{iguales}/{len(claves)}':>11s}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="modo")
    f = sub.add_parser("finales", help="los siete agentes finales (por omisión)")
    f.add_argument("--semillas", type=int, default=2, choices=range(1, 21), metavar="1-20",
                   help="cuántas de las 20 semillas de la comparativa (2 por omisión)")
    f.add_argument("--agentes", nargs="+", choices=list(FINALES))
    f.add_argument("--procesos", type=int, default=max(1, os.cpu_count() or 1))
    c = sub.add_parser("comparativa", help="reproduce los 720 episodios de la comparativa")
    c.add_argument("--semillas", type=int, default=20, choices=range(1, 21), metavar="1-20",
                   help="cuántas de las 20 semillas (20 por omisión = los 720 episodios)")
    args = p.parse_args()
    if args.modo == "comparativa":
        return comparativa(args)
    if args.modo is None:
        args = p.parse_args(["finales"])
    return finales(args)


if __name__ == "__main__":
    raise SystemExit(main())
