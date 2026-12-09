"""Convierte el corpus de 22 señas de la LSM (Zenodo 23744039) al formato de extraer.py.

Fuente: «22 señas del vocabulario conversacional cotidiano de la LSM», Universidad de Guadalajara,
Zenodo, doi:10.5281/zenodo.23744039, CC BY 4.0 (docs/DATOS.md). Son puntos de MediaPipe de cinco
personas (S1–S5, aquí c22_01 a c22_05), sin video ni caras. Entran 9 de sus 22 señas, las que son
glosas nuestras (GLOSAS). Es VALIDACIÓN: nunca se entrena ni se examina con él
(experimentos/validacion.py).

Cada clip del zip son cuatro archivos: <clip>.npy (150 × 153, normalizado: menos el punto medio de
los hombros y entre su ancho), <clip>_norm.npy (origen y escala por cuadro), <clip>_mask.npy (mano
izquierda, mano derecha y pose detectadas) y <clip>_len.txt (cuadros reales). Aquí se deshace la
normalización, como dice el LEEME del zip, y cada clip se arma como una repetición de una sesión
de web/grabar.html para pasar por importar_propios, igual que nuestras grabaciones. De la pose
trae ojos, hombros, codos y muñecas (van a sus índices de MediaPipe; los demás puntos quedan en
NaN) y el punto medio de la boca, que no tiene índice y no se usa. Las manos van en el orden de
sus canales; da igual, porque secuencias.seguir_manos las reasigna por posición.

Proporción del video (ASPECTO): el corpus no la trae. Se toma 16:9 para las cinco personas. La
forma de las manos (estimar_aspecto) da 1.81, 2.0, 1.95, 1.81 y 1.78, pero es casi plana cerca de
16:9 (en c22_01, 0.2285 contra 0.2286) y 2.0 es el tope de la búsqueda; 4:3 queda peor en las
cinco. 16:9 es el formato de video común más cercano. Con --aspecto-estimado se arman las
sesiones con lo estimado, solo para medir cuánto importa (revisar_corpus22).

Uso (desde estudiantes/lsm_manos, con el zip de Zenodo descomprimido):
    python -m lsm.palabras.importar_corpus22 datos/crudos/corpus22/zenodo/extraido \
        --salida datos/secuencias_corpus22.npz --sesiones datos/crudos/corpus22/sesiones
    python -m lsm.palabras.importar_corpus22 datos/crudos/corpus22/zenodo/extraido \
        --aspecto-estimado --sesiones datos/crudos/corpus22/sesiones_aspecto_estimado
"""

import argparse
import json
from pathlib import Path

import numpy as np

from .extraer import guardar
from .importar_propios import resultados_de_dict

DATASET = "corpus22"
ASPECTO = 16 / 9
# Carpeta del corpus → glosa nuestra. Que su «cómo» sea COMO-PREGUNTA es suposición (docs/DATOS.md).
GLOSAS = {"ayudar": "AYUDAR", "bien": "BIEN", "casa": "CASA", "comer": "COMER", "el": "EL",
          "gracias": "GRACIAS", "tu": "TU", "yo": "YO", "como": "COMO-PREGUNTA"}
# Puntos de pose del corpus (ojo, hombro, codo y muñeca, izquierdos y derechos; luego la boca) →
# índice de MediaPipe Pose. Comprobado con los datos: los hombros quedan en (±0.5, 0).
POSE = {0: 2, 1: 5, 2: 11, 3: 12, 4: 13, 5: 14, 6: 15, 7: 16}
DECIMALES = 5
ASPECTOS = np.round(np.arange(0.5, 2.0001, 0.01), 2)
HUESOS_DE_LA_PALMA = ((0, 5), (0, 9), (0, 17), (5, 17), (0, 1))


def variacion_de_la_palma(manos, aspecto):
    """Coeficiente de variación medio del largo de los huesos de la palma con x y z escaladas por
    `aspecto`: con la proporción correcta, la mano no se estira al girar (z de MediaPipe va en la
    escala de x)."""
    cvs = []
    for i, j in HUESOS_DE_LA_PALMA:
        d = manos[:, i] - manos[:, j]
        largo = np.sqrt((d[:, 0] * aspecto) ** 2 + d[:, 1] ** 2 + (d[:, 2] * aspecto) ** 2)
        cvs.append(largo.std() / largo.mean())
    return float(np.mean(cvs))


def estimar_aspecto(manos):
    """El aspecto con menor variación de la palma, esa variación y la de 16:9 y 4:3. `manos`: (n, 21, 3)."""
    cvs = [variacion_de_la_palma(manos, a) for a in ASPECTOS]
    k = int(np.argmin(cvs))
    return {"estimado": float(ASPECTOS[k]), "variacion": round(cvs[k], 4),
            "variacion_16_9": round(variacion_de_la_palma(manos, 16 / 9), 4),
            "variacion_4_3": round(variacion_de_la_palma(manos, 4 / 3), 4)}


def cuadros_de_clip(base):
    """Los cuadros reales de un clip, como en una sesión de grabar.html (sin coordenadas 3D)."""
    n = int(Path(f"{base}_len.txt").read_text())
    x = np.load(f"{base}.npy")[:n].reshape(n, 51, 3)
    norma = np.load(f"{base}_norm.npy")[:n]
    detectado = np.load(f"{base}_mask.npy")[:n].astype(bool)
    original = x * norma[:, None, 3:4] + norma[:, None, :3]
    cuadros = []
    for f in range(n):
        manos = [np.round(original[f, 21 * k:21 * (k + 1)], DECIMALES).tolist() if detectado[f, k] else None
                 for k in (0, 1)]
        cuerpo = None
        if detectado[f, 2]:
            cuerpo = [[None] * 4 for _ in range(33)]
            for i, j in POSE.items():
                cuerpo[j] = [*np.round(original[f, 42 + i], DECIMALES).tolist(), 1.0]
        cuadros.append({"cuerpo": cuerpo, "manos": manos})
    return cuadros


def sesiones(raiz, aspecto_estimado=False):
    """{nombre: sesión} con una sesión por intérprete (Interprete_01 → sesion_c22_01)."""
    salida = {}
    for carpeta in sorted(Path(raiz).glob("Interprete_*")):
        alias = "c22_" + carpeta.name.split("_")[1]
        muestras = [{"glosa": glosa, "origen": str(Path(lt).relative_to(raiz))[:-len("_len.txt")],
                     "cuadros": cuadros_de_clip(str(lt)[:-len("_len.txt")])}
                    for sena, glosa in GLOSAS.items() for lt in sorted((carpeta / sena).glob("*_len.txt"))]
        aspecto = ASPECTO
        if aspecto_estimado:
            manos = [m for mu in muestras for c in mu["cuadros"] for m in c["manos"] if m is not None]
            aspecto = estimar_aspecto(np.array(manos))["estimado"]
        salida[f"sesion_{alias}"] = {"version": 1, "alias": alias, "aspecto": aspecto, "muestras": muestras}
    if not salida:
        raise FileNotFoundError(f"no hay carpetas Interprete_* en {raiz}")
    return salida


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("raiz", type=Path, help="el zip DataSet_5_SIGNERS.zip de Zenodo, descomprimido")
    ap.add_argument("--salida", type=Path, default=Path("datos/secuencias_corpus22.npz"))
    ap.add_argument("--sesiones", type=Path, help="carpeta donde guardar también las sesiones (.json)")
    ap.add_argument("--aspecto-estimado", action="store_true",
                    help="solo sesiones, con el aspecto estimado de cada persona (no escribe el .npz)")
    args = ap.parse_args()
    if args.aspecto_estimado and not args.sesiones:
        ap.error("--aspecto-estimado solo escribe sesiones: falta --sesiones")
    todas = sesiones(args.raiz, args.aspecto_estimado)
    if args.sesiones:
        args.sesiones.mkdir(parents=True, exist_ok=True)
        for nombre, sesion in todas.items():
            (args.sesiones / f"{nombre}.json").write_text(json.dumps(sesion))
    if args.aspecto_estimado:
        print("aspectos:", {s["alias"]: s["aspecto"] for s in todas.values()})
        return
    resultados = [r for nombre, sesion in todas.items() for r in resultados_de_dict(sesion, nombre, DATASET)]
    ok, _ = guardar(args.salida, resultados)
    print(f"escrito {args.salida}: {ok} repeticiones de {len(todas)} personas")


if __name__ == "__main__":
    main()
