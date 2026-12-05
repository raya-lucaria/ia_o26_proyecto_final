"""Carga y limpieza de BBBP, scaffolds y representaciones (huellas y descriptores)."""
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, rdFingerprintGenerator
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem.Scaffolds import MurckoScaffold

RDLogger.DisableLog("rdApp.*")
CSV = Path(__file__).resolve().parent.parent / "datos" / "BBBP.csv"

DESCRIPTORES = {
    "MolWt": Descriptors.MolWt,
    "MolLogP": Descriptors.MolLogP,
    "TPSA": Descriptors.TPSA,
    "HBD": Descriptors.NumHDonors,
    "HBA": Descriptors.NumHAcceptors,
    "RotB": Descriptors.NumRotatableBonds,
    "Rings": Descriptors.RingCount,
    "Aromatic": Descriptors.NumAromaticRings,
    "HeavyAtoms": Descriptors.HeavyAtomCount,
    "FracCSP3": Descriptors.FractionCSP3,
}


def estandarizar(smiles):
    """Fragmento mayor + neutralizar. Devuelve Mol o None si el SMILES no sirve."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    mol = rdMolStandardize.LargestFragmentChooser().choose(mol)
    mol = rdMolStandardize.Uncharger().uncharge(mol)
    Chem.SanitizeMol(mol)
    # reconstruir desde SMILES: limpia propiedades internas que rompen MurckoDecompose en algunos builds
    return Chem.MolFromSmiles(Chem.MolToSmiles(mol))


def cargar_limpio(ruta=CSV):
    """Devuelve (registros, conteos). Cada registro: name, y, smiles (canónico), mol, scaffold.

    Pasos: SMILES inválidos fuera; estandarizar; deduplicar por SMILES canónico sin
    estereoquímica; si un grupo duplicado tiene etiquetas contradictorias se elimina entero.
    """
    with open(ruta, newline="", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    conteos = {"filas_csv": len(filas)}
    validos = []
    for r in filas:
        mol = estandarizar(r["smiles"])
        if mol is None:
            continue
        clave = Chem.MolToSmiles(mol, isomericSmiles=False)
        validos.append((clave, int(r["p_np"]), r["name"], mol))
    conteos["validos"] = len(validos)
    conteos["invalidos"] = conteos["filas_csv"] - len(validos)
    validos_n = len(validos)

    grupos = defaultdict(list)
    for item in validos:
        grupos[item[0]].append(item)
    registros, contradictorios = [], 0
    for clave, items in grupos.items():
        etiquetas = {i[1] for i in items}
        if len(etiquetas) > 1:
            contradictorios += len(items)
            continue
        _, y, nombre, mol = items[0]
        registros.append({
            "name": nombre, "y": y, "smiles": clave, "mol": mol,
            "scaffold": MurckoScaffold.MurckoScaffoldSmiles(mol=mol, includeChirality=False),
        })
    conteos["contradictorios_eliminados"] = contradictorios
    conteos["finales"] = len(registros)
    conteos["duplicados_eliminados"] = validos_n - contradictorios - len(registros)
    conteos["positivos"] = sum(r["y"] for r in registros)
    conteos["scaffolds_distintos"] = len({r["scaffold"] for r in registros})
    return registros, conteos


def huellas(registros, radio=2, bits=2048):
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=radio, fpSize=bits)
    return np.array([gen.GetFingerprintAsNumPy(r["mol"]) for r in registros], dtype=np.uint8)


def descriptores(registros):
    return np.array([[f(r["mol"]) for f in DESCRIPTORES.values()] for r in registros], dtype=float)


def etiquetas(registros):
    return np.array([r["y"] for r in registros], dtype=int)


if __name__ == "__main__":
    regs, c = cargar_limpio()
    for k, v in c.items():
        print(f"{k}: {v}")
