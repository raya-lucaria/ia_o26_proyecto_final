"""P8 (tamiz) · ¿Qué forma de correr MediaPipe recupera más manos en UAEMex?

Antes de volver a extraer todo, se prueban en 200 señas al azar (semilla 0,
solo de las personas de validación) tres maneras de leer las fotos con el
umbral de manos de P7 (0.1):

- imagen: cada foto por separado (la extracción actual);
- video: las fotos de la seña como un video, para que MediaPipe siga la mano
  desde el cuadro anterior (como web/camara.js);
- recortes: como imagen, pero en las fotos con menos de dos manos se vuelven
  a buscar en recortes donde la mano se ve el doble de grande
  (extraer.manos_en_recortes).

Solo mide detección; la exactitud se mide en P8 con la extracción completa.

Uso:
    python -m lsm.palabras.experimentos.p8_tamiz datos/crudos/uaemex
"""

import argparse
import json
from pathlib import Path

import numpy as np

from ...experimentos.comun import entorno
from .. import extraer

SENAS = 200
PERSONAS_VALIDACION = {f"{i:02d}" for i in range(1, 10)}
VARIANTES = {"imagen": (False, False), "video": (True, False), "recortes": (False, True)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("raiz", type=Path, help="carpeta de UAEMex (datos/crudos/uaemex)")
    ap.add_argument("--salida", type=Path, default=Path("resultados/p8_tamiz.json"))
    args = ap.parse_args()

    muestras = [m for m in extraer.muestras_uaemex(args.raiz) if m.persona in PERSONAS_VALIDACION]
    elegidas = [muestras[i] for i in np.random.default_rng(0).choice(len(muestras), SENAS, replace=False)]
    resultados = {}
    for nombre, (video, recortes) in VARIANTES.items():
        extraer._iniciar("imagen", extraer.CONFIANZA_MANOS, video, recortes)
        vistas = np.concatenate([np.isfinite(extraer.procesar(m)[1][0][1][:, :, 0, 0]) for m in elegidas])
        resultados[nombre] = {"cuadros": int(len(vistas)), "sin_mano": float((~vistas.any(axis=1)).mean()),
                              "dos_manos": float(vistas.all(axis=1).mean())}
        print(nombre, resultados[nombre], flush=True)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps({
        "experimento": f"P8 tamiz de detección de manos en UAEMex ({SENAS} señas al azar de las personas 01-09)",
        "resultados": resultados,
        "entorno": entorno(),
    }, indent=2, ensure_ascii=False))
    print(f"escrito {args.salida}")


if __name__ == "__main__":
    main()
