"""¿Qué tan adelante de la cara está la mano, según su altura? (para animaciones.py)

Las manos 2D no dicen a qué profundidad está la muñeca, y el avatar la estima por
su altura. Aquí se mide con los puntos «world» del cuerpo de MediaPipe en ITESO
(video de teléfono, cuerpo detectado en todos los cuadros): por franjas de altura
de la muñeca respecto a los hombros, la mediana de cuánto está delante de la
nariz; todo en anchos de hombro. En UAEMex el cuerpo sale en ~30 % de los cuadros
(ropa negra sobre fondo negro), por eso no se usa.

Uso:
    python -m lsm.palabras.profundidad_manos datos/secuencias_iteso.npz \
        --salida resultados/profundidad_manos.json
"""

import argparse
import json
from pathlib import Path

import numpy as np

from .conjunto import leer_secuencias

NARIZ, HOMBRO_IZQ, HOMBRO_DER, MUNECAS = 0, 11, 12, (15, 16)
FRANJA = 0.2
MINIMO_POR_FRANJA = 500


def profundidad_por_altura(cuerpo_3d):
    """[(altura bajo los hombros, mediana delante de la nariz, cuadros)] en anchos de hombro."""
    hombros = (cuerpo_3d[:, HOMBRO_IZQ] + cuerpo_3d[:, HOMBRO_DER]) / 2
    ancho = np.linalg.norm(cuerpo_3d[:, HOMBRO_IZQ] - cuerpo_3d[:, HOMBRO_DER], axis=1)
    # En «world» y crece hacia abajo y z se aleja de la cámara.
    altura = np.concatenate([(cuerpo_3d[:, m, 1] - hombros[:, 1]) / ancho for m in MUNECAS])
    adelante = np.concatenate([(cuerpo_3d[:, NARIZ, 2] - cuerpo_3d[:, m, 2]) / ancho for m in MUNECAS])
    bien = np.isfinite(altura) & np.isfinite(adelante)
    altura, adelante = altura[bien], adelante[bien]
    filas = []
    for bajo in np.arange(-1.0, 1.4, FRANJA):
        en_franja = (altura >= bajo) & (altura < bajo + FRANJA)
        if en_franja.sum() >= MINIMO_POR_FRANJA:
            filas.append((round(float(bajo + FRANJA / 2), 2), round(float(np.median(adelante[en_franja])), 3),
                          int(en_franja.sum())))
    return filas


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("secuencias", type=Path)
    ap.add_argument("--salida", type=Path)
    args = ap.parse_args()

    filas = profundidad_por_altura(leer_secuencias(args.secuencias)["cuerpo_3d"])
    for altura, adelante, n in filas:
        print(f"altura {altura:+.1f}  delante de la nariz {adelante:+.3f}  ({n} cuadros)")
    if args.salida:
        args.salida.write_text(json.dumps({
            "secuencias": str(args.secuencias), "unidades": "anchos de hombro",
            "altura_bajo_los_hombros": [f[0] for f in filas], "delante_de_la_nariz": [f[1] for f in filas],
            "cuadros": [f[2] for f in filas],
        }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
