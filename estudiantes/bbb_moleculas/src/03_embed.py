"""03: calcula las representaciones y escribe `embeddings/` con su manifest.

    python src/03_embed.py                    # ECFP4 + las dos variantes Mordred
    python src/03_embed.py --solo ecfp4

Qué calcula hoy:

- `ecfp4`            — huella Morgan CONTADA, radio 2, 2048 bits
- `mordred_sin_nan`  — Mordred sin las columnas que tienen algún NaN
- `mordred_imputado` — Mordred completo, con los NaN dentro (se imputan en el
                       loop interno, no aquí)

Qué NO calcula: `chemberta`. El hueco está abajo, explicado. La pila de
transformers tiene pines de numpy incompatibles con la de cheminformática, así
que vive en `requirements-embed.txt` y se instala aparte.

Reglas de recursos que este script cumple: Mordred con `nproc = núcleos - 2`, en
bloques de 500 escritos a disco, y nada se recalcula si su checksum ya cuadra.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401,E402  DEBE importarse antes que numpy

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import comun, representaciones  # noqa: E402

# Revisión que iría en el manifest para ChemBERTa cuando se implemente.
CHEMBERTA_REVISION = "DeepChem/ChemBERTa-77M-MTR"


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    ap.add_argument(
        "--solo",
        choices=("ecfp4", "mordred"),
        help="calcula sólo una familia, para iterar sin esperar a la otra",
    )
    ap.add_argument(
        "--forzar",
        action="store_true",
        help="recalcula aunque el checksum cuadre (por defecto se reutiliza)",
    )
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    if not rutas.moleculas.is_file():
        raise FileNotFoundError(f"falta {rutas.moleculas}. Corre 01_limpia.py.")

    tabla = pd.read_parquet(rutas.moleculas)
    claves = list(tabla["inchikey"])
    comun.verificar_orden_canonico(claves)
    checksum = comun.checksum_moleculas(claves)
    smiles = list(tabla["smiles"])
    print(f"{len(claves)} moléculas, checksum {checksum[:16]}…")

    rutas.embeddings.mkdir(parents=True, exist_ok=True)
    # Los manifests ya escritos sólo se LEEN, para saber qué hay en cache. Nunca
    # se reescriben en bloque: cada matriz tiene su propio archivo y este script
    # sólo toca los de las matrices que calcula.
    try:
        manifest = comun.leer_manifest(rutas)
    except FileNotFoundError:
        manifest = {}

    nuevas: dict[str, np.ndarray] = {}
    notas: dict[str, str] = {}

    # ----------------------------------------------------------------- ECFP4
    if a.solo in (None, "ecfp4"):
        if not a.forzar and comun.matriz_en_cache(rutas, "ecfp4", checksum):
            print("ecfp4: en cache con el checksum correcto, no se recalcula")
        else:
            print("ecfp4: calculando…", flush=True)
            nuevas["ecfp4"] = representaciones.ecfp4_contada(smiles)
            notas["ecfp4"] = (
                f"Morgan contada, radio {comun.ECFP4_RADIO}, "
                f"{comun.ECFP4_BITS} bits, uint16"
            )

    # --------------------------------------------------------------- Mordred
    if a.solo in (None, "mordred"):
        faltan = [
            n for n in ("mordred_sin_nan", "mordred_imputado")
            if a.forzar or not comun.matriz_en_cache(rutas, n, checksum)
        ]
        if not faltan:
            print("mordred: las dos variantes en cache, no se recalcula")
        else:
            # Los BLOQUES tienen su propia cache, así que una interrupción aquí
            # no obliga a recalcular los bloques ya escritos.
            crudo = representaciones.mordred_por_bloques(rutas, smiles, claves)
            for nombre, X in representaciones.variantes_mordred(crudo).items():
                nuevas[nombre] = X
            notas["mordred_sin_nan"] = "mordredcommunity 2.1.0, ignore_3D, sin columnas con NaN"
            notas["mordred_imputado"] = (
                "mordredcommunity 2.1.0, ignore_3D, todas las columnas; "
                "los NaN se imputan con la mediana DENTRO del loop interno"
            )

    # ------------------------------------------------------------- ChemBERTa
    #
    # HUECO A PROPÓSITO, no un olvido. Cuando se implemente, va aquí y escribe
    # una entrada de manifest con `revision_modelo=CHEMBERTA_REVISION`, el
    # `pooling` usado (mean sobre los tokens, o el token [CLS]) y la `capa`
    # (la última, o la penúltima). Esos tres datos son el equivalente del
    # checksum para un modelo: sin ellos la matriz no es reproducible.
    #
    # Dos cosas que hay que decidir antes de escribir una línea:
    #   1. pooling: media de tokens o [CLS]. No son lo mismo y el resultado del
    #      benchmark depende de cuál.
    #   2. canonicalización: ChemBERTa se entrenó con SMILES canónicos de RDKit.
    #      Hay que darle los MISMOS SMILES de `moleculas.parquet`, que ya pasaron
    #      por estandarización, y no los originales de B3DB.
    #
    # El `chemberta_aleatorio` del benchmark es la MISMA arquitectura con pesos
    # sin entrenar. Es la fila de control: separa "el modelo aprendió algo" de
    # "384 proyecciones aleatorias de un SMILES ya sirven".
    #
    # ESTO YA ESTÁ ESCRITO, en `src/03_embed_chemberta.py`, por militomtzc-lang.
    # Ese script hace mean-pooling enmascarado de la última capa, comprueba que
    # el padding no cambia el embedding, y guarda la revisión del modelo. Se
    # corre aparte porque necesita la pila de `requirements-embed.txt`:
    #
    #     python src/03_embed_chemberta.py --molecules datos/moleculas.parquet \
    #         --out datos/embeddings --manifests manifests
    #     python src/03_embed_chemberta.py ... --random-init   # el control
    if "chemberta" not in manifest:
        print("chemberta: córrelo con src/03_embed_chemberta.py (venv aparte)")

    # ------------------------------------------------------- escribir a disco
    for nombre, X in nuevas.items():
        ruta = rutas.matriz(nombre)
        np.save(ruta, X)
        mb = ruta.stat().st_size / 1e6
        n_nan = int(np.isnan(X).sum()) if np.issubdtype(X.dtype, np.floating) else 0
        print(
            f"escrito: {ruta.name}  {X.shape}  {X.dtype}  {mb:.1f} MB  "
            f"NaN: {n_nan}"
        )
        # Un manifest por matriz: sólo se escribe el de ésta. Es lo que evita el
        # conflicto de merge que daba el manifest.json único cuando dos personas
        # añadían su matriz a la vez.
        ruta_man = comun.escribir_manifest(rutas, nombre, comun.entrada_manifest(
            checksum=checksum,
            n_moleculas=int(X.shape[0]),
            n_columnas=int(X.shape[1]),
            revision_modelo="rdkit+mordred" if "mordred" in nombre else "rdkit",
            pooling=None,
            capa=None,
            nota=notas.get(nombre, ""),
        ))
        print(f"  manifest: {ruta_man.relative_to(comun.CARPETA)}")

    print(f"\nmanifests en {rutas.manifests}")
    print(
        "Recuerda: embeddings/*.npy está en .gitignore. Sólo se suben los "
        "manifests."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
