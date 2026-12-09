"""Revisa sesiones de web/grabar.html antes de importarlas.

Uso:
    python -m lsm.palabras.revisar_sesion datos/propios/*.json

Por sesión y por glosa: repeticiones grabadas y válidas, cortes por tiempo,
cuadros sin manos y duración mediana. Los segundos son una estimación a 30 fps:
el JSON no guarda marcas de tiempo. Sale con código 1 si alguna sesión
no debería usarse. Las sesiones grabadas antes de que la página descartara los
cortes por tiempo pueden traerlos; las nuevas ya no.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

MAXIMO_CUADROS = 150  # igual que MAXIMO en web/segmentador.js
MAX_FRACCION_CORTADAS = 0.1
MIN_REPETICIONES = 5  # P4 necesita varias por glosa para adaptar y evaluar


def revisar(sesion):
    """Resumen de una sesión y la lista de problemas (vacía si se puede usar)."""
    muestras = sesion["muestras"]
    largos = [len(m["cuadros"]) for m in muestras]
    cuadros = [c for m in muestras for c in m["cuadros"]]
    por_glosa = Counter(m["glosa"] for m in muestras)
    cortadas = sum(n >= MAXIMO_CUADROS for n in largos)
    sin_mano = sum(all(mano is None for mano in c["manos"]) for c in cuadros) / max(len(cuadros), 1)
    detalle = {}
    for glosa in sorted(por_glosa):
        suyas = [m for m in muestras if m["glosa"] == glosa]
        duraciones = [len(m["cuadros"]) for m in suyas]
        cortadas_glosa = sum(n >= MAXIMO_CUADROS for n in duraciones)
        vacias = sum(n == 0 or all(all(mano is None for mano in c["manos"])
                                    for c in m["cuadros"]) for m, n in zip(suyas, duraciones))
        validas = sum(0 < n < MAXIMO_CUADROS and any(any(mano is not None for mano in c["manos"])
                                                      for c in m["cuadros"])
                      for m, n in zip(suyas, duraciones))
        cuadros_glosa = [c for m in suyas for c in m["cuadros"]]
        detalle[glosa] = {
            "grabadas": len(suyas), "validas": validas, "cortadas_por_tiempo": cortadas_glosa,
            "sin_manos": vacias,
            "duracion_mediana_cuadros": median(duraciones),
            "duracion_estimada_segundos": round(median(duraciones) / 30, 1),
            "cuadros_sin_mano": round(sum(all(mano is None for mano in c["manos"]) for c in cuadros_glosa)
                                      / max(len(cuadros_glosa), 1), 3),
        }

    problemas = []
    if not sesion.get("alias"):
        problemas.append("sin alias")
    if not muestras:
        problemas.append("sin repeticiones")
    elif cortadas / len(muestras) > MAX_FRACCION_CORTADAS:
        problemas.append(f"{cortadas} de {len(muestras)} repeticiones cortadas por tiempo: "
                         "una mano no bajaba al reposo; hay que regrabarla")
    pocas = sorted(g for g, r in detalle.items() if r["validas"] < MIN_REPETICIONES)
    if pocas:
        problemas.append(f"menos de {MIN_REPETICIONES} repeticiones: {', '.join(pocas)}")

    resumen = {"alias": sesion.get("alias", ""), "repeticiones": len(muestras), "glosas": len(por_glosa),
               "cortadas_por_tiempo": cortadas, "cuadros_sin_mano": round(sin_mano, 3),
               "segundos_por_repeticion": round(median(largos) / 30, 1) if largos else 0,
               "por_glosa": detalle}
    return resumen, problemas


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sesiones", type=Path, nargs="+")
    args = ap.parse_args()
    alguna_mala = False
    for ruta in args.sesiones:
        resumen, problemas = revisar(json.loads(ruta.read_text()))
        alguna_mala |= bool(problemas)
        print(f"{ruta.name}: {'NO USAR' if problemas else 'bien'}")
        print("  " + ", ".join(f"{k} {v}" for k, v in resumen.items() if k != "por_glosa"))
        print("  duración en segundos estimada a 30 cuadros/s; el JSON no guarda tiempos reales")
        for glosa, datos in resumen["por_glosa"].items():
            print(f"  {glosa}: {datos['validas']}/{datos['grabadas']} válidas, "
                  f"{datos['cortadas_por_tiempo']} cortadas, {datos['sin_manos']} sin manos, "
                  f"mediana {datos['duracion_mediana_cuadros']} cuadros "
                  f"(~{datos['duracion_estimada_segundos']} s), "
                  f"cuadros sin mano {datos['cuadros_sin_mano']:.1%}")
        for p in problemas:
            print(f"  - {p}")
    sys.exit(1 if alguna_mala else 0)


if __name__ == "__main__":
    main()
