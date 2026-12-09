"""01: limpia B3DB y escribe `datos/moleculas.parquet` en orden canónico.

    python src/01_limpia.py
    python src/01_limpia.py --entrada datos/B3DB_classification.tsv

Qué hace, en orden, contando supervivientes en cada paso:

1. Lee el TSV y localiza las columnas de SMILES y etiqueta (falla imprimiendo las
   columnas reales si no las encuentra, en lugar de adivinar).
2. Descarta filas sin SMILES o con etiqueta ilegible.
3. Estandariza: fragmento mayor, neutralizar, tautómero canónico.
4. Calcula InChIKey.
5. Deduplica por InChIKey. **Las claves con etiquetas en conflicto se descartan**
   (decisión del 2026-12-04, pendiente de confirmar por santilopq): una molécula
   que el dataset etiqueta a la vez como permeable y no permeable no tiene una
   respuesta correcta, y quedarse con una de las dos al azar mete ruido que luego
   se lee como error del modelo.
6. Ordena por InChIKey: ése es el orden canónico del proyecto.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401,E402  DEBE importarse antes que numpy

import pandas as pd  # noqa: E402

from src import comun, limpieza  # noqa: E402

ENTRADA_POR_DEFECTO = comun.CARPETA / "datos" / "B3DB_classification.tsv"


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    ap.add_argument(
        "--entrada",
        default=str(ENTRADA_POR_DEFECTO),
        help="TSV de B3DB. Por defecto datos/B3DB_classification.tsv",
    )
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)
    entrada = Path(a.entrada)

    if not entrada.is_file():
        raise FileNotFoundError(
            f"falta {entrada}. Corre `python scripts/descargar_b3db.py` primero."
        )

    informe = limpieza.Informe()
    tabla = pd.read_csv(entrada, sep="\t", low_memory=False)
    informe.paso("filas del TSV", len(tabla))

    col_smiles = limpieza.elegir_columna(tabla.columns, limpieza.COLUMNAS_SMILES, "SMILES")
    col_etiqueta = limpieza.elegir_columna(
        tabla.columns, limpieza.COLUMNAS_ETIQUETA, "etiqueta BBB"
    )
    col_logbb = next(
        (c for c in limpieza.COLUMNAS_LOGBB if c in tabla.columns), None
    )
    print(f"columna SMILES  : {col_smiles}")
    print(f"columna etiqueta: {col_etiqueta}")
    print(f"columna logBB   : {col_logbb or 'no está (estrato = sin_logbb)'}")
    print(f"valores de la etiqueta: {tabla[col_etiqueta].value_counts().to_dict()}")

    # --- paso a paso, acumulando en un dict por InChIKey ---------------------
    # clave -> {"smiles", "etiquetas": set, "estratos": set}
    por_clave: dict[str, dict] = {}
    n_con_smiles = 0
    n_con_etiqueta = 0
    n_estandarizadas = 0

    # Posiciones de columna, resueltas una vez: `itertuples` renombra los nombres
    # con caracteres raros (y "BBB+/BBB-" los tiene), pero las POSICIONES no
    # cambian, así que se accede por índice.
    pos_smiles = tabla.columns.get_loc(col_smiles)
    pos_etiqueta = tabla.columns.get_loc(col_etiqueta)
    pos_logbb = tabla.columns.get_loc(col_logbb) if col_logbb else None

    for fila in tabla.itertuples(index=False):
        smiles = fila[pos_smiles]
        etiqueta_cruda = fila[pos_etiqueta]

        if not isinstance(smiles, str) or not smiles.strip():
            informe.descarte("sin SMILES")
            continue
        n_con_smiles += 1

        etiqueta = limpieza.leer_etiqueta(etiqueta_cruda)
        if etiqueta is None:
            informe.descarte(f"etiqueta ilegible: {etiqueta_cruda!r}")
            continue
        n_con_etiqueta += 1

        resultado = limpieza.estandarizar_mas_tautomero(smiles, informe)
        if resultado is None:
            continue  # el motivo concreto ya lo anoto `estandarizar_mas_tautomero`
        _mol, smiles_canonico, clave = resultado
        n_estandarizadas += 1

        logbb = fila[pos_logbb] if pos_logbb is not None else None
        estrato = limpieza.estrato_incertidumbre(logbb)

        entrada_clave = por_clave.setdefault(
            clave, {"smiles": smiles_canonico, "etiquetas": set(), "estratos": set()}
        )
        entrada_clave["etiquetas"].add(etiqueta)
        entrada_clave["estratos"].add(estrato)

    informe.paso("con SMILES", n_con_smiles)
    informe.paso("con etiqueta legible", n_con_etiqueta)
    informe.paso("estandarizadas", n_estandarizadas)
    informe.paso("InChIKeys distintas", len(por_clave))

    # --- conflictos de etiqueta ---------------------------------------------
    conflictivas = [c for c, d in por_clave.items() if len(d["etiquetas"]) > 1]
    for c in conflictivas:
        del por_clave[c]
    informe.descarte("InChIKey con etiquetas en conflicto", len(conflictivas))
    informe.paso("sin conflictos de etiqueta", len(por_clave))

    # --- orden canónico ------------------------------------------------------
    claves = sorted(por_clave)
    comun.verificar_orden_canonico(claves)

    salida = pd.DataFrame({
        "inchikey": claves,
        "smiles": [por_clave[c]["smiles"] for c in claves],
        "etiqueta": [next(iter(por_clave[c]["etiquetas"])) for c in claves],
        # Si una clave vino de varias filas con estratos distintos, se guarda el
        # más dudoso: es la lectura conservadora.
        # Mismo nombre de columna que el sandbox sintético, para que cambiar
        # `--raiz sintetico` por `--raiz datos` no toque ningún script.
        "estrato_incertidumbre": [
            min(
                por_clave[c]["estratos"],
                key=lambda e: ["dudosa", "intermedia", "clara", "sin_logbb"].index(e),
            )
            for c in claves
        ],
    })

    rutas.moleculas.parent.mkdir(parents=True, exist_ok=True)
    salida.to_parquet(rutas.moleculas, index=False)

    informe.imprimir()
    print(f"\nclases: {salida['etiqueta'].value_counts().to_dict()}")
    print(f"estratos: {salida['estrato_incertidumbre'].value_counts().to_dict()}")
    print(f"checksum de la lista: {comun.checksum_moleculas(claves)}")
    print(f"escrito: {rutas.moleculas}  ({len(salida)} moléculas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
