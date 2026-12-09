"""P8 · ¿Cuánto sube el reconocimiento con mejores features, aumento y ensambles?

Misma validación que P1 (dejando fuera a cada una de las 9 personas de UAEMex
que no son de prueba), mismas particiones y mismas semillas: la línea base
`gru` es exactamente la GRU de P1. Cada miembro se entrena una vez por
pliegue y se guardan sus probabilidades; cada variante es un miembro solo o
un ensamble de miembros (`modelos.combinar`: promedio pesado del logaritmo de
las probabilidades), así que todas las comparaciones son pareadas por persona.

Lo que se prueba (ver docs/NOTAS_ESTUDIO.md, hito 7):
- geometría de la mano (secuencias.con_geometria): ángulos de los dedos y
  distancias entre puntas, que no cambian con el giro ni la escala;
- apagar cuadros (aumento.apagar_cuadros): simula las manos que MediaPipe
  pierde, el fallo más común en UAEMex; también con probabilidad 0.3, con
  aumento más fuerte (intensidad 2) y con 100 épocas;
- ensamble de semillas: promediar 3 GRU que solo difieren en la semilla, y
  3 más que leen la seña al revés en el tiempo;
- cabeza lineal (modelos.ModeloLineal), sola y ensamblada con las GRU: con y
  sin geometría, con y sin medias por tramos, con y sin copias aumentadas;
- con --otra-extraccion, las variantes principales con otra extracción de
  las mismas fotos (p. ej. extraer.py --recortes), comparadas por persona.

Regla de decisión, fijada antes de correr: apagar 0.15, λ = 0.3 por columna,
peso 0.5 GRU / 0.5 lineal y 3 semillas se fijaron de antemano; los tramos
(mitades y tercios) y las 4 copias aumentadas de la cabeza lineal salieron de
un tamiz exploratorio con esta misma validación, así que su ganancia es algo
optimista. Un cambio se adopta solo si su media top-1 supera a la de su
referencia (REFERENCIAS) y la prueba de Wilcoxon pareada por persona da
p < 0.05. Las personas de prueba (10 y 11) no se tocan.

Con --cache se guardan las probabilidades de cada miembro (fuera de git)
para agregar variantes sin volver a entrenar.

Uso:
    python -m lsm.palabras.experimentos.p8_mejoras datos/secuencias_uaemex.npz \\
        --otra-extraccion datos/secuencias_uaemex_recortes.npz [--cache datos/p8_cache]
"""

import argparse
import json
from functools import partial
from pathlib import Path

import numpy as np

from ...experimentos.comun import entorno
from ..modelos import ConfigGRU, ConfigLineal, ModeloGRU, ModeloLineal, combinar
from ..conjunto import leer_secuencias
from .comun import comparacion_pareada, dejando_una_persona_fuera, evaluar, preparar, resumir_metricas

SEMILLAS = (0, 1, 2)
APAGAR = 0.15


def _grus(prefijo, semillas=SEMILLAS, **config):
    return {f"{prefijo}_s{s}": partial(ModeloGRU, ConfigGRU(semilla=s, **config)) for s in semillas}


def _promedio(nombres, peso=1.0):
    return {n: peso / len(nombres) for n in nombres}


def _semillas(prefijo):
    return [f"{prefijo}_s{s}" for s in SEMILLAS]


MIEMBROS = {
    **_grus("gru"),
    **_grus("geo", geometria=True),
    **_grus("geo_apagar", geometria=True, apagar=APAGAR),
    **_grus("geo_apagar30", (0,), geometria=True, apagar=0.3),
    **_grus("geo_apagar_e100", (0,), geometria=True, apagar=APAGAR, epocas=100),
    **_grus("geo_apagar_inv", geometria=True, apagar=APAGAR, invertir=True),
    **_grus("geo_apagar_fuerte", (0,), geometria=True, apagar=APAGAR, intensidad=2.0),
    "lineal": partial(ModeloLineal, ConfigLineal()),
    "lineal_sin_tramos": partial(ModeloLineal, ConfigLineal(tramos=())),
    "lineal_sin_geo": partial(ModeloLineal, ConfigLineal(geometria=False)),
    "lineal_aumento": partial(ModeloLineal, ConfigLineal(copias_aumentadas=4)),
}


GEO_APAGAR_6 = _semillas("geo_apagar") + _semillas("geo_apagar_inv")

VARIANTES = {
    "base": {"gru_s0": 1.0},
    "base_semilla_1": {"gru_s1": 1.0},
    "base_semilla_2": {"gru_s2": 1.0},
    "base_3_semillas": _promedio(_semillas("gru")),
    "geometria": {"geo_s0": 1.0},
    "geometria_3_semillas": _promedio(_semillas("geo")),
    "geo_apagar": {"geo_apagar_s0": 1.0},
    "geo_apagar_3_semillas": _promedio(_semillas("geo_apagar")),
    "geo_apagar_0.3": {"geo_apagar30_s0": 1.0},
    "geo_apagar_aumento_fuerte": {"geo_apagar_fuerte_s0": 1.0},
    "geo_apagar_100_epocas": {"geo_apagar_e100_s0": 1.0},
    "geo_apagar_invertida_3_semillas": _promedio(_semillas("geo_apagar_inv")),
    "geo_apagar_6": _promedio(GEO_APAGAR_6),
    "lineal": {"lineal": 1.0},
    "lineal_sin_tramos": {"lineal_sin_tramos": 1.0},
    "lineal_sin_geo": {"lineal_sin_geo": 1.0},
    "lineal_aumento": {"lineal_aumento": 1.0},
    "base_3_semillas+lineal": {**_promedio(_semillas("gru"), 0.5), "lineal": 0.5},
    "geometria_3_semillas+lineal": {**_promedio(_semillas("geo"), 0.5), "lineal": 0.5},
    "geo_apagar_3_semillas+lineal": {**_promedio(_semillas("geo_apagar"), 0.5), "lineal": 0.5},
    "geo_apagar_3_semillas+lineal_sin_tramos": {**_promedio(_semillas("geo_apagar"), 0.5), "lineal_sin_tramos": 0.5},
    "geo_apagar_3_semillas+lineal_aumento": {**_promedio(_semillas("geo_apagar"), 0.5), "lineal_aumento": 0.5},
    "geo_apagar_6+lineal": {**_promedio(GEO_APAGAR_6, 0.5), "lineal": 0.5},
    "geo_apagar_6+lineal_aumento": {**_promedio(GEO_APAGAR_6, 0.5), "lineal_aumento": 0.5},
}

# Las que se repiten con la otra extracción (--otra-extraccion), comparadas con la actual.
VARIANTES_EXTRACCION = ("base", "base_3_semillas", "geo_apagar_3_semillas", "lineal", "lineal_aumento",
                        "geo_apagar_3_semillas+lineal", "geo_apagar_3_semillas+lineal_aumento", "geo_apagar_6+lineal",
                        "geo_apagar_6+lineal_aumento")

# Cada variante se compara con la línea base y con la variante de la que sale.
REFERENCIAS = {
    "base_3_semillas": "base",
    "geometria": "base",
    "geometria_3_semillas": "base_3_semillas",
    "geo_apagar": "geometria",
    "geo_apagar_3_semillas": "geometria_3_semillas",
    "geo_apagar_0.3": "geo_apagar",
    "geo_apagar_aumento_fuerte": "geo_apagar",
    "geo_apagar_100_epocas": "geo_apagar",
    "geo_apagar_invertida_3_semillas": "geo_apagar_3_semillas",
    "geo_apagar_6": "geo_apagar_3_semillas",
    "lineal": "lineal_sin_tramos",
    "lineal_sin_geo": "lineal",
    "lineal_aumento": "lineal",
    "base_3_semillas+lineal": "base_3_semillas",
    "geometria_3_semillas+lineal": "geometria_3_semillas",
    "geo_apagar_3_semillas+lineal": "geo_apagar_3_semillas",
    "geo_apagar_3_semillas+lineal_sin_tramos": "geo_apagar_3_semillas+lineal",
    "geo_apagar_3_semillas+lineal_aumento": "geo_apagar_3_semillas+lineal",
    "geo_apagar_6+lineal": "geo_apagar_3_semillas+lineal",
    "geo_apagar_6+lineal_aumento": "geo_apagar_6+lineal",
}


def probabilidades_de(nombre, datos, y, K, procesos, cache):
    """{persona: P} del miembro, entrenando o leyendo del caché."""
    archivo = cache / f"{nombre}.npz" if cache else None
    if archivo and archivo.exists():
        with np.load(archivo) as z:
            return {p: z[p] for p in z.files}
    _, salidas = dejando_una_persona_fuera(MIEMBROS[nombre], datos, datos.X, y, K, procesos)
    P = {p: Pp for p, (Pp, _) in salidas.items()}
    if archivo:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(archivo, **P)
    return P


def evaluar_extraccion(ruta, miembros, variantes, procesos, cache):
    """Entrena los miembros que piden las variantes sobre una extracción y evalúa
    cada variante por persona. Devuelve (datos, {variante: resultado})."""
    datos, y, glosas, prueba = preparar([ruta])
    K = len(glosas)
    print(f"{ruta}: {len(datos)} secuencias, {K} glosas, prueba sin tocar: {prueba}", flush=True)
    personas = sorted(set(datos.persona))
    y_de = {p: y[datos.persona == p] for p in personas}
    necesarios = [m for m in miembros if any(m in VARIANTES[v] for v in variantes)] if variantes else miembros
    P = {}
    for nombre in necesarios:
        P[nombre] = probabilidades_de(nombre, datos, y, K, procesos, cache)
        top1 = np.mean([evaluar(P[nombre][p], y_de[p], K)["top1"] for p in personas])
        print(f"  miembro {nombre}: top1 {top1:.3f}", flush=True)
    resultados = {}
    for nombre in variantes or VARIANTES:
        pesos = VARIANTES[nombre]
        if not set(pesos) <= set(P):
            continue
        por_persona = {p: evaluar(combinar([P[m][p] for m in pesos], list(pesos.values())), y_de[p], K)
                       for p in personas}
        resultados[nombre] = {"pesos": pesos, "resumen": resumir_metricas(por_persona), "por_persona": por_persona}
        r = resultados[nombre]["resumen"]
        print(f"  {nombre}: top1 {r['top1']['media']:.3f} ± {r['top1']['desviacion']:.3f}, "
              f"top5 {r['top5']['media']:.3f}", flush=True)
    return datos, resultados, sorted(prueba)


def deteccion(ruta):
    vistas = np.isfinite(leer_secuencias(ruta)["manos"][:, :, 0, 0])
    return {"cuadros": int(len(vistas)), "sin_mano": float((~vistas.any(axis=1)).mean()),
            "dos_manos": float(vistas.all(axis=1).mean())}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("uaemex", type=Path)
    ap.add_argument("--miembros", nargs="+", default=list(MIEMBROS))
    ap.add_argument("--otra-extraccion", type=Path, help="p. ej. datos/secuencias_uaemex_recortes.npz")
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--salida", type=Path, default=Path("resultados/p8_mejoras.json"))
    ap.add_argument("--procesos", type=int, default=6)
    args = ap.parse_args()

    datos, variantes, prueba = evaluar_extraccion(args.uaemex, args.miembros, None, args.procesos, args.cache)
    for nombre, v in variantes.items():
        for referencia in ("base", REFERENCIAS.get(nombre)):
            if referencia in variantes and referencia != nombre:
                v["contra_" + referencia] = comparacion_pareada(variantes[referencia]["por_persona"], v["por_persona"])
    salida = {
        "experimento": "P8 mejoras de la GRU de palabras, dejando una persona fuera (UAEMex)",
        "datos": {"archivo": str(args.uaemex), "secuencias": len(datos), "personas_prueba_sin_tocar": prueba},
        "miembros": {n: {"config": vars(MIEMBROS[n].args[0])} for n in args.miembros},
        "variantes": variantes,
    }
    if args.otra_extraccion:
        otra_cache = args.cache / args.otra_extraccion.stem if args.cache else None
        _, otras, _ = evaluar_extraccion(args.otra_extraccion, args.miembros, VARIANTES_EXTRACCION, args.procesos,
                                         otra_cache)
        for nombre, v in otras.items():
            v["contra_extraccion_actual"] = comparacion_pareada(variantes[nombre]["por_persona"], v["por_persona"])
        salida["otra_extraccion"] = {"archivo": str(args.otra_extraccion), "variantes": otras,
                                     "deteccion": {"actual": deteccion(args.uaemex),
                                                   "otra": deteccion(args.otra_extraccion)}}
    salida["entorno"] = entorno()
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(salida, indent=2, ensure_ascii=False))
    print(f"escrito {args.salida}")


if __name__ == "__main__":
    main()
