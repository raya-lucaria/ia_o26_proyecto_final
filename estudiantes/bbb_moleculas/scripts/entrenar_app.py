"""Entrena los cinco modelos que sirve la app y comprueba que son los del benchmark.

    python scripts/entrenar_app.py

Son los modelos de ECFP4 de los cinco folds externos de `congelados/splits.json`:
cada uno se ajusta con los otros cuatro folds. NO se entrena un modelo con todo
B3DB, porque de ése no habría ninguna métrica medida que enseñar.

Nada se reimplementa: la huella es `representaciones.ecfp4_contada` y el ajuste es
`apilado._ajustar`, las mismas funciones que usa `04_base.py`. La C y el umbral no
se vuelven a elegir: se leen de `resultados/`, que este script sólo lee.

PRUEBA DE CORDURA: los pesos se escriben como `.parcial`, se releen de disco y
tienen que reproducir el ROC-AUC por fold de `resultados/base_por_fold.csv`. Si
alguno no cuadra no se publica ningún peso y el script sale con 1.

Los pesos van en `.joblib` y no en `.npy` porque `.gitignore` ignora `*.npy` en
cualquier carpeta: no viajarían con el repo.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401,E402  DEBE importarse antes que numpy

import json  # noqa: E402

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from src import apilado, comun, representaciones  # noqa: E402

APP = comun.CARPETA / "app"
ENTRENAMIENTO = APP / "entrenamiento.csv"
PESOS = APP / "pesos"
SPLITS = comun.CARPETA / "congelados" / "splits.json"
COLUMNAS = ["inchikey", "smiles", "etiqueta"]

# Media unidad del tercer decimal: el AUC tiene que ser el mismo número reportado.
TOLERANCIA_AUC = 5e-4


def cargar_entrenamiento() -> pd.DataFrame:
    """Lee `app/entrenamiento.csv`; si falta, lo deriva de `datos/moleculas.parquet`."""
    if not ENTRENAMIENTO.is_file():
        origen = comun.rutas_reales().moleculas
        if not origen.is_file():
            raise FileNotFoundError(
                f"falta {ENTRENAMIENTO} y también {origen}. Corre "
                "scripts/descargar_b3db.py y `src/01_limpia.py --raiz datos`."
            )
        APP.mkdir(exist_ok=True)
        pd.read_parquet(origen)[COLUMNAS].to_csv(
            ENTRENAMIENTO, index=False, lineterminator="\n"
        )
        print(f"escrito: {ENTRENAMIENTO} (desde {origen.name})")
    return pd.read_csv(ENTRENAMIENTO)


def main() -> int:
    tabla = cargar_entrenamiento()
    claves = list(tabla["inchikey"])
    comun.verificar_orden_canonico(claves)
    checksum = comun.checksum_moleculas(claves)
    splits = json.loads(SPLITS.read_text(encoding="utf-8"))
    if checksum != splits["checksum_moleculas"]:
        raise comun.ErrorDeChecksum(
            f"entrenamiento.csv da {checksum} y los splits son de "
            f"{splits['checksum_moleculas']}"
        )
    folds = splits["folds_externos"]
    comun.validar_particion(folds, len(claves))
    print(f"moleculas: {len(claves)}  checksum: {checksum[:8]}")

    reportado = pd.read_csv(comun.CARPETA / "resultados" / "base_por_fold.csv")
    reportado = reportado[reportado["representacion"] == "ecfp4"].set_index("fold")

    X = representaciones.ecfp4_contada(tabla["smiles"])
    y = tabla["etiqueta"].to_numpy(dtype=int)

    PESOS.mkdir(parents=True, exist_ok=True)
    aucs, fallos, parciales = [], 0, []
    for k, fold_test in enumerate(folds):
        idx_test = np.asarray(fold_test)
        idx_train = np.setdiff1d(np.arange(len(y)), idx_test)  # igual que 04_base
        C = float(reportado.loc[k, "C"])
        parcial = PESOS / f"fold_{k}.joblib.parcial"
        joblib.dump(
            {
                "fold": k,
                "pipeline": apilado._ajustar(X[idx_train], y[idx_train], C),
                "C": C,
                "umbral_interno": float(reportado.loc[k, "umbral_interno"]),
                "checksum_moleculas": checksum,
            },
            parcial,
            compress=3,
        )
        parciales.append(parcial)

        # Se evalúa lo RELEÍDO de disco, no el objeto que sigue en memoria.
        pipe = joblib.load(parcial)["pipeline"]
        auc = roc_auc_score(y[idx_test], apilado._probabilidad(pipe, X[idx_test]))
        esperado = float(reportado.loc[k, "roc_auc"])
        bien = abs(auc - esperado) < TOLERANCIA_AUC
        fallos += not bien
        aucs.append(auc)
        print(
            f"fold {k}: C={C:g}  AUC {auc:.6f}  reportado {esperado:.6f}  "
            f"dif {auc - esperado:+.1e}  {'ok' if bien else 'NO COINCIDE'}"
        )
    print(f"media {np.mean(aucs):.3f} +- {np.std(aucs, ddof=1):.3f}")

    if fallos:
        for p in parciales:
            p.unlink()
        print(f"ERROR: {fallos} folds no reproducen el benchmark; no se publican pesos")
        return 1
    for p in parciales:
        final = p.with_suffix("")  # quita .parcial
        p.replace(final)
        print(f"escrito: {final.relative_to(comun.CARPETA)}  {final.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
