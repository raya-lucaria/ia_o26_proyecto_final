"""Limpieza y estandarización de B3DB. Lógica importable de `01_limpia.py`.

Decisión de reutilización: `src.datos.estandarizar` de militomtzc-lang hace
fragmento mayor + neutralizar, y no se toca. Aquí se necesita **un paso más**
—canonicalizar el tautómero— porque sin él la misma molécula escrita en dos
tautómeros da dos InChIKeys y la deduplicación no la ve. Así que esta función
llama a la suya y añade el paso, en lugar de reescribir la suya.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from rdkit import Chem, RDLogger
from rdkit.Chem import inchi
from rdkit.Chem.MolStandardize import rdMolStandardize

# RDKit avisa por cada molécula rara. Con miles de filas el log tapa el informe
# de supervivientes, que es lo que hay que leer. Los descartes se cuentan aquí.
RDLogger.DisableLog("rdApp.*")

# Nombres posibles de la columna de SMILES y de la etiqueta en B3DB. Si ninguno
# aparece, el script falla imprimiendo las columnas REALES: preferible a adivinar.
COLUMNAS_SMILES = ("SMILES", "smiles", "Smiles", "canonical_smiles")
COLUMNAS_ETIQUETA = ("BBB+/BBB-", "BBB", "bbb", "label", "Class")
COLUMNAS_LOGBB = ("logBB", "logbb", "log BB")

# Cómo se leen los valores de la etiqueta. B3DB usa "BBB+" / "BBB-".
MAPA_ETIQUETA = {
    "BBB+": 1, "bbb+": 1, "1": 1, "1.0": 1, "+": 1, "permeable": 1,
    "BBB-": 0, "bbb-": 0, "0": 0, "0.0": 0, "-": 0, "no permeable": 0,
}


@dataclass
class Informe:
    """Supervivientes por paso. Se imprime entero: un dataset que se encoge sin
    que nadie vea dónde es un dataset que no se puede defender."""

    pasos: list[tuple[str, int]] = field(default_factory=list)
    descartes: dict[str, int] = field(default_factory=dict)

    def paso(self, nombre: str, n: int) -> None:
        self.pasos.append((nombre, n))

    def descarte(self, motivo: str, n: int = 1) -> None:
        self.descartes[motivo] = self.descartes.get(motivo, 0) + n

    def imprimir(self) -> None:
        print("\nSupervivientes por paso")
        anterior = None
        for nombre, n in self.pasos:
            delta = "" if anterior is None else f"  ({n - anterior:+d})"
            print(f"  {nombre:<34} {n:>6}{delta}")
            anterior = n
        if self.descartes:
            print("\nDescartes por motivo")
            for motivo, n in sorted(self.descartes.items(), key=lambda t: -t[1]):
                print(f"  {motivo:<34} {n:>6}")


def elegir_columna(columnas, candidatas, que: str) -> str:
    for c in candidatas:
        if c in columnas:
            return c
    raise KeyError(
        f"no encuentro la columna de {que}. Probé {list(candidatas)}.\n"
        f"Las columnas del archivo son: {list(columnas)}"
    )


def leer_etiqueta(valor) -> int | None:
    """Traduce el valor de la etiqueta a 0/1, o None si no se entiende."""
    if valor is None:
        return None
    clave = str(valor).strip()
    return MAPA_ETIQUETA.get(clave)


def estandarizar_mas_tautomero(smiles: str, informe=None):
    """Fragmento mayor, neutralizar y canonicalizar tautómero.

    Devuelve `(mol, smiles_canonico, inchikey)` o `None` si RDKit no puede.
    Los tres pasos van en este orden a propósito: el tautómero canónico se elige
    sobre la molécula ya neutra, porque la protonación cambia qué tautómeros son
    posibles.
    """
    def fallo(motivo):
        if informe is not None:
            informe.descarte(motivo)
        return None

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return fallo("SMILES de origen no parseable")
    try:
        mol = rdMolStandardize.LargestFragmentChooser().choose(mol)
        mol = rdMolStandardize.Uncharger().uncharge(mol)
        mol = rdMolStandardize.TautomerEnumerator().Canonicalize(mol)
    except Exception:  # RDKit levanta de todo con moléculas raras
        return fallo("la estandarizacion de RDKit lanzo excepcion")
    if mol is None or mol.GetNumAtoms() == 0:
        return fallo("la estandarizacion dejo la molecula vacia")
    clave = inchi.MolToInchiKey(mol)
    if not clave:
        return fallo("RDKit no pudo calcular la InChIKey")

    canonico = Chem.MolToSmiles(mol)

    # VIAJE DE IDA Y VUELTA. No es paranoia: la estandarización puede producir
    # una molécula cuyo SMILES de salida RDKit ya no sabe leer. Pasó con
    # `CCCCCN(C)CCC(O)([PH+](=O)=O)P(=O)(O)O`, donde el fósforo queda con
    # valencia 6 y `MolFromSmiles` lo rechaza.
    #
    # Si se escribiera igualmente en `moleculas.parquet`, el error no saldría
    # aquí sino mucho más tarde, dentro de 02_splits o de 03_embed, a mitad de
    # un cálculo largo y sin decir de qué molécula del dataset viene. Peor: con
    # los splits ya congelados, arreglarlo obligaría a tirarlos.
    #
    # La regla es que este archivo sólo emite SMILES que RDKit puede releer.
    if Chem.MolFromSmiles(canonico) is None:
        return fallo("el SMILES canonico resultante no es releible")

    return mol, canonico, clave


def estrato_incertidumbre(logbb, umbral: float = -1.0) -> str:
    """Estrato de incertidumbre a partir de la distancia al umbral de logBB.

    B3DB etiqueta BBB+/BBB- cortando logBB; las moléculas pegadas al corte son
    las que cambiarían de clase con otra medición. Tener el estrato permite
    después decir "el modelo falla sobre todo en la banda dudosa", que es una
    afirmación distinta de "el modelo falla".

    Si no hay logBB (en B3DB la mayoría de las filas de clasificación vienen de
    ensayos categóricos, sin valor numérico), el estrato es "sin_logbb". No se
    inventa un valor.
    """
    if logbb is None:
        return "sin_logbb"
    try:
        d = abs(float(logbb) - umbral)
    except (TypeError, ValueError):
        return "sin_logbb"
    if d != d:  # NaN
        return "sin_logbb"
    if d < 0.3:
        return "dudosa"
    if d < 1.0:
        return "intermedia"
    return "clara"
