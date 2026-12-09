"""Prueba final reservada: ejecutar UNA vez, tras congelar la receta del modelo.

Prepara P8 (solo UAEMex), P9 (UAEMex + ITESO) y letras D1. No se ejecuta
al importarlo ni con --ayuda. Requiere --ejecutar-final y no sobrescribe el JSON.
"""

import argparse
import json
from functools import partial
from pathlib import Path

import numpy as np

from ...datos import PARTICIPANTES_PRUEBA
from ...entrenar import K as K_LETRAS, cargar_landmarks, entrenar_red, predecir_letras
from ...evaluar import metricas
from ...experimentos.e3_ablaciones import config_elegida
from ..conjunto import cargar
from ..modelos import (ConfigGRU, ConfigLineal, MODELO_PAGINA, ModeloEnsamble, ModeloGRU, ModeloLineal)
from .comun import evaluar

PRUEBA_UAEMEX = ("uaemex-10", "uaemex-11")
P8_GRUS = tuple((partial(ModeloGRU, ConfigGRU(geometria=True, apagar=0.15,
                                            invertir=invertir, semilla=semilla)), 0.5 / 6)
                for invertir in (False, True) for semilla in range(3))
P8 = partial(ModeloEnsamble, (*P8_GRUS, (partial(ModeloLineal, ConfigLineal(copias_aumentadas=4)), 0.5)))


def wilson(aciertos, total, z=1.959963984540054):
    """Intervalo binomial descriptivo; las señas de una persona no son independientes."""
    if total <= 0:
        raise ValueError("no hay observaciones de prueba")
    p = aciertos / total
    centro = (p + z * z / (2 * total)) / (1 + z * z / total)
    radio = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [float(max(0, centro - radio)), float(min(1, centro + radio))]


def separar(personas, reservadas):
    prueba = np.isin(personas, reservadas)
    if set(personas[prueba]) != set(reservadas):
        raise ValueError(f"faltan personas reservadas: {set(reservadas) - set(personas[prueba])}")
    if not (~prueba).any():
        raise ValueError("no hay datos de entrenamiento")
    return ~prueba, prueba


def palabras(rutas, recortes, fabrica):
    datos = cargar(rutas, recortes=recortes)
    entrenar, prueba = separar(datos.persona, PRUEBA_UAEMEX)
    if np.any(datos.dataset[prueba] != "uaemex"):
        raise ValueError("la prueba de palabras debe contener solo UAEMex")
    glosas = sorted(set(datos.glosa[entrenar]))
    indice = {g: i for i, g in enumerate(glosas)}
    if not set(datos.glosa[prueba]) <= set(glosas):
        raise ValueError("hay glosas de prueba ausentes del entrenamiento")
    y = np.array([indice[g] for g in datos.glosa])
    modelo = fabrica().ajustar(datos.X[entrenar], y[entrenar], len(glosas), persona=datos.persona[entrenar])
    por_persona = {}
    for persona in PRUEBA_UAEMEX:
        suyas = datos.persona == persona
        P = modelo.probabilidades(datos.X[suyas])
        m = evaluar(P, y[suyas], len(glosas))
        aciertos = int(np.sum(P.argmax(axis=1) == y[suyas]))
        por_persona[persona] = {**m, "n": int(suyas.sum()), "aciertos": aciertos,
                                "ic95_wilson_descriptivo": wilson(aciertos, int(suyas.sum()))}
    return {"entrenamiento_n": int(entrenar.sum()), "glosas": len(glosas), "por_persona": por_persona,
            "top1_media_personas": float(np.mean([m["top1"] for m in por_persona.values()]))}


def letras(csv, ajuste):
    datos = cargar_landmarks(csv)
    prueba = datos.particion == "test"
    if set(datos.participante[prueba]) != PARTICIPANTES_PRUEBA:
        raise ValueError("la partición test de D1 no contiene exactamente 18 y 20")
    entrenar = datos.particion == "train"
    if set(datos.participante[entrenar]) & PARTICIPANTES_PRUEBA:
        raise ValueError("participantes de prueba presentes en entrenamiento")
    config = config_elegida(ajuste)
    red = entrenar_red(datos.features()[entrenar], datos.letra[entrenar], config)
    por_persona = {}
    for p in sorted(PARTICIPANTES_PRUEBA):
        suyas = prueba & (datos.participante == p)
        y = datos.letra[suyas]
        pred = predecir_letras(red, datos.features()[suyas])
        m = metricas(y, pred, K_LETRAS)
        m.pop("confusion")
        aciertos = int(np.sum(y == pred))
        por_persona[str(p)] = {**m, "n": len(y), "aciertos": aciertos,
                               "ic95_wilson_descriptivo": wilson(aciertos, len(y))}
    return {"entrenamiento_n": int(entrenar.sum()), "por_persona": por_persona}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ejecutar-final", action="store_true", help="confirmar que la receta está congelada")
    ap.add_argument("--uaemex", type=Path, default=Path("datos/secuencias_uaemex.npz"))
    ap.add_argument("--recortes", type=Path, default=Path("datos/secuencias_uaemex_recortes.npz"))
    ap.add_argument("--iteso", type=Path, default=Path("datos/secuencias_iteso.npz"))
    ap.add_argument("--d1", type=Path, default=Path("datos/landmarks_d1.csv"))
    ap.add_argument("--ajuste", type=Path, default=Path("resultados/e2_ajuste.json"))
    ap.add_argument("--salida", type=Path, default=Path("resultados/prueba_final.json"))
    args = ap.parse_args()
    if not args.ejecutar_final:
        ap.error("prueba reservada: hace falta --ejecutar-final tras congelar el modelo")
    if args.salida.exists():
        ap.error(f"no se sobrescribe una prueba final existente: {args.salida}")
    for ruta in (args.uaemex, args.recortes, args.iteso, args.d1, args.ajuste):
        if not ruta.is_file():
            ap.error(f"falta {ruta}")
    salida = {
        "protocolo": "receta P9 congelada; personas 10/11 UAEMex y 18/20 D1 vistas una sola vez",
        "nota_ic": "Wilson por seña es descriptivo: las observaciones de una persona pueden estar correlacionadas",
        "p8_solo_uaemex": palabras([args.uaemex], None, P8),
        "p9_pagina": palabras([args.uaemex, args.iteso], args.recortes, MODELO_PAGINA),
        "letras_d1": letras(args.d1, args.ajuste),
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("x", encoding="utf-8") as archivo:
        json.dump(salida, archivo, indent=2, ensure_ascii=False)
        archivo.write("\n")
    print(f"prueba final escrita en {args.salida}")


if __name__ == "__main__":
    main()
