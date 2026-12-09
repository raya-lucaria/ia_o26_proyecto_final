"""Evaluacion en semillas de prueba: agentes entrenados vs baselines.

    python3 evaluate.py runs/qlearning_q.pkl runs/sarsa_q.pkl

Reglas que hacen que el resultado valga algo:
  - greedy puro (epsilon=0), nunca la politica de exploracion;
  - metrica REAL (dias sobrevividos), sin bonus anual ni potencial;
  - semillas de prueba disjuntas de las de entrenamiento;
  - las MISMAS semillas para el genetico (estrategia b);
  - baselines obligatorios, incluido `investor_nocap` (el fuerte honesto);
  - mediana + IQR + fraccion en el tope, nunca solo la media.
"""
from __future__ import annotations
import argparse
from pathlib import Path

from actions import get_space
from agents import TabularAgent
from baselines import BASELINES
from features import FEATURE_SETS, Discretizer
from runner import run_agent_episode, run_policy_episode, sim_config
from stats import bootstrap_ci, format_table, sign_test, summarize

TEST_SEEDS = list(range(1000, 1032))


class FrozenAgent(TabularAgent):
    """Agente de solo-lectura reconstruido de una tabla Q guardada."""

    def __init__(self, table: dict):
        super().__init__(table["n_states"], table["n_actions"],
                         optimistic_init=0.0, gamma=table.get("gamma", 1.0))
        self.q = table["q"]
        self.counts = table["counts"]
        self.name = table.get("name", "frozen")
        self.epsilon = 0.0

    def update(self, *a, **kw):
        raise RuntimeError("FrozenAgent no aprende")


def main() -> None:
    p = argparse.ArgumentParser(description="Evaluacion en semillas de prueba")
    p.add_argument("tables", nargs="*", help="rutas a *_q.pkl")
    p.add_argument("--scenario", default="dry_site")
    p.add_argument("--difficulty", default="hard")
    p.add_argument("--enemies", default="off")
    p.add_argument("--years", type=float, default=5.0)
    p.add_argument("--decision-days", type=int, default=7)
    p.add_argument("--feature-set", default=None, choices=sorted(FEATURE_SETS))
    p.add_argument("--buckets", default=None, choices=("wide", "tight"),
                   help="por defecto se toma de los metadatos de la tabla")
    p.add_argument("--seeds", type=int, nargs="*", default=TEST_SEEDS)
    args = p.parse_args()

    cfg = sim_config(scenario=args.scenario, difficulty=args.difficulty,
                     enemies=args.enemies, years=args.years,
                     decision_days=args.decision_days)
    # Los metadatos de la tabla mandan: evaluar con otro discretizador del que
    # se entreno da numeros silenciosamente basura.
    meta = {}
    if args.tables:
        meta = TabularAgent.load_table(args.tables[0]).get("meta", {})
    buckets = args.buckets or meta.get("buckets", "wide")
    fset = args.feature_set or meta.get("feature_set", "default")
    disc = Discretizer(buckets=buckets, feature_set=fset)
    horizon = cfg.horizon_days

    print(f"{cfg.scenario}/{cfg.difficulty} enemies={cfg.enemies} "
          f"horizonte={horizon}d decision={cfg.decision_days}d "
          f"semillas={len(args.seeds)}")
    print(f"{disc}\n")
    for key in ("scenario", "difficulty", "decision_days", "years"):
        if key in meta and str(meta[key]) != str(getattr(cfg, key, args.years)):
            print(f"AVISO: la tabla se entreno con {key}={meta[key]} y evaluas "
                  f"con {getattr(cfg, key, args.years)}")

    rows, by_name = [], {}

    for name, factory in BASELINES.items():
        days = [run_policy_episode(cfg, s, factory()).days for s in args.seeds]
        by_name[name] = days
        rows.append({"name": name, "summary": summarize(days, horizon)})

    for path in args.tables:
        table = TabularAgent.load_table(path)
        agent = FrozenAgent(table)
        if agent.n_states != disc.n_states:
            raise SystemExit(f"{path}: tabla de {agent.n_states} estados pero el "
                             f"discretizador da {disc.n_states}. Pasa los mismos "
                             f"--extra-features con que entrenaste.")
        space = get_space(table.get("meta", {}).get("action_space", "single"))
        # Etiqueta unica por tabla: corrida + cual tabla (final/mejor). Antes se
        # usaba solo la carpeta y la tabla "mejor" pisaba a la "final" de la
        # misma corrida en by_name (IC y pruebas de signos).
        which = "mejor" if Path(path).stem.endswith("best_q") else "final"
        name = f"{Path(path).parent.name}:{which}"
        if name in by_name:
            name = f"{name}({Path(path).stem})"
        days = [run_agent_episode(cfg, s, agent, disc, shaper=None,
                                  explore=False, learn=False, space=space).days
                for s in args.seeds]
        by_name[name] = days
        rows.append({"name": name, "summary": summarize(days, horizon)})

    print(format_table(rows, horizon))

    print("\nIC95% de la mediana (bootstrap, 10k remuestreos):")
    for name, days in by_name.items():
        lo, hi = bootstrap_ci(days)
        print(f"  {name:28s} [{lo:6.0f}, {hi:6.0f}]")

    learned = [n for n in by_name if n not in BASELINES]
    if learned:
        print("\nPrueba de signos pareada (semillas compartidas, enemies=off):")
        for a in learned:
            for b in ("threshold", "investor_nocap", "nocap_1_1", "nocap_1_3"):
                r = sign_test(by_name[a], by_name[b])
                verdict = "significativo" if r["p"] < 0.05 else "NO significativo"
                print(f"  {a:28s} vs {b:16s} "
                      f"{r['wins']:2d}G/{r['losses']:2d}P/{r['ties']:2d}E  "
                      f"p={r['p']:.4f}  {verdict}")

    if any(r["summary"]["censored"] for r in rows):
        print("\nAVISO: hay metodos en el tope del horizonte. Esos datos estan "
              "censurados por la derecha: sube --years para poder comparar.")


if __name__ == "__main__":
    main()
