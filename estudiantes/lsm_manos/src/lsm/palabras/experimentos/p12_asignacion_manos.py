"""P12 (N14) · ¿Asignar las manos por la pose, y quitar la mano detectada dos veces, mejora el
reconocimiento?

Contexto (diagnóstico de CONADIS, 2026-12-04): MediaPipe a veces detecta dos veces la misma mano;
extraer.py manda la copia al brazo libre y seguir_manos sigue a la copia, así que los brazos quedan
intercambiados el resto de la seña. secuencias.ASIGNACION = "hibrida" deja cada mano en el brazo de
la muñeca de la pose cuando la seña tiene hombros plausibles y quita la mano puesta en el brazo
ajeno; sin hombros plausibles (UAEMex con ropa negra) sigue la continuidad.

PROTOCOLO (fijado antes de reentrenar; el paso A ya se midió al proponerlo, es exploratorio):

A. Sin reentrenar (`sin-reentrenar`): el modelo de la página (modelos/palabras.json) sobre el
   dataset propio (webcam, p1 y p2), con la asignación de siempre y con la híbrida. Top-1 y
   top-5 por persona, entre todas las glosas y solo entre las de la persona, y prueba de McNemar.
   Sirve para decidir si vale la pena reentrenar, no para declarar una mejora.

B. Reentrenando. ACTUALIZADO el 2026-12-07 antes de reentrenar y corrido en p16_asignacion.py (P16), que es el
   protocolo que vale; lo de abajo es la versión del 2026-12-04, que nadie había corrido:
   1. Cambiar web/secuencias.js igual que secuencias.py (ASIGNACION y sinManoAjena) y
      extender la prueba de paridad (tests/test_paridad_palabras.py + exportar.generar_paridad)
      para que cubra un cuadro con la mano duplicada y uno sin hombros. HECHO (2026-12-04):
      exportar.asignacion_de_prueba, con y sin hombros.
   2. Selección: el ensamble de P9 con "continuidad" contra el mismo con "hibrida", dejando una
      persona fuera en UAEMex 01–06 (con ITESO en el entrenamiento, como P9). Además, cada
      variante entrenada con 01–09 + ITESO, evaluada en el dataset propio (p1, p2) entre todas las
      glosas.
   3. REGLA (fija): pasa si (a) la media de top-1 en 01–06 no baja más de 0.005 y (b) en el dataset
      propio el top-1 sube al menos 0.02 con McNemar p < 0.05. Si pasa, confirmación UNA vez en
      07–09 con la misma regla (a). uaemex-10 y 11 no se tocan.
   4. Si se confirma: exportar el modelo con "asignacion": "hibrida" en palabras.json y que la
      página use esa asignación (y "continuidad" si el campo falta), para que modelo y página
      no se desincronicen.

Uso:
    python -m lsm.palabras.experimentos.p12_asignacion_manos sin-reentrenar \\
        --pagina modelos/palabras.json datos/secuencias_propias.npz
"""

import argparse
import json
from math import comb
from pathlib import Path

import numpy as np

from ...experimentos.comun import entorno
from .. import pagina
from .. import secuencias as sec
from ..conjunto import EXTRACCIONES, cargar

SALIDA = Path("resultados/p12_asignacion_sin_reentrenar.json")


def mcnemar(antes, despues):
    """p de dos colas (binomial exacta) sobre los pares discordantes."""
    mejoran = int(np.sum(~antes & despues))
    empeoran = int(np.sum(antes & ~despues))
    n = mejoran + empeoran
    if n == 0:
        return mejoran, empeoran, 1.0
    cola = sum(comb(n, i) for i in range(min(mejoran, empeoran) + 1)) / 2 ** n
    return mejoran, empeoran, float(min(1.0, 2 * cola))


def aciertos(modelo, ruta, asignacion):
    """Por seña: (persona, índice de la glosa en el modelo, logits) con la asignación dada."""
    anterior = sec.ASIGNACION
    sec.ASIGNACION = asignacion
    try:
        datos = cargar([ruta])
    finally:
        sec.ASIGNACION = anterior
    indice = {g: k for k, g in enumerate(modelo["glosas"])}
    conocidas = np.array([g in indice for g in datos.glosa])
    X = np.repeat(datos.X[conocidas][:, None], len(EXTRACCIONES), axis=1)
    y = np.array([indice[g] for g in datos.glosa[conocidas]])
    return datos.persona[conocidas], y, pagina.logits(modelo, X)


def sin_reentrenar(ruta_modelo, ruta_datos, salida=SALIDA):
    modelo = json.loads(Path(ruta_modelo).read_text())
    personas, y, antes = aciertos(modelo, ruta_datos, "continuidad")
    _, _, despues = aciertos(modelo, ruta_datos, "hibrida")
    resultado = {}
    for p in sorted(set(personas)):
        m = personas == p
        suyas = np.unique(y[m])
        fila = {"senas": int(m.sum()), "glosas": len(suyas)}
        for nombre, L in (("continuidad", antes[m]), ("hibrida", despues[m])):
            orden = np.argsort(-L, axis=1)
            restringido = np.where(np.isin(np.arange(L.shape[1]), suyas), L, -np.inf).argmax(axis=1)
            fila[nombre] = {"top1": float(np.mean(orden[:, 0] == y[m])),
                            "top5": float(np.mean((orden[:, :5] == y[m][:, None]).any(axis=1))),
                            "top1_solo_sus_glosas": float(np.mean(restringido == y[m]))}
        mej, emp, pv = mcnemar(antes[m].argmax(1) == y[m], despues[m].argmax(1) == y[m])
        fila["mcnemar_top1"] = {"mejoran": mej, "empeoran": emp, "p": pv}
        resultado[p] = fila
    mej, emp, pv = mcnemar(antes.argmax(1) == y, despues.argmax(1) == y)
    out = {
        "experimento": "P12 paso A: asignación de manos híbrida contra la de siempre, sin reentrenar (exploratorio)",
        "modelo": str(ruta_modelo), "datos": str(ruta_datos), "por_persona": resultado,
        "total": {"senas": int(len(y)), "top1_continuidad": float(np.mean(antes.argmax(1) == y)),
                  "top1_hibrida": float(np.mean(despues.argmax(1) == y)),
                  "mcnemar_top1": {"mejoran": mej, "empeoran": emp, "p": pv}},
        "nota": "Exploratorio: la idea salió de mirar CONADIS y del dataset propio. Decidir con el paso B reentrenado.",
        "entorno": entorno(),
    }
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    a = sub.add_parser("sin-reentrenar")
    a.add_argument("--pagina", type=Path, default=Path("modelos/palabras.json"))
    a.add_argument("datos", type=Path)
    args = ap.parse_args()
    out = sin_reentrenar(args.pagina, args.datos)
    print(json.dumps(out["total"], indent=1))


if __name__ == "__main__":
    main()
