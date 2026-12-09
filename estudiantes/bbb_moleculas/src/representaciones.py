"""Cálculo de representaciones: ECFP4 contada y descriptores Mordred.

Reglas de CLAUDE.md que este módulo implementa, no sugiere:

- Mordred se calcula con `nproc = núcleos - 2`, nunca con el default.
- Mordred se procesa en BLOQUES DE 500 moléculas, escribiendo cada bloque a
  disco, para que una interrupción no obligue a recalcular todo.
- Nada de recalcular lo que ya está: un bloque cuyo archivo existe se lee.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem
from rdkit.Chem import rdFingerprintGenerator

from . import comun, hilos

TAMANO_BLOQUE = 500


def moleculas_de(smiles_lista) -> list:
    mols = []
    for s in smiles_lista:
        mol = Chem.MolFromSmiles(s)
        if mol is None:
            raise ValueError(f"SMILES no parseable: {s!r}")
        mols.append(mol)
    return mols


# ---------------------------------------------------------------------- ECFP4


def ecfp4_contada(smiles_lista) -> np.ndarray:
    """ECFP4 CONTADA de 2048 bits, en uint16.

    Contada y no binaria porque es lo que dice el protocolo: el conteo distingue
    una molécula con un anillo aromático de otra con cuatro, y la binaria no.

    uint16 en lugar de float64: 2048 columnas en float64 son 16 KB por molécula.
    En uint16 son 4 KB, y ningún conteo de subestructuras se acerca a 65535.
    """
    gen = rdFingerprintGenerator.GetMorganGenerator(
        radius=comun.ECFP4_RADIO, fpSize=comun.ECFP4_BITS
    )
    mols = moleculas_de(smiles_lista)
    X = np.zeros((len(mols), comun.ECFP4_BITS), dtype=np.uint16)
    for i, mol in enumerate(mols):
        for bit, cuenta in gen.GetCountFingerprint(mol).GetNonzeroElements().items():
            X[i, bit] = min(cuenta, 65535)
    return X


# --------------------------------------------------------------------- Mordred


def _carpeta_bloques(rutas: comun.Rutas) -> Path:
    return rutas.embeddings / "bloques_mordred"


def mordred_por_bloques(rutas: comun.Rutas, smiles_lista, claves) -> pd.DataFrame:
    """Calcula Mordred en bloques de 500, escribiendo cada bloque a disco.

    Cada bloque se guarda como parquet con las InChIKeys de sus moléculas en el
    índice. Al reanudar, un bloque que ya existe se lee y se comprueba que sus
    claves son LAS MISMAS que tocan en esa posición: si no, el bloque es de otra
    corrida con otras moléculas y hay que recalcularlo, no reutilizarlo.
    """
    from mordred import Calculator, descriptors

    carpeta = _carpeta_bloques(rutas)
    carpeta.mkdir(parents=True, exist_ok=True)

    calc = Calculator(descriptors, ignore_3D=True)
    nproc = hilos.nproc_mordred()
    print(f"Mordred: {len(calc.descriptors)} descriptores, nproc={nproc}")

    trozos: list[pd.DataFrame] = []
    for inicio in range(0, len(smiles_lista), TAMANO_BLOQUE):
        fin = min(inicio + TAMANO_BLOQUE, len(smiles_lista))
        claves_bloque = list(claves[inicio:fin])
        ruta = carpeta / f"bloque_{inicio:06d}.parquet"

        if ruta.is_file():
            bloque = pd.read_parquet(ruta)
            if list(bloque.index) == claves_bloque:
                print(f"  [{inicio}:{fin}] en cache")
                trozos.append(bloque)
                continue
            print(f"  [{inicio}:{fin}] cache de otras moléculas, se recalcula")

        print(f"  [{inicio}:{fin}] calculando...", flush=True)
        mols = moleculas_de(smiles_lista[inicio:fin])
        bloque = calc.pandas(mols, nproc=nproc, quiet=True)
        # Mordred devuelve objetos de error en las celdas que no pudo calcular.
        # `to_numeric(errors="coerce")` los convierte en NaN, que es lo que el
        # protocolo sabe manejar; dejarlos como objetos haría que el parquet
        # guardara texto y el .npy saliera de dtype object.
        bloque = bloque.apply(pd.to_numeric, errors="coerce").astype(np.float32)
        bloque.index = claves_bloque
        bloque.to_parquet(ruta)
        trozos.append(bloque)

    tabla = pd.concat(trozos, axis=0)
    if list(tabla.index) != list(claves):
        raise comun.ErrorDeChecksum(
            "las claves de los bloques de Mordred no son la lista de moléculas"
        )
    return tabla


def variantes_mordred(tabla: pd.DataFrame) -> dict[str, np.ndarray]:
    """Las DOS variantes del protocolo, como representaciones separadas.

    - `mordred_sin_nan`: se descarta toda columna con algún NaN en el dataset
      COMPLETO. La decisión no depende de los splits, así que no contamina.
    - `mordred_imputado`: todas las columnas, **con los NaN dentro**. La
      imputación NO se hace aquí: la hace el pipeline dentro del loop interno,
      con la mediana del train del fold. Guardar aquí una matriz ya imputada con
      la mediana de todo el dataset sería fuga de información.
    """
    sin_nan = tabla.loc[:, ~tabla.isna().any(axis=0)]
    print(
        f"  columnas: {tabla.shape[1]} totales, {sin_nan.shape[1]} sin ningún NaN "
        f"({tabla.shape[1] - sin_nan.shape[1]} descartadas para la variante sin_nan)"
    )
    # Las columnas constantes se dejan: `StandardScaler` les pone escala 1 en
    # lugar de dividir por cero, y quitarlas sería una tercera decisión sobre el
    # dataset completo que el protocolo no contempla.
    return {
        "mordred_sin_nan": np.ascontiguousarray(sin_nan.to_numpy(dtype=np.float32)),
        "mordred_imputado": np.ascontiguousarray(tabla.to_numpy(dtype=np.float32)),
    }
