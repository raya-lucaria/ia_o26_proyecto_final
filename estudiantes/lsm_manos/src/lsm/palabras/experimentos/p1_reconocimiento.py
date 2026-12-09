"""P1 · ¿Qué tan bien se reconocen palabras de personas que el modelo nunca vio?

Validación dejando una persona fuera, sobre las personas de UAEMex que no son
de prueba (las de prueba no se tocan). En cada pliegue se entrena con las
demás personas (y con ITESO si se pasa su archivo) y se evalúa en la persona
fuera, solo con sus señas de UAEMex.

Métricas por persona: exactitud top-1 y top-5 y F1 macro; se reporta la
media, la desviación y la peor persona.

Con el modelo de la página (N3, «P1 con propios con el modelo de P9»):
- `--recortes` entrena con las 3 extracciones de UAEMex, como se entrenó el modelo de la
  página (P9); sin él, «pagina» vería una sola extracción y daría un tercio de los pasos.
- `--personas` corre solo esos pliegues (p. ej. propio-p1 propio-p2).
- `--referencia` compara, seña por seña, con un modelo de la misma receta que no vio a
  nadie del dataset propio (datos/p13_cache/base/propios.npz, la «base» de P13): cuenta celdas
  persona × glosa, porque las 10 repeticiones de una glosa se grabaron seguidas.
Ninguna sesión p4 ni uaemex-10/11 entran (prueba final, B1): preparar falla si viene alguna. El
json guarda la huella de cada archivo y las sesiones propias que entraron.

Uso:
    python -m lsm.palabras.experimentos.p1_reconocimiento datos/secuencias_uaemex.npz \
        [--iteso datos/secuencias_iteso.npz] [--modelos knn logistica svm mlp gru]
    python -m lsm.palabras.experimentos.p1_reconocimiento datos/secuencias_uaemex.npz \
        --iteso datos/secuencias_iteso.npz --propios datos/secuencias_propias.npz \
        --recortes datos/secuencias_uaemex_recortes.npz --modelos pagina \
        --personas propio-p1 propio-p2 --procesos 2 \
        --referencia datos/p13_cache/base/propios.npz --salida resultados/p1_propios_p9.json
"""

import argparse
import json
from pathlib import Path

import numpy as np

from ...experimentos.comun import entorno
from ..modelos import MODELOS
from .comun import (dejando_una_persona_fuera, huella, linea, personas_de_validacion, preparar, procedencia,
                    prueba_por_celdas, resumir_metricas)


def glosas_de_las_demas(datos, personas):
    """{persona: glosas que grabó alguien MÁS del dataset propio}: las que su pliegue sí vio con
    webcam al entrenar (ella queda fuera de su propio pliegue)."""
    propias = datos.dataset == "propio"
    return {p: set(map(str, datos.glosa[propias & (datos.persona != p)])) for p in personas}


def comparar_con_referencia(salidas, glosas, referencia, otras_personas):
    """salidas: {persona: (P, y)} de los pliegues; referencia: {"P", "y", "persona"} de las mismas
    señas (en el mismo orden por persona) con un modelo que no vio el dataset propio;
    otras_personas: {persona: glosas que grabó otra persona del dataset propio}, las que el
    pliegue sí vio con webcam al entrenar. Devuelve top-1 de los dos, la prueba por celdas y el
    top-1 separado entre glosas vistas con webcam y no vistas. Solo cuentan las personas que
    vienen en la referencia; si no viene ninguna, None."""
    salidas = {p: s for p, s in salidas.items() if p in set(referencia["persona"])}
    if not salidas:
        return None
    bien, bien_ref, quien, cual = [], [], [], []
    por_persona = {}
    for p, (P, y) in sorted(salidas.items()):
        suyas = referencia["persona"] == p
        if not np.array_equal(referencia["y"][suyas], y):
            raise ValueError(f"la referencia no trae las mismas señas de {p} en el mismo orden")
        b, b_ref = P.argmax(axis=1) == y, referencia["P"][suyas].argmax(axis=1) == y
        vistas = np.isin([glosas[k] for k in y], sorted(otras_personas.get(p, ())))
        por_persona[p] = {
            "top1": float(b.mean()), "top1_referencia": float(b_ref.mean()),
            "glosas_vistas_con_webcam": int(len(set(y[vistas]))),
            "glosas_no_vistas_con_webcam": int(len(set(y[~vistas]))),
            "top1_glosas_vistas": float(b[vistas].mean()) if vistas.any() else None,
            "top1_glosas_vistas_referencia": float(b_ref[vistas].mean()) if vistas.any() else None,
            "top1_glosas_no_vistas": float(b[~vistas].mean()) if (~vistas).any() else None,
            "top1_glosas_no_vistas_referencia": float(b_ref[~vistas].mean()) if (~vistas).any() else None,
        }
        bien.append(b), bien_ref.append(b_ref), quien.append(np.full(len(y), p)), cual.append(y)
    bien, bien_ref, quien, cual = map(np.concatenate, (bien, bien_ref, quien, cual))
    return {"top1": float(bien.mean()), "top1_referencia": float(bien_ref.mean()), "por_persona": por_persona,
            "prueba_por_celdas": prueba_por_celdas(bien_ref, bien, quien, cual)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("uaemex", type=Path)
    ap.add_argument("--iteso", type=Path)
    ap.add_argument("--propios", type=Path, help="datos/secuencias_propias.npz")
    ap.add_argument("--recortes", type=Path,
                    help="datos/secuencias_uaemex_recortes.npz: entrenar con las 3 extracciones, como la página")
    ap.add_argument("--modelos", nargs="+", choices=list(MODELOS), default=["knn", "logistica", "svm", "mlp", "gru"],
                    help="«lineal» y «pagina» (el ensamble de P9) también se pueden pedir")
    ap.add_argument("--personas", nargs="+", help="solo estos pliegues (por omisión, todas las de validación)")
    ap.add_argument("--referencia", type=Path,
                    help="npz con P, y y persona de las señas propias con un modelo que no las vio")
    ap.add_argument("--salida", type=Path, default=Path("resultados/p1_palabras.json"))
    ap.add_argument("--procesos", type=int, default=6)
    args = ap.parse_args()

    rutas = [args.uaemex] + [r for r in (args.iteso, args.propios) if r]
    datos, y, glosas, prueba = preparar(rutas, recortes=args.recortes)
    K = len(glosas)
    print(f"{len(datos)} secuencias, {K} glosas, prueba sin tocar: {prueba}", flush=True)
    personas = sorted(args.personas) if args.personas else personas_de_validacion(datos)
    otras = glosas_de_las_demas(datos, personas)
    referencia = None
    if args.referencia:
        with np.load(args.referencia) as z:
            referencia = {k: z[k] for k in ("P", "y", "persona")}

    resultados = {}
    for nombre in args.modelos:
        por_persona, salidas = dejando_una_persona_fuera(MODELOS[nombre], datos, datos.X, y, K, args.procesos,
                                                         personas)
        resultados[nombre] = {"resumen": resumir_metricas(por_persona), "por_persona": por_persona}
        if referencia is not None:
            resultados[nombre]["comparacion_con_referencia"] = comparar_con_referencia(salidas, glosas, referencia, otras)
        print(linea(nombre, resultados[nombre]["resumen"]), flush=True)

    salida = {
        "experimento": "P1 reconocimiento de palabras aisladas, dejando una persona fuera",
        "datos": {"archivos": [str(r) for r in rutas], "recortes": str(args.recortes) if args.recortes else None,
                  "secuencias": len(datos), "glosas": K, "personas_validacion": personas,
                  "personas_prueba_sin_tocar": prueba,
                  **procedencia(rutas + [r for r in (args.recortes,) if r], datos)},
        "referencia": str(args.referencia) if args.referencia else None,
        "referencia_sha256": huella(args.referencia) if args.referencia else None,
        "modelos": resultados,
        "entorno": entorno(),
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(salida, indent=2, ensure_ascii=False))
    print(f"escrito {args.salida}")


if __name__ == "__main__":
    main()
