"""Mide cuanto de BBBP aparece tambien en B3DB, con el MISMO estandar que usa el proyecto.

    python scripts/solape_bbbp_b3db.py
    python scripts/solape_bbbp_b3db.py --b3db datos/B3DB_classification.tsv --bbbp datos/BBBP.csv

Cada SMILES pasa por `limpieza.estandarizar_mas_tautomero` (fragmento mayor, neutralizar,
tautomero canonico, InChIKey), igual que en 01_limpia.py. B3DB limpio = claves distintas sin
las que tienen etiquetas en conflicto (debe dar 7260 y checksum 3575e74c...; si no, aborta).
Se reportan tres solapes: InChIKey completa contra B3DB limpio, contra B3DB sin quitar
conflictos, y por esqueleto (primer bloque de la InChIKey, 14 caracteres).
Entradas: scripts/descargar_b3db.py baja B3DB; scripts/descargar_datos.py baja BBBP.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from src import limpieza  # noqa: E402

CHECKSUM_ESPERADO = "3575e74c8e95cbdc0d29bf6dbd035d7d9c3e4505571e06880b068dc0bc85be21"
RAIZ = Path(__file__).resolve().parent.parent


def claves(smiles):
    salida = []
    for s in smiles:
        r = limpieza.estandarizar_mas_tautomero(str(s))
        salida.append(r[2] if r else None)
    return salida


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--b3db", default=str(RAIZ / "datos" / "B3DB_classification.tsv"))
    ap.add_argument("--bbbp", default=str(RAIZ / "datos" / "BBBP.csv"))
    a = ap.parse_args()

    b3 = pd.read_csv(a.b3db, sep="\t")
    b3["key"] = claves(b3["SMILES"])
    b3 = b3.dropna(subset=["key"])
    n_etiq = b3.groupby("key")["BBB+/BBB-"].nunique()
    conflicto = set(n_etiq[n_etiq > 1].index)
    limpio = sorted(set(b3.key) - conflicto)
    chk = hashlib.sha256("\n".join(limpio).encode()).hexdigest()
    print(f"B3DB: {b3.key.nunique()} claves distintas | {len(conflicto)} en conflicto | "
          f"{len(limpio)} limpias | checksum {chk[:8]}")
    if chk != CHECKSUM_ESPERADO:
        sys.exit("ERROR: la tabla limpia no coincide con el checksum del proyecto "
                 "(revisa que RDKit sea 2026.09.3).")

    bp = pd.read_csv(a.bbbp)
    col = [c for c in bp.columns if c.lower() == "smiles"][0]
    n_filas = len(bp)
    bp["key"] = claves(bp[col])
    bp = bp.dropna(subset=["key"])
    ub = set(bp.key)
    print(f"BBBP: {n_filas} filas | {len(bp)} estandarizadas | {len(ub)} claves distintas")

    def esq(s):
        return {k[:14] for k in s}

    exacto = len(ub & set(limpio))
    con_conf = len(ub & set(b3.key))
    por_esq = len(esq(ub) & esq(limpio))
    print(f"solape InChIKey completa vs B3DB limpio : {exacto}/{len(ub)} = {exacto / len(ub):.1%}")
    print(f"solape InChIKey completa vs B3DB bruto  : {con_conf}/{len(ub)} = {con_conf / len(ub):.1%}")
    print(f"solape por esqueleto (14 car.)          : {por_esq}/{len(esq(ub))} = {por_esq / len(esq(ub)):.1%}")


if __name__ == "__main__":
    main()
