"""Invariantes del agente multiescenario (~2 min).

    python3 ga/multi/prueba_multi.py
"""
import random
from multiprocessing import Pool

import trabajo_multi as t
from agente_ga import GENOMA
from politica_multi import GENES, aleatorio, cruzar, desde_v1, mutar, reparar

ESC = ("convenient", "scarce_food", "scarce_drinks", "container_shortage",
       "labor_shortage", "dry_site", "hostile_site", "combined_scarcity")


def main():
    rng = random.Random(7)
    for _ in range(500):
        a, b = aleatorio(rng), aleatorio(rng)
        h = mutar(cruzar(a, b, rng), rng, 0.3, 0.3)
        assert h == reparar(h) and len(h) == len(GENES)
    print(f"OK operadores ({len(GENES)} genes)")

    v1 = desde_v1(GENOMA)
    casos = [(e, d, 2.0, s) for e in ESC for d in ("normal", "hard", "brutal")
             for s in (0, 1, 2)]
    with Pool(7) as p:
        viejo = p.map(t.oficial, [("actual",) + c for c in casos])
        nuevo = p.map(t.oficial, [(v1,) + c for c in casos])
        assert viejo == nuevo
        print(f"OK el campeon anterior traducido da los mismos dias ({len(casos)} episodios)")
        gs = [v1] + [aleatorio(rng) for _ in range(40)]
        tareas = [(g, e, d, 2.0, rng.randrange(900)) for g in gs for e in ESC
                  for d in (rng.choice(("normal", "hard", "brutal")),)]
        ofi = p.map(t.oficial, tareas)
        rap = [x[0] for x in p.map(t.rapido, tareas)]
        assert ofi == rap, [(a, b) for a, b in zip(ofi, rap) if a != b][:5]
        print(f"OK rapido == oficial ({len(tareas)} episodios, "
              f"{len(set(ofi))} duraciones distintas)")
    print("TODO OK")


if __name__ == "__main__":
    main()
