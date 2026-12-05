"""Fija los hilos de BLAS a uno. IMPORTAR ESTO ANTES QUE NUMPY.

Por qué el orden importa: OpenBLAS y OpenMP leen `OMP_NUM_THREADS` y
`OPENBLAS_NUM_THREADS` **cuando se cargan**, y se cargan al importar numpy. Si
estas variables se escriben después de que numpy ya esté importado, no tienen
ningún efecto: la biblioteca ya decidió su pool de hilos. Por eso este módulo no
importa numpy y los scripts lo ponen como su primera línea de import.

Para qué: cuando joblib reparte trabajo en varios procesos, cada proceso
arrancaría su propio pool de BLAS. Con 8 procesos y 8 hilos de BLAS cada uno son
64 hilos peleándose por 4 núcleos físicos, y el resultado es más lento que no
paralelizar. Un hilo de BLAS por proceso evita esa multiplicación.
"""
import os

# `setdefault`, no asignación directa: si quien corre el script ya fijó un valor
# a propósito desde la terminal, se respeta.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")


def nucleos_logicos() -> int:
    return os.cpu_count() or 1


def nproc_mordred() -> int:
    """Procesos para `calc.pandas(..., nproc=...)`: núcleos menos dos.

    En esta máquina (8 lógicos) son 6, que deja dos libres.
    """
    return max(1, nucleos_logicos() - 2)


# Para scikit-learn. CLAUDE.md del proyecto manda `-2` y prohíbe `-1`.
#
# Ojo con la semántica: en scikit-learn `n_jobs=-2` significa "todos los
# procesadores menos uno", así que deja UNO libre, no dos. Si lo que se quiere
# son dos libres de verdad, el valor sería `nucleos_logicos() - 2`. Se usa `-2`
# porque es lo que pide CLAUDE.md de forma explícita.
N_JOBS = -2
