"""Ordena a los competidores de uno o varios torneos (torneo.json) por fuerza.

Usa Bradley-Terry: cada competidor tiene una fuerza f, y la probabilidad de que i le gane a j es sigmoide(fi - fj). Las
fuerzas se ajustan por máxima verosimilitud (una regresión logística) y se muestran en la escala Elo del ajedrez.
"""

import json
from pathlib import Path
import sys

import numpy as np


def cargar(rutas, escenario=None):
    gana = {}
    for ruta in rutas:
        for clave, valor in json.loads(Path(ruta).read_text()).items():
            a, b, lugar, dato = clave.split("|")
            if escenario and lugar != escenario:
                continue
            fila = gana.setdefault((a, b), dict(rondas=0, gana=0, pierde=0))
            if dato in fila:
                fila[dato] += valor
    return gana


def fuerzas(gana):
    nombres = sorted({n for par in gana for n in par})
    indice = {n: i for i, n in enumerate(nombres)}
    f = np.zeros(len(nombres))
    for _ in range(4000):
        gradiente = -f * .01          # ridge: evita fuerzas infinitas de quien nunca pierde
        for (a, b), fila in gana.items():
            i, j = indice[a], indice[b]
            # Un empate cuenta como media victoria.
            victorias = fila["gana"] + .5 * (fila["rondas"] - fila["gana"] - fila["pierde"])
            error = victorias - fila["rondas"] / (1 + np.exp(f[j] - f[i]))
            gradiente[i] += error
            gradiente[j] -= error
        f += gradiente / (max(sum(x["rondas"] for x in gana.values()) / len(nombres), 1))
    return sorted(((f[indice[n]] * 400 / np.log(10) + 1000, n) for n in nombres), reverse=True)


if __name__ == "__main__":
    datos = cargar(sys.argv[1:])
    total = {}
    for (a, b), fila in datos.items():
        for nombre, victorias in ((a, fila["gana"]), (b, fila["pierde"])):
            g, n = total.get(nombre, (0, 0))
            total[nombre] = g + victorias, n + fila["rondas"]
    print(f"{'':>3} {'competidor':>20} {'Elo':>6} {'victorias':>10}")
    for lugar, (elo, nombre) in enumerate(fuerzas(datos), 1):
        g, n = total[nombre]
        print(f"{lugar:>3} {nombre:>20} {elo:6.0f} {g / n:9.1%}")
