"""Entrenamiento tabular contra el simulador. Estrategia (a) del proyecto.

Uso tipico:
    python3 train.py --agent qlearning --episodes 20000 --year-bonus 200
    python3 train.py --agent sarsa     --episodes 20000 --year-bonus 200
    python3 train.py --agent qlearning --year-mode potential --potential-k 1.5

Tres conjuntos de semillas, disjuntos:
  TRAIN  -- de aqui salen los episodios de entrenamiento;
  VAL    -- evaluaciones periodicas, y con ellas se elige el RECORD/checkpoint;
  TEST   -- se toca UNA vez, al final, con la tabla final y con la del record.
Elegir el checkpoint con las semillas de prueba sesga hacia arriba el numero
reportado (es el maximo de muchas evaluaciones sobre las mismas semillas). Las
de prueba deben ser LAS MISMAS que use el genetico (estrategia b).

Guardado incremental: cada evaluacion reescribe `<agente>_q.pkl` y
`<agente>_progress.json`; cada nuevo record reescribe `<agente>_best_q.pkl` y
`<agente>_best.json`. Cortar el proceso en cualquier momento no pierde nada.
"""
from __future__ import annotations
import argparse
import json
import random
import time
from pathlib import Path

from actions import SPACES, get_space
from agents import AGENTS
from features import FEATURE_SETS, Discretizer
from runner import run_agent_episode, sim_config
from shaping import RewardShaper
from stats import bootstrap_ci, summarize

TRAIN_SEEDS = range(0, 900)       # entrenamiento
TEST_SEEDS = range(1000, 1032)    # prueba final -- compartidas con el genetico
VAL_SEEDS = range(2000, 2032)     # validacion: eleccion del record/checkpoint


def evaluate(cfg, agent, disc, seeds, space=None) -> dict:
    """Greedy puro (epsilon=0) y recompensa REAL: dias, sin bonus ni potencial."""
    saved, agent.epsilon = agent.epsilon, 0.0
    try:
        eps = [run_agent_episode(cfg, s, agent, disc, shaper=None,
                                 explore=False, learn=False, space=space) for s in seeds]
    finally:
        agent.epsilon = saved
    days = [e.days for e in eps]
    out = summarize(days, cfg.horizon_days)
    out["ci95_median"] = bootstrap_ci(days)
    out["days"] = days
    out["causes"] = {c: sum(1 for e in eps if e.cause == c)
                     for c in sorted({e.cause for e in eps})}
    out["mean_buffer_days"] = sum(e.mean_drink_days for e in eps) / max(1, len(eps))
    return out


def train(args) -> dict:
    cfg = sim_config(scenario=args.scenario, difficulty=args.difficulty,
                     years=args.years, decision_days=args.decision_days,
                     enemies=args.enemies)
    disc = Discretizer(buckets=args.buckets, feature_set=args.feature_set)
    space = get_space(args.action_space)
    agent = AGENTS[args.agent](disc.n_states, space.n,
                               optimistic_init=args.optimistic_init,
                               alpha=args.alpha, gamma=args.gamma, seed=args.seed)
    shaper = RewardShaper(year_bonus=args.year_bonus, year_mode=args.year_mode,
                          potential_k=args.potential_k)
    guide = None
    if args.guide:
        from baselines import BASELINES
        guide = BASELINES[args.guide]()
        agent.guide_prob = args.guide_prob

    print(f"escenario   {cfg.scenario}/{cfg.difficulty}  enemies={cfg.enemies}  "
          f"agua={cfg.water_mode()}")
    print(f"horizonte   {cfg.horizon_days} dias ({args.years} anos), "
          f"decision cada {cfg.decision_days} d "
          f"-> {cfg.horizon_days // cfg.decision_days} pasos/episodio")
    print(f"estado      {disc}")
    shown = ", ".join(space.names) if space.n <= 16 else \
        ", ".join(space.names[:6]) + f", ... ({space.n} en total)"
    print(f"acciones    {space.name}, {space.n}: {shown}")
    print(f"agente      {args.agent}  gamma={args.gamma}  "
          f"alpha={'1/n(s,a)' if args.alpha is None else args.alpha}  "
          f"Q0={args.optimistic_init}")
    print(f"moldeado    {shaper}")
    if guide is not None:
        print(f"guia        {args.guide} con P={args.guide_prob} al explorar "
              f"(off-policy: valido para Q-learning)")
    print(f"semillas    train={len(TRAIN_SEEDS)} val={len(VAL_SEEDS)} "
          f"test={len(TEST_SEEDS)} (disjuntas; el record se elige en val)\n", flush=True)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = {"action_space": space.name,
            "buckets": args.buckets, "feature_set": args.feature_set,
            "feature_names": disc.names, "scenario": cfg.scenario,
            "difficulty": cfg.difficulty, "enemies": cfg.enemies,
            "years": args.years, "decision_days": cfg.decision_days}
    run_args = {k: (list(v) if isinstance(v, range) else v) for k, v in vars(args).items()}

    def dump(name, obj):
        """Escritura atomica: un corte a media escritura no deja un JSON roto."""
        tmp = out / (name + ".tmp")
        tmp.write_text(json.dumps(obj, indent=2))
        tmp.replace(out / name)

    def save_table(name):
        tmp = out / (name + ".tmp")
        agent.save(tmp, meta=meta)
        tmp.replace(out / name)

    seed_rng = random.Random(args.seed)
    train_pool = list(TRAIN_SEEDS)
    history = []
    curve = []
    best = {"capped": -1, "median": -1.0, "episode": 0}
    t0 = time.time()

    for ep in range(1, args.episodes + 1):
        frac = ep / args.episodes
        agent.epsilon = max(args.eps_end,
                            args.eps_start + (args.eps_end - args.eps_start) * frac / args.eps_decay_frac)
        res = run_agent_episode(cfg, seed_rng.choice(train_pool), agent, disc,
                                shaper=shaper, explore=True, learn=True, guide=guide,
                                space=space)
        history.append(res.days)

        if ep % args.eval_every == 0 or ep == args.episodes:
            ev = evaluate(cfg, agent, disc, VAL_SEEDS, space)
            recent = history[-args.eval_every:]
            elapsed = time.time() - t0
            point = {"episode": ep, "median": ev["median"], "mean": ev["mean"],
                     "capped": ev["capped"], "epsilon": agent.epsilon,
                     "coverage": agent.coverage(), "seconds": elapsed}
            curve.append(point)

            print(f"ep {ep:6d}  eps={agent.epsilon:.3f}  "
                  f"train_med={sorted(recent)[len(recent)//2]:5.0f}d  "
                  f"VAL med={ev['median']:6.0f}d  "
                  f"IC95[{ev['ci95_median'][0]:.0f},{ev['ci95_median'][1]:.0f}]  "
                  f"esc={ev['capped']}/{ev['n']}  "
                  f"cob={agent.coverage():6.1%}  {elapsed:6.0f}s", flush=True)

            # Record = mas escapes; la mediana desempata. En un problema bimodal
            # la fraccion que llega al horizonte es la metrica que importa.
            if (ev["capped"], ev["median"]) > (best["capped"], best["median"]):
                prev = dict(best)
                best = {"capped": ev["capped"], "median": ev["median"],
                        "mean": ev["mean"], "episode": ep, "seconds": elapsed,
                        "days": ev["days"]}
                save_table(f"{args.agent}_best_q.pkl")
                dump(f"{args.agent}_best.json",
                     {"record": best, "previous": prev, "meta": meta, "args": run_args,
                      "selected_on": "VAL_SEEDS", "val_seeds": list(VAL_SEEDS)})
                if prev["episode"]:
                    print(f"*** NUEVO RECORD en ep {ep}: esc {ev['capped']}/{ev['n']}, "
                          f"mediana {ev['median']:.0f}d  "
                          f"(antes: esc {prev['capped']}/{ev['n']}, mediana "
                          f"{prev['median']:.0f}d en ep {prev['episode']})  "
                          f"-> {args.agent}_best_q.pkl", flush=True)
                else:
                    print(f"*** primer record en ep {ep}: esc {ev['capped']}/{ev['n']}, "
                          f"mediana {ev['median']:.0f}d -> {args.agent}_best_q.pkl", flush=True)

            # Guardado incremental de la tabla viva y del progreso.
            save_table(f"{args.agent}_q.pkl")
            dump(f"{args.agent}_progress.json",
                 {"args": run_args, "meta": meta, "episode": ep,
                  "episodes_total": args.episodes, "seconds": elapsed,
                  "best": {k: v for k, v in best.items() if k != "days"},
                  "curve": curve, "train_days_history": history})

    # ---- prueba final: UNA vez, sobre TEST_SEEDS --------------------------
    print("\nevaluando en TEST (una sola vez)...", flush=True)
    final = evaluate(cfg, agent, disc, TEST_SEEDS, space)
    best_test = None
    if best["episode"]:
        live_q, live_counts = agent.q, agent.counts
        table = agent.load_table(out / f"{args.agent}_best_q.pkl")
        agent.q, agent.counts = table["q"], table["counts"]
        best_test = evaluate(cfg, agent, disc, TEST_SEEDS, space)
        agent.q, agent.counts = live_q, live_counts

    dump(f"{args.agent}_result.json",
         {"args": run_args, "config": cfg.as_dict(), "meta": meta,
          "n_states": disc.n_states, "n_actions": space.n,
          "coverage": agent.coverage(), "updates": agent.updates,
          "wall_seconds": time.time() - t0,
          "val_seeds": list(VAL_SEEDS), "test_seeds": list(TEST_SEEDS),
          "final_test": final, "best_test": best_test,
          "best_val": best, "curve": curve, "train_days_history": history})

    print(f"\nFINAL  (tabla del ultimo episodio) en TEST: mediana {final['median']:.0f}d  "
          f"media {final['mean']:.0f}d  IQR {final['q25']:.0f}-{final['q75']:.0f}  "
          f"escapan {final['capped']}/{final['n']}")
    if best_test:
        print(f"RECORD (ep {best['episode']}, elegido en VAL) en TEST: "
              f"mediana {best_test['median']:.0f}d  media {best_test['mean']:.0f}d  "
              f"IQR {best_test['q25']:.0f}-{best_test['q75']:.0f}  "
              f"escapan {best_test['capped']}/{best_test['n']}")
    print(f"causas de muerte (final): {final['causes']}")
    print(f"colchon medio (dias de reserva, final): {final['mean_buffer_days']:.1f}")
    if final["censored"] or (best_test and best_test["censored"]):
        print("AVISO: hay episodios en el tope del horizonte -> datos censurados "
              "por la derecha; no afirmes 'sobrevivio X dias'.")
    print(f"artefactos en {out}/", flush=True)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Entrenador tabular (estrategia a)")
    p.add_argument("--agent", choices=sorted(AGENTS), default="qlearning")
    p.add_argument("--episodes", type=int, default=20000)
    p.add_argument("--scenario", default="dry_site",
                   help="dry_site es el unico con gradiente y sin techo")
    p.add_argument("--difficulty", default="hard", choices=("easy", "normal", "hard", "brutal"))
    p.add_argument("--enemies", default="off", choices=("off", "low", "normal", "high"),
                   help="dejalo en off: con enemigos la politica es irrelevante (p=0.34)")
    p.add_argument("--years", type=float, default=5.0)
    p.add_argument("--decision-days", type=int, default=7,
                   help="7 acorta el credito a 240 pasos y da ~7x de velocidad")
    # recompensa
    p.add_argument("--year-bonus", type=float, default=200.0,
                   help="puntos por cada ano de juego (336 d) completado")
    p.add_argument("--year-mode", default="additive",
                   choices=("additive", "potential", "off"))
    p.add_argument("--potential-k", type=float, default=0.0,
                   help="potencial sobre dias de reserva (potential-based, invariante)")
    # agente
    p.add_argument("--gamma", type=float, default=1.0,
                   help="dejalo en 1.0: con gamma<1 el retorno se satura")
    p.add_argument("--alpha", type=float, default=None,
                   help="por defecto 1/n(s,a), sin hiperparametro")
    p.add_argument("--optimistic-init", type=float, default=1680.0)
    p.add_argument("--eps-start", type=float, default=1.0)
    p.add_argument("--eps-end", type=float, default=0.05)
    p.add_argument("--eps-decay-frac", type=float, default=0.6,
                   help="fraccion del entrenamiento en que epsilon llega al minimo")
    p.add_argument("--feature-set", default="default",
                   choices=sorted(FEATURE_SETS),
                   help="scarce cambia season por seeds: en escasez extrema las "
                        "semillas atan mucho mas y casi ningun episodio cambia de estacion")
    p.add_argument("--buckets", default="wide", choices=("wide", "tight"),
                   help="tight para escasez extrema (combined_scarcity): los "
                        "cortes de wide empiezan en 15 dias y ahi se arranca con 13")
    p.add_argument("--action-space", default="single", choices=sorted(SPACES),
                   help="single: 1 orden por paso; burst: rafagas primitivas, "
                        "si/no para 5 tipos de orden = 32 acciones")
    p.add_argument("--guide", default=None,
                   help="heuristico que propone acciones al explorar, p.ej. nocap_1_3")
    p.add_argument("--guide-prob", type=float, default=0.5,
                   help="P(usar la propuesta del guia | explorar)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--eval-every", type=int, default=1000)
    p.add_argument("--out", default="runs")
    return p


if __name__ == "__main__":
    train(build_parser().parse_args())
