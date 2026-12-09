"""Predicción de la app: de un SMILES a probabilidad, dispersión y similitud.

Sólo lee `app/pesos/` y `app/entrenamiento.csv`. No toca `datos/` ni `modelos/`,
que no se suben al repo. La estandarización, la huella y el modelo son los del
benchmark: se importan de `src/`, no se reescriben.
"""
from __future__ import annotations

from src import hilos  # noqa: F401  DEBE importarse antes que numpy

import csv
from pathlib import Path

import joblib
import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem.Draw import rdMolDraw2D

from src import apilado, comun, limpieza, particion, representaciones

AQUI = Path(__file__).resolve().parent
PESOS = AQUI / "pesos"
ENTRENAMIENTO = AQUI / "entrenamiento.csv"

# Tope de entrada. Canonicalizar el tautómero de una molécula enorme puede tardar
# minutos y dejaría la demo colgada.
LARGO_MAXIMO = 600


class SmilesInvalido(ValueError):
    """El texto no se puede convertir en una molécula. El mensaje es para el usuario."""


class Predictor:
    """Los cinco modelos y las moléculas de B3DB, cargados una vez al arrancar."""

    def __init__(self, pesos: Path = PESOS, entrenamiento: Path = ENTRENAMIENTO):
        rutas = [pesos / f"fold_{k}.joblib" for k in range(comun.N_FOLDS_EXTERNOS)]
        faltan = [r.name for r in rutas if not r.is_file()]
        if faltan:
            raise FileNotFoundError(
                f"faltan pesos en {pesos}: {faltan}. Corre scripts/entrenar_app.py."
            )
        self.modelos = [joblib.load(r) for r in rutas]

        with entrenamiento.open(encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
        checksum = comun.checksum_moleculas([f["inchikey"] for f in filas])
        for m in self.modelos:
            if m["checksum_moleculas"] != checksum:
                raise comun.ErrorDeChecksum(
                    f"los pesos del fold {m['fold']} no son de {entrenamiento.name}"
                )
        self.smiles = [f["smiles"] for f in filas]
        self.etiquetas = {f["inchikey"]: int(f["etiqueta"]) for f in filas}
        # Bitvectors, no contadas: es la Tanimoto de Butina y la que da la mediana
        # de ~0.49 que la interfaz cita. Con las contadas la mediana sería ~0.53.
        self.huellas = particion.huellas_ecfp4_bits(self.smiles)
        # Media de los umbrales que el benchmark eligió dentro de cada train externo.
        self.umbral = float(np.mean([m["umbral_interno"] for m in self.modelos]))

    def predecir(self, texto: str) -> dict:
        texto = (texto or "").strip()
        if not texto:
            raise SmilesInvalido("Escribe un SMILES, por ejemplo CCO (etanol).")
        if len(texto) > LARGO_MAXIMO:
            raise SmilesInvalido(
                f"El SMILES tiene {len(texto)} caracteres y el máximo es {LARGO_MAXIMO}."
            )
        original = Chem.MolFromSmiles(texto)
        if original is None:
            raise SmilesInvalido(
                "Ese texto no es un SMILES válido. Revisa paréntesis, cierres de anillo "
                "y valencias."
            )
        # El modelo se entrenó con moléculas estandarizadas. Sin este paso, una sal o
        # una forma cargada entraría con una huella de otra distribución.
        estandar = limpieza.estandarizar_mas_tautomero(texto)
        if estandar is None:
            raise SmilesInvalido(
                "El SMILES se lee, pero la molécula no se pudo estandarizar como las de "
                "entrenamiento, así que no hay predicción."
            )
        _mol, smiles, clave = estandar

        X = representaciones.ecfp4_contada([smiles])
        p = np.array([apilado._probabilidad(m["pipeline"], X)[0] for m in self.modelos])

        huella = particion.huellas_ecfp4_bits([smiles])[0]
        similitudes = DataStructs.BulkTanimotoSimilarity(huella, self.huellas)
        vecino = int(np.argmax(similitudes))
        media = float(p.mean())
        return {
            "smiles": smiles,
            "estandarizada": smiles != Chem.MolToSmiles(original),
            "probabilidad": media,
            "desviacion": float(p.std(ddof=1)),
            "por_modelo": [float(v) for v in p],
            "umbral": self.umbral,
            "atraviesa": media >= self.umbral,
            "similitud_maxima": float(similitudes[vecino]),
            "vecino": self.smiles[vecino],
            # None si no está en B3DB; si está, su etiqueta (1 = BBB+).
            "etiqueta_b3db": self.etiquetas.get(clave),
        }


def dibujar_svg(smiles: str, ancho: int = 420, alto: int = 300) -> str:
    dibujo = rdMolDraw2D.MolDraw2DSVG(ancho, alto)
    dibujo.drawOptions().clearBackground = False
    rdMolDraw2D.PrepareAndDrawMolecule(dibujo, Chem.MolFromSmiles(smiles))
    dibujo.FinishDrawing()
    svg = dibujo.GetDrawingText()
    return svg[svg.index("<svg"):]  # sin la cabecera XML: va incrustado en el HTML
