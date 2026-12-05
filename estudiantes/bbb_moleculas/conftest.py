"""Hace importable `src/` desde los tests, sin instalar el proyecto como paquete.

Además fija aquí los hilos de BLAS. pytest importa este archivo ANTES que
cualquier módulo de test, y es el único punto del que eso se puede garantizar:
`OMP_NUM_THREADS` sólo surte efecto si se escribe antes de que numpy cargue
OpenBLAS, y los tests importan numpy en su primera línea.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from src import hilos  # noqa: E402,F401  escribe las variables de entorno al importarse
