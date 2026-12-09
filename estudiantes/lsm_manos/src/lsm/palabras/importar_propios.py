"""Convierte las sesiones de web/grabar.html al formato de extraer.py.

Uso:
    python -m lsm.palabras.importar_propios datos/propios/*.json --salida datos/secuencias_propias.npz
    python -m lsm.palabras.importar_propios datos/propios_prueba_final/*.json --prueba-final

Cada sesión trae el alias de quien grabó (no su nombre) y, por repetición,
la glosa y sus cuadros: cuerpo (33 puntos con visibilidad), dos manos
(ya asignadas a los brazos) y sus coordenadas 3D. Solo puntos, nunca video.

Las sesiones de la prueba final (B1: alias p4 o archivo sesion_p4_*, ver reservados.py) nunca
se mezclan con las demás. Sin --prueba-final se rechazan, porque secuencias_propias.npz es de
entrenamiento. Con --prueba-final se convierten SOLO ellas, a un archivo con «prueba_final» en
el nombre (por omisión datos/secuencias_prueba_final.npz; sin la opción, ese nombre se rechaza):
para correr la prueba final una vez, o para los clips del avatar, que no entrena la red.

Las repeticiones de DESCARTADAS (por su ident, «sesión/número») no se convierten aunque su sesión sí:
son grabaciones con un error que se vio al revisarlas, y cada una dice por qué. El número de las demás
no cambia.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from .extraer import Muestra, guardar
from .reservados import PERSONAS_RESERVADAS, PREFIJO_SESIONES_RESERVADAS

ENTRENAMIENTO = Path("datos/secuencias_propias.npz")
PRUEBA_FINAL = Path("datos/secuencias_prueba_final.npz")

# Repeticiones con un error visto al revisarlas (con monitos), por ident «sesión/número» y su motivo.
# p6 hizo una pausa entre BUENAS y TARDES y la página la cortó en dos: la BUENAS-TARDES se quedó solo con
# BUENAS y la BUENAS-NOCHES que siguió es la mitad TARDES. Su primera BUENAS-NOCHES de verdad no se grabó.
DESCARTADAS = {
    "sesion_p6_2026-12-08-23-08/0002": "BUENAS-TARDES cortada: solo trae BUENAS (26 cuadros; las completas, 72–83)",
    "sesion_p6_2026-12-08-23-08/0003": "no es BUENAS-NOCHES: es la mitad TARDES de la BUENAS-TARDES anterior (0002)",
    "sesion_p6_2026-12-08-23-08/0013": "BUENAS-TARDES cortada: solo trae BUENAS (19 cuadros)",
}


def a_arreglo(valor, forma):
    return np.full(forma, np.nan, np.float32) if valor is None else np.asarray(valor, np.float32)


def resultados_de_sesion(ruta, dataset="propio"):
    return resultados_de_dict(json.loads(Path(ruta).read_text()), Path(ruta).stem, dataset)


def resultados_de_dict(sesion, nombre, dataset="propio"):
    """Las repeticiones de una sesión ya leída. Las sesiones que no traen coordenadas 3D (las del
    corpus22, importar_corpus22) las dejan en NaN; ningún rasgo de la red las usa."""
    alias = sesion["alias"]
    resultados = []
    for n, muestra in enumerate(sesion["muestras"]):
        ident = f"{nombre}/{n:04d}"
        if ident in DESCARTADAS:
            continue
        cuadros = muestra["cuadros"]
        por_cuadro = [
            np.stack([a_arreglo(c["cuerpo"], (33, 4)) for c in cuadros]),
            np.stack([[a_arreglo(m, (21, 3)) for m in c["manos"]] for c in cuadros]),
            np.stack([a_arreglo(c.get("cuerpo3d"), (33, 3)) for c in cuadros]),
            np.stack([[a_arreglo(m, (21, 3)) for m in c.get("manos3d", (None, None))] for c in cuadros]),
        ]
        resultados.append((Muestra(dataset, muestra["glosa"], alias, ident, ()), (por_cuadro, sesion["aspecto"])))
    return resultados


def es_reservada(muestra):
    """De la prueba final: persona propio-p4 o archivo sesion_p4_*, aunque traiga otro alias."""
    return (f"{muestra.dataset}-{muestra.persona}" in PERSONAS_RESERVADAS
            or muestra.ident.startswith(PREFIJO_SESIONES_RESERVADAS))


def importar(sesiones, salida, prueba_final=False):
    """Convierte las sesiones y las guarda en `salida`; devuelve (repeticiones, personas).
    Falla sin escribir nada si se mezclan sesiones reservadas con las demás (ver arriba)."""
    resultados = [r for ruta in sesiones for r in resultados_de_sesion(ruta)]
    reservadas = sorted({m.ident.split("/")[0] for m, _ in resultados if es_reservada(m)})
    otras = sorted({m.ident.split("/")[0] for m, _ in resultados if not es_reservada(m)})
    if not prueba_final and reservadas:
        raise ValueError(f"sesiones reservadas para la prueba final: {reservadas}. No van al entrenamiento: "
                         "sepáralas (p. ej. en datos/propios_prueba_final/) y conviértelas aparte con --prueba-final")
    if prueba_final and otras:
        raise ValueError(f"con --prueba-final solo van sesiones reservadas, y estas no lo son: {otras}")
    if prueba_final != ("prueba_final" in Path(salida).name):
        raise ValueError(f"«prueba_final» en el nombre de la salida va solo con --prueba-final: {salida}")
    ok, _ = guardar(salida, resultados)
    return ok, len({m.persona for m, _ in resultados})


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sesiones", type=Path, nargs="+")
    ap.add_argument("--salida", type=Path, help=f"por omisión {ENTRENAMIENTO} ({PRUEBA_FINAL} con --prueba-final)")
    ap.add_argument("--prueba-final", action="store_true",
                    help="convertir SOLO las sesiones reservadas (p4), a un archivo aparte que no es de entrenamiento")
    args = ap.parse_args()
    salida = args.salida or (PRUEBA_FINAL if args.prueba_final else ENTRENAMIENTO)
    try:
        ok, personas = importar(args.sesiones, salida, args.prueba_final)
    except ValueError as error:
        ap.error(str(error))
    print(f"escrito {salida}: {ok} repeticiones de {personas} personas")


if __name__ == "__main__":
    main()
