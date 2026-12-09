"""La validación de los experimentos de palabras desde N20: T5 (p1 y p2) más el corpus22.

- T5 (datos/secuencias_t5_validacion.npz): webcam de p1 y p2 con web/grabar.html, 11 glosas × 10
  repeticiones, 220 señas. Es la validación con que decidió P14.
- corpus22 (datos/secuencias_corpus22.npz, importar_corpus22): 5 personas de otro corpus (Zenodo
  23744039), 9 glosas, 687 señas, muy desbalanceado (c22_01 trae 360 y c22_04, 46).

Juntas son 7 personas. La cifra principal es el top-1 MACRO POR PERSONA: el top-1 de cada persona,
entre todas las glosas del modelo, y luego el promedio de las 7 con el mismo peso, para que las 360
señas de c22_01 no decidan solas. comun.prueba_por_celdas sirve igual (cada celda persona × glosa
pesa lo mismo: 22 de T5 y 43 del corpus22).

Estas filas NUNCA entrenan: comprobar_entrenamiento falla si se cuela una. La prueba final (todas
las sesiones de p4, uaemex-10 y 11) no está aquí; comun.preparar la rechaza.

Desde P18 (N24) hay otra validación, la de P18 (ARCHIVOS_P18, es_validacion_p18): las sesiones de p5 a p9
(5 personas nuevas, grabadas el 2026-12-08 con web/grabar.html, 692 señas de 32 glosas en
datos/secuencias_p5p9_validacion.npz) más el corpus22: 10 personas. Ahí las sesiones de T5 de p1 y p2 ya no
validan: P18 las prueba en el entrenamiento. Lo de arriba (T5 + corpus22) no cambia: es lo que usaron N20 y P17.

Uso en un experimento:
    datos, y, glosas, _ = preparar([UAEMEX, ITESO, CICESE, *ARCHIVOS], recortes=RECORTES)
    validacion = es_validacion(datos.dataset, datos.ident)
    entrena = ~validacion & ...
    comprobar_entrenamiento(datos.dataset[entrena], datos.ident[entrena])
    P = modelo.probabilidades(datos.X[validacion])
    resumen = resumir(P, y[validacion], datos.persona[validacion])   # resumen["top1_macro"]
"""

from functools import cache
from pathlib import Path

import numpy as np

T5 = Path("datos/secuencias_t5_validacion.npz")
CORPUS22 = Path("datos/secuencias_corpus22.npz")
ARCHIVOS = (T5, CORPUS22)
PERSONAS_T5 = ("propio-p1", "propio-p2")
PERSONAS_CORPUS22 = tuple(f"corpus22-c22_0{i}" for i in range(1, 6))
PERSONAS = PERSONAS_T5 + PERSONAS_CORPUS22

# La validación de P18 (N24): p5–p9 y el corpus22. Las sesiones de T5 de p1 y p2 no están aquí.
P5P9 = Path("datos/secuencias_p5p9_validacion.npz")
ARCHIVOS_P18 = (P5P9, CORPUS22)
PERSONAS_P5P9 = tuple(f"propio-p{i}" for i in range(5, 10))
PERSONAS_P18 = PERSONAS_P5P9 + PERSONAS_CORPUS22


@cache
def sesiones_t5():
    """Los ident de las señas de T5: en el dataset propio también hay sesiones que no son de T5."""
    from ..conjunto import leer_secuencias
    return frozenset(str(i) for i in leer_secuencias(T5)["ident"])


def es_validacion(dataset, ident):
    """Máscara de las filas de validación de un conjunto armado con comun.preparar."""
    dataset, ident = np.asarray(dataset).astype(str), np.asarray(ident).astype(str)
    return ((dataset == "propio") & np.isin(ident, list(sesiones_t5()))) | (dataset == "corpus22")


def comprobar_entrenamiento(dataset, ident):
    """Falla si alguna fila de entrenamiento es de validación."""
    coladas = int(np.sum(es_validacion(dataset, ident)))
    if coladas:
        raise ValueError(f"{coladas} señas de validación (T5 o corpus22) en el entrenamiento")


def top1_por_persona(P, y, persona):
    """{persona: top-1}; P son probabilidades (o log-probabilidades) por glosa, una fila por seña."""
    bien = np.asarray(P).argmax(axis=1) == np.asarray(y)
    persona = np.asarray(persona).astype(str)
    return {p: float(np.mean(bien[persona == p])) for p in sorted(set(persona))}


def top1_macro(P, y, persona, personas=PERSONAS):
    """Promedio, con el mismo peso, del top-1 de cada persona. Falla si falta alguna de `personas`."""
    por_persona = top1_por_persona(P, y, persona)
    faltan = sorted(set(personas) - set(por_persona))
    if faltan:
        raise ValueError(f"faltan personas de validación: {faltan}")
    return float(np.mean([por_persona[p] for p in personas]))


def resumir(P, y, persona):
    """Lo que un experimento reporta de la validación: el macro de las 7 personas (el que decide),
    el de cada parte, el top-1 de cada persona, el top-1 por seña (micro) y cuántas señas son."""
    persona = np.asarray(persona).astype(str)
    por_persona = top1_por_persona(P, y, persona)
    return {"top1_macro": top1_macro(P, y, persona),
            "top1_macro_t5": top1_macro(P, y, persona, PERSONAS_T5),
            "top1_macro_corpus22": top1_macro(P, y, persona, PERSONAS_CORPUS22),
            "top1_por_persona": por_persona,
            "top1_por_sena": float(np.mean(np.asarray(P).argmax(axis=1) == np.asarray(y))),
            "senas_por_persona": {p: int(np.sum(persona == p)) for p in por_persona}}


def es_validacion_p18(dataset, persona):
    """Máscara de las filas de la validación de P18: p5–p9 (dataset propio) y el corpus22."""
    dataset, persona = np.asarray(dataset).astype(str), np.asarray(persona).astype(str)
    return ((dataset == "propio") & np.isin(persona, list(PERSONAS_P5P9))) | (dataset == "corpus22")


def comprobar_entrenamiento_p18(dataset, persona):
    """Falla si alguna fila de entrenamiento es de la validación de P18 (p5–p9 o corpus22)."""
    coladas = int(np.sum(es_validacion_p18(dataset, persona)))
    if coladas:
        raise ValueError(f"{coladas} señas de validación (p5–p9 o corpus22) en el entrenamiento")
