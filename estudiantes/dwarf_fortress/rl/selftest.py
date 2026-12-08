"""Invariantes que pueden romperse en silencio. `python3 selftest.py`"""
from __future__ import annotations

from actions import N_ACTIONS, to_sim_action
from agents import QLearning, Sarsa
from features import Discretizer
from runner import run_agent_episode, run_policy_episode, sim_config
from shaping import RewardShaper
from simlink import DAYS_PER_YEAR, SurvivalSimulator
from stats import sign_test

ok = []


def check(name, cond, detail=""):
    ok.append(bool(cond))
    print(f"{'PASS' if cond else 'FALLA'}  {name}" + (f"  [{detail}]" if detail else ""))


# --- 1. terminated != truncated -----------------------------------------
# La invariante central: en muerte NO se bootstrapea, en el tope del horizonte SI.
for cls in (QLearning, Sarsa):
    a = cls(4, 3, optimistic_init=500.0, alpha=1.0)
    a.update(0, 0, 7.0, 1, 1, terminated=True, truncated=False)
    check(f"{cls.__name__}: muerte -> sin bootstrap", a.q[0][0] == 7.0, f"q={a.q[0][0]}")
    b = cls(4, 3, optimistic_init=500.0, alpha=1.0)
    b.update(0, 0, 7.0, 1, 1, terminated=False, truncated=True)
    check(f"{cls.__name__}: horizonte -> con bootstrap", b.q[0][0] == 507.0, f"q={b.q[0][0]}")

# --- 2. discretizador ----------------------------------------------------
disc = Discretizer()
cfg = sim_config(years=1.0, decision_days=7)
sim = SurvivalSimulator(cfg)
obs, _ = sim.reset(seed=3)
states = set()
while not (sim.terminated or sim.truncated):
    s = disc(obs)
    states.add(s)
    check_range = 0 <= s < disc.n_states
    if not check_range:
        break
    obs, *_ = sim.step(to_sim_action(1))
check("indices del discretizador en rango", 0 <= min(states) and max(states) < disc.n_states,
      f"{len(states)} estados distintos en 1 episodio")
check("describe() invierte el indice",
      all(sum(v for v in disc.describe(s).values()) >= 0 for s in list(states)[:20]))

# --- 3. bonus anual ------------------------------------------------------
# 336 dias/ano y decision_days=7 -> 48 pasos por ano, frontera exacta.
check("336 dias/ano divisible por decision_days=7", DAYS_PER_YEAR % 7 == 0,
      f"{DAYS_PER_YEAR}/7 = {DAYS_PER_YEAR / 7}")


def shaping_total(year_mode, scenario, years, bonus=200.0):
    """Episodio con un agente que siempre elige WAIT (Q=0, desempate determinista).
    Devuelve (resultado, moldeado neto = recompensa moldeada - recompensa cruda).
    Ojo: la cruda cuenta dias COMPLETOS con todos vivos; si muere, el dia de la
    muerte no suma, asi que no es igual a sim.day."""
    cfg = sim_config(scenario=scenario, years=years, decision_days=7)
    sh = RewardShaper(year_bonus=bonus, year_mode=year_mode)
    agent = QLearning(disc.n_states, N_ACTIONS, optimistic_init=0.0)
    r = run_agent_episode(cfg, 11, agent, disc, shaper=sh, explore=False, learn=False)
    return r, r.shaped_return - r.raw_return


# Ruta MUERTE: en combined_scarcity, WAIT muere en ~3 semanas.
for mode in ("additive", "potential", "off"):
    r, extra = shaping_total(mode, "combined_scarcity", 5.0)
    if r.reason != "first_death":
        check(f"{mode}/muerte: el episodio debia terminar en muerte", False, r.reason)
        continue
    expected = 200.0 * (r.days // DAYS_PER_YEAR) if mode == "additive" else 0.0
    check(f"{mode}/muerte: moldeado neto = {expected:.0f}", abs(extra - expected) < 1e-6,
          f"{r.days}d -> {extra:+.3f}")

# Ruta TRUNCACION: en convenient, WAIT sobrevive (12/12 semillas a 5 anos).
for mode, expected in (("additive", 400.0), ("potential", 400.0), ("off", 0.0)):
    r, extra = shaping_total(mode, "convenient", 2.0)
    if r.reason != "horizon":
        check(f"{mode}/truncacion: el episodio debia llegar al horizonte", False, r.reason)
        continue
    check(f"{mode}/truncacion: moldeado neto = {expected:.0f}", abs(extra - expected) < 1e-6,
          f"{r.days}d -> {extra:+.3f}")

# La diferencia entre modos: morir DESPUES de cruzar un ano.
# additive conserva el bonus; potential lo pierde porque Phi(terminal) = 0.
def _o(day):
    return {"time": {"day": day}}
for mode, expected in (("additive", 200.0), ("potential", 0.0)):
    sh = RewardShaper(year_bonus=200.0, year_mode=mode)
    cruce = sh(_o(333), 7.0, _o(340), False, False) - 7.0     # cruza el ano 1
    muerte = sh(_o(340), 6.0, _o(347), True, False) - 6.0     # muere despues
    check(f"{mode}: morir tras cruzar un ano deja +{expected:.0f} neto",
          abs(cruce + muerte - expected) < 1e-9, f"cruce {cruce:+.0f}, muerte {muerte:+.0f}")

rs = [shaping_total(m, "convenient", 2.0)[0].days for m in ("additive", "potential", "off")]
check("el moldeado no altera los dias (misma semilla, misma politica)",
      len(set(rs)) == 1, "/".join(map(str, rs)))

# --- 4. reproducibilidad -------------------------------------------------
a1 = run_agent_episode(sim_config(years=2.0), 5, QLearning(disc.n_states, N_ACTIONS, seed=1),
                       disc, explore=False, learn=False)
a2 = run_agent_episode(sim_config(years=2.0), 5, QLearning(disc.n_states, N_ACTIONS, seed=1),
                       disc, explore=False, learn=False)
check("misma semilla -> mismo resultado", a1.days == a2.days, f"{a1.days}d")

# --- 5. el simulador no fue modificado -----------------------------------
import subprocess
from simlink import SIM_DIR
diff = subprocess.run(["git", "status", "--porcelain", str(SIM_DIR)],
                      capture_output=True, text=True, cwd=str(SIM_DIR))
check("simulator/ sin cambios en el working tree", not diff.stdout.strip(),
      diff.stdout.strip()[:120] or "limpio")

# --- 6. exploracion guiada ----------------------------------------------
import random as _r
from actions import from_sim_actions, MACRO_ACTIONS
from baselines import BASELINES
g = QLearning(10, N_ACTIONS, optimistic_init=0.0, seed=0)
g.q[3][5] = 99.0
g.epsilon, g.guide_prob = 0.0, 1.0
check("epsilon=0: la guia nunca se usa", all(g.act(3, True, guide_action=7) == 5 for _ in range(200)))
g.epsilon = 1.0
check("explorar con guide_prob=1: siempre la propuesta",
      all(g.act(3, True, guide_action=7) == 7 for _ in range(200)))
check("explore=False ignora la guia aunque epsilon=1",
      all(g.act(3, False, guide_action=7) == 5 for _ in range(200)))
rr = _r.Random(0)
cfg_g = sim_config(scenario="combined_scarcity", difficulty="hard", years=1.0, decision_days=2)
sim_g = SurvivalSimulator(cfg_g); o, _ = sim_g.reset(seed=1)
pol = BASELINES["nocap_1_3"](); pol.reset(o, cfg_g)
idx = [from_sim_actions(pol.act(o), rr) for _ in range(50)]
check("from_sim_actions da indices validos", all(0 <= i < len(MACRO_ACTIONS) for i in idx))
# La evaluacion con guia pasada debe ser identica a sin guia (explore=False).
e1 = run_agent_episode(cfg_g, 9, QLearning(disc.n_states, N_ACTIONS, seed=2), disc,
                       explore=False, learn=False, guide=BASELINES["nocap_1_3"]())
e2 = run_agent_episode(cfg_g, 9, QLearning(disc.n_states, N_ACTIONS, seed=2), disc,
                       explore=False, learn=False)
check("evaluacion con guia == sin guia", e1.days == e2.days, f"{e1.days}d/{e2.days}d")

# --- 7. rafagas primitivas ---------------------------------------------
from actions import BURST, get_space
check("burst: 32 acciones", BURST.n == 32)
check("burst: indice 0 = WAIT", BURST.to_sim(0) == {"type": "WAIT"})
check("burst: indice 31 = 5 ordenes", isinstance(BURST.to_sim(31), list) and len(BURST.to_sim(31)) == 5)
check("burst: from_sim(to_sim(i)) == i para todo i",
      all(BURST.from_sim(BURST.to_sim(i)) == i for i in range(BURST.n)))
check("burst: <= max_actions_per_step", max(len(a) if isinstance(a, list) else 1
                                            for a in map(BURST.to_sim, range(32))) <= 6)
cfg_b = sim_config(scenario="combined_scarcity", difficulty="hard", years=1.0, decision_days=7)
ab = QLearning(disc.n_states, BURST.n, seed=3)
eb = run_agent_episode(cfg_b, 4, ab, disc, explore=True, learn=True, space=BURST)
check("burst: un episodio de entrenamiento corre", eb.days > 0, f"{eb.days}d")
try:
    run_agent_episode(cfg_b, 4, QLearning(disc.n_states, N_ACTIONS), disc, space=BURST)
    check("burst: rechaza agente con otro numero de acciones", False)
except ValueError:
    check("burst: rechaza agente con otro numero de acciones", True)

# --- 8. evaluacion reproducible pese al estado del RNG --------------------
ar = QLearning(disc.n_states, BURST.n, seed=5)
for _ in range(3):
    run_agent_episode(cfg_b, 7, ar, disc, explore=True, learn=True, space=BURST)
r1 = run_agent_episode(cfg_b, 11, ar, disc, explore=False, learn=False, space=BURST).days
ar.rng.random(); ar.rng.random()
r2 = run_agent_episode(cfg_b, 11, ar, disc, explore=False, learn=False, space=BURST).days
check("evaluacion no depende del estado del RNG", r1 == r2, f"{r1}d/{r2}d")

# --- 9. prueba de signos -------------------------------------------------
check("sign_test exacto", abs(sign_test([1, 1, 1, 1, 1], [0, 0, 0, 0, 0])["p"] - 0.0625) < 1e-9)

print(f"\n{sum(ok)}/{len(ok)} invariantes OK")
raise SystemExit(0 if all(ok) else 1)
