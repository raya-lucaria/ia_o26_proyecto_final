"""B1: la prueba final del modelo de la página. Se corre UNA sola vez, con el modelo ya congelado y publicado.

    PYTHONPATH=src python -m lsm.palabras.experimentos.b1_prueba_final modelos/palabras.json --ejecutar-final

Mide el `palabras.json` que usa la página, sin entrenar nada, en las personas reservadas antes de ver resultados:

- uaemex-10 y uaemex-11: fotos de UAEMex con sus tres extracciones, como las midió P9.
- p4: la sesión de webcam del 2026-12-03 (`datos/secuencias_prueba_final.npz`, de
  `importar_propios --prueba-final`). Las sesiones de p4 del 2026-12-06 no cuentan: se midieron con el modelo
  publicado antes de congelarlo (README), así que ya no son una prueba limpia.
- Letras: las personas 18 y 20 de D1, con la receta congelada de E2 (`p9_prueba_final.letras`).

Antes de abrir la prueba comprueba que el modelo es el publicado (tamaño y huella de `descargar_modelos.HUELLAS`)
y que el resultado no existe. Escribe `resultados/b1_prueba_final.json` con las huellas del modelo y de los datos.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from ...descargar_modelos import HUELLAS
from ..conjunto import cargar
from ..pagina import probabilidades
from ..revisar_modelo_pagina import no_se, umbral_efectivo
from .p9_confirmacion import RECORTES, UAEMEX
from .p9_prueba_final import letras, wilson

PRUEBA_FINAL = Path("datos/secuencias_prueba_final.npz")
SALIDA = Path("resultados/b1_prueba_final.json")
PERSONAS_UAEMEX = ("uaemex-10", "uaemex-11")
PERSONA_WEBCAM = "propio-p4"
SESION_LIMPIA = "sesion_p4_2026-12-03-19-02"  # la única de p4 que nunca se midió antes de congelar


def huella(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def comprobar_publicado(ruta):
    """Falla si el modelo no es el que publica la demo: la prueba final mide solo el modelo congelado."""
    tamano, prefijo = HUELLAS["palabras.json"]
    if Path(ruta).stat().st_size != tamano or not huella(ruta).startswith(prefijo):
        raise ValueError(f"{ruta} no es el palabras.json publicado (descargar_modelos.HUELLAS): "
                         "congela y publica el modelo antes de la prueba final")


def elegir_prueba(datos):
    """Las señas de la prueba: uaemex-10 y 11 completas, y de p4 solo la sesión limpia."""
    uaemex = np.isin(datos.persona, PERSONAS_UAEMEX)
    p4 = datos.persona == PERSONA_WEBCAM
    limpia = p4 & np.char.startswith(datos.ident.astype(str), SESION_LIMPIA)
    faltan = set(PERSONAS_UAEMEX) - set(datos.persona[uaemex])
    if faltan or not limpia.any():
        raise ValueError(f"faltan datos de la prueba final: {sorted(faltan) or [SESION_LIMPIA]}")
    return uaemex | limpia, int((p4 & ~limpia).sum())


def medir_persona(P, y):
    """Top-1, top-5 e intervalo de Wilson (descriptivo: las señas de una persona no son independientes)."""
    aciertos = int(np.sum(P.argmax(1) == y))
    top5 = np.argsort(-P, axis=1)[:, :5]
    return {"n": len(y), "aciertos": aciertos, "top1": aciertos / len(y),
            "top5": float(np.mean([yi in fila for yi, fila in zip(y, top5)])),
            "ic95_wilson_descriptivo": wilson(aciertos, len(y))}


def medir(modelo, datos):
    """Mide el modelo en las señas de `datos`, por persona y con el «no sé» como lo aplica la página."""
    ajenas = sorted(set(datos.glosa) - set(modelo["glosas"]))
    if ajenas:
        raise ValueError(f"glosas de la prueba que el modelo no conoce: {ajenas}")
    y = np.array([modelo["glosas"].index(g) for g in datos.glosa])
    P = probabilidades(modelo, datos.X)
    umbral = umbral_efectivo(modelo.get("umbral"))
    por_persona = {}
    for persona in sorted(set(datos.persona)):
        suyas = datos.persona == persona
        por_persona[str(persona)] = {**medir_persona(P[suyas], y[suyas]),
                                     "no_se": no_se(P[suyas], y[suyas], umbral)}
    uaemex = [por_persona[p]["top1"] for p in PERSONAS_UAEMEX if p in por_persona]
    return {"umbral_efectivo": umbral, "por_persona": por_persona,
            "top1_media_uaemex_10_11": float(np.mean(uaemex)) if uaemex else None,
            "top1_media_personas": float(np.mean([r["top1"] for r in por_persona.values()]))}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("modelo", type=Path, help="el palabras.json publicado y congelado")
    ap.add_argument("--ejecutar-final", action="store_true", help="confirmar que el modelo está congelado")
    ap.add_argument("--uaemex", type=Path, default=UAEMEX)
    ap.add_argument("--recortes", type=Path, default=RECORTES)
    ap.add_argument("--prueba-final", type=Path, default=PRUEBA_FINAL)
    ap.add_argument("--d1", type=Path, default=Path("datos/landmarks_d1.csv"))
    ap.add_argument("--ajuste", type=Path, default=Path("resultados/e2_ajuste.json"))
    ap.add_argument("--salida", type=Path, default=SALIDA)
    args = ap.parse_args()
    if not args.ejecutar_final:
        ap.error("prueba reservada: hace falta --ejecutar-final, una sola vez, con el modelo congelado")
    if args.salida.exists():
        ap.error(f"no se sobrescribe una prueba final existente: {args.salida}")
    for ruta in (args.modelo, args.uaemex, args.recortes, args.prueba_final, args.d1, args.ajuste):
        if not ruta.is_file():
            ap.error(f"falta {ruta}")
    comprobar_publicado(args.modelo)

    modelo = json.loads(args.modelo.read_text())
    datos = cargar([args.uaemex, args.prueba_final], t=modelo["T"], recortes=args.recortes)
    prueba, p4_excluidas = elegir_prueba(datos)
    datos = datos.filtrar(prueba)
    salida = {
        "que_es": __doc__.split("\n\n")[0],
        "modelo": {"archivo": args.modelo.name, "sha256": huella(args.modelo), "temperatura": modelo.get("temperatura"),
                   "umbral": modelo.get("umbral")},
        "datos_sha256": {str(r): huella(r) for r in (args.uaemex, args.recortes, args.prueba_final)},
        "senas_p4_excluidas_por_no_ser_limpias": p4_excluidas,
        "nota_ic": "Wilson por seña es descriptivo: las señas de una persona pueden estar correlacionadas",
        "palabras": medir(modelo, datos),
        "letras_d1": letras(args.d1, args.ajuste),
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("x", encoding="utf-8") as archivo:
        json.dump(salida, archivo, indent=2, ensure_ascii=False)
        archivo.write("\n")
    print(json.dumps(salida["palabras"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
