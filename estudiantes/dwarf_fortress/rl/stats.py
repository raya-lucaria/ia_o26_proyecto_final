"""Estadistica para resultados censurados por la derecha y bimodales.

Las distribuciones de supervivencia aqui salen como [50, 50, 55, 1680, 1680]:
la media no describe nada. Reporta siempre mediana, rango intercuartil y la
fraccion que llega al tope. Y di explicitamente que los episodios en el tope
estan *censurados*: no sabes cuanto habrian durado.

Sin scipy (no esta instalado): bootstrap y prueba de signos a mano.
"""
from __future__ import annotations
import random
import statistics as st
from typing import Dict, List, Sequence


def summarize(days: Sequence[float], horizon: int) -> Dict[str, float]:
    d = sorted(days)
    n = len(d)
    capped = sum(1 for x in d if x >= horizon)
    return {
        "n": n,
        "median": st.median(d),
        "mean": st.fmean(d),
        "q25": d[max(0, int(0.25 * n) - (0 if n % 4 else 1))] if n else 0.0,
        "q75": d[min(n - 1, int(0.75 * n))] if n else 0.0,
        "min": d[0] if n else 0.0,
        "max": d[-1] if n else 0.0,
        "capped": capped,
        "capped_frac": capped / n if n else 0.0,
        "censored": capped > 0,
    }


def bootstrap_ci(days: Sequence[float], *, stat=st.median, reps: int = 10000,
                 alpha: float = 0.05, seed: int = 0):
    if not days:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(days)
    draws = sorted(stat([days[rng.randrange(n)] for _ in range(n)]) for _ in range(reps))
    lo = draws[int(alpha / 2 * reps)]
    hi = draws[min(reps - 1, int((1 - alpha / 2) * reps))]
    return (lo, hi)


def _binom_sf(k: int, n: int) -> float:
    """P(X >= k) para X ~ Binomial(n, 1/2), exacto con enteros."""
    from math import comb
    return sum(comb(n, i) for i in range(k, n + 1)) / (2 ** n)


def sign_test(a: Sequence[float], b: Sequence[float]) -> Dict[str, float]:
    """Prueba de signos pareada, dos colas. `a` y `b` deben compartir semillas.

    Aviso del protocolo del simulador: con `enemies` encendidos el pareo por
    semilla se rompe, porque politicas distintas consumen el RNG en otro orden
    y el calendario de eventos exogenos se desplaza. Con `enemies=off` el pareo
    es valido.
    """
    if len(a) != len(b):
        raise ValueError("el pareo exige el mismo numero de semillas")
    wins = sum(1 for x, y in zip(a, b) if x > y)
    losses = sum(1 for x, y in zip(a, b) if x < y)
    ties = len(a) - wins - losses
    n = wins + losses
    if n == 0:
        return {"wins": wins, "losses": losses, "ties": ties, "p": 1.0}
    k = max(wins, losses)
    p = min(1.0, 2 * _binom_sf(k, n))
    return {"wins": wins, "losses": losses, "ties": ties, "p": p}


def format_table(rows: List[Dict], horizon: int) -> str:
    head = (f"{'metodo':28s} {'mediana':>8s} {'media':>8s} {'IQR':>13s} "
            f"{'min':>6s} {'max':>6s} {'tope':>8s}")
    out = [head, "-" * len(head)]
    for r in rows:
        s = r["summary"]
        out.append(f"{r['name']:28s} {s['median']:8.0f} {s['mean']:8.0f} "
                   f"{s['q25']:6.0f}-{s['q75']:<6.0f} {s['min']:6.0f} {s['max']:6.0f} "
                   f"{s['capped']:3d}/{s['n']:<4d}")
    return "\n".join(out)
