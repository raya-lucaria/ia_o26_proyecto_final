"""Auditoria independiente de la validacion. Solo LEE el repo; escribe en ~/auditoria_salida/.

    python scripts/auditoria_validacion.py splits      # Butina recalculado y similitud test->train
    python scripts/auditoria_validacion.py real        # pipeline real, AUC por fold y por cubeta
    python scripts/auditoria_validacion.py permutada   # mismo pipeline con etiquetas barajadas

Requiere datos/ (moleculas.parquet, embeddings chemberta*) y datos/splits.json (copia de
congelados/splits.json, ver docs/AUDITORIA_VALIDACION.md). Usa ecfp4, chemberta y
chemberta_aleatorio; no incluye Mordred.
"""
import sys
import time
from pathlib import Path

PROY = Path(__file__).resolve().parent.parent
SALIDA = Path.home() / "auditoria_salida"
sys.path.insert(0, str(PROY))
from src import hilos  # noqa: E402,F401

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rdkit import DataStructs  # noqa: E402
from scipy.optimize import nnls  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from src import apilado, comun, particion, representaciones  # noqa: E402

SALIDA.mkdir(parents=True, exist_ok=True)
rutas = comun.rutas_reales()
ctx = comun.cargar_contexto(rutas)
tabla = pd.read_parquet(rutas.moleculas)
smiles = list(tabla["smiles"])
y = ctx.y
print(f"moleculas {ctx.n}, positivos {y.mean():.3f}, checksum {ctx.checksum[:8]}", flush=True)

CUBETAS = [(0, 0.4), (0.4, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 1.01)]


def maxsim_test_train():
    huellas = particion.huellas_ecfp4_bits(smiles)
    ms = np.zeros(ctx.n)
    for fold in ctx.folds:
        te = np.asarray(fold)
        tr = np.setdiff1d(np.arange(ctx.n), te)
        huellas_tr = [huellas[i] for i in tr]
        for i in te:
            ms[i] = max(DataStructs.BulkTanimotoSimilarity(huellas[i], huellas_tr))
    return ms


def modo_splits():
    clusters = particion.clusters_butina(smiles)
    mios = {frozenset(c) for c in clusters}
    suyos = {frozenset(map(int, c)) for c in ctx.splits["clusters"]}
    print(f"clusters recalculados {len(mios)}, congelados {len(suyos)}, identicos: {mios == suyos}")
    fold_de = np.full(ctx.n, -1)
    for k, f in enumerate(ctx.folds):
        fold_de[f] = k
    print("clusters partidos entre folds:",
          sum(1 for c in suyos if len({fold_de[i] for i in c}) > 1))
    print(f"tamano de folds: {[len(f) for f in ctx.folds]}")
    print(f"%positivos por fold: {[round(float(y[f].mean()), 3) for f in ctx.folds]}")
    claves = np.array(ctx.claves)
    kf = [set(claves[f]) for f in ctx.folds]
    print("claves repetidas entre folds:",
          sum(len(kf[a] & kf[b]) for a in range(5) for b in range(a + 1, 5)))
    esq = [{k[:14] for k in c} for c in kf]
    print("esqueletos compartidos entre folds:",
          sum(len(esq[a] & esq[b]) for a in range(5) for b in range(a + 1, 5)))
    ms = maxsim_test_train()
    np.save(SALIDA / "maxsim.npy", ms)
    print(f"similitud maxima test->train: mediana {np.median(ms):.3f}, p90 {np.quantile(ms, .9):.3f}")
    for lo, hi in CUBETAS:
        n = int(((ms >= lo) & (ms < hi)).sum())
        print(f"  [{lo:.1f},{min(hi, 1):.1f}) : {n} ({n / ctx.n:.1%})")


def correr(etiquetas, nombre_corrida):
    mats = {
        "ecfp4": representaciones.ecfp4_contada(smiles).astype(np.float32),
        "chemberta": comun.cargar_matriz(rutas, "chemberta", ctx.checksum),
        "chemberta_aleatorio": comun.cargar_matriz(rutas, "chemberta_aleatorio", ctx.checksum),
    }
    nombres = sorted(mats)
    pt = np.full((ctx.n, len(nombres)), np.nan)
    stack = np.full(ctx.n, np.nan)
    filas = []
    for k, f in enumerate(ctx.folds):
        te = np.asarray(f)
        tr = np.setdiff1d(np.arange(ctx.n), te)
        r = apilado.construir_p_del_fold(
            mats, etiquetas, tr, te, fold=k, grupos=ctx.grupos, n_folds_internos=3)
        w, _ = nnls(r.p_train, r.y_train)
        pt[te] = r.p_test
        stack[te] = r.p_test @ w
        for j, n in enumerate(nombres):
            filas.append({"fold": k, "rep": n, "auc": roc_auc_score(r.y_test, r.p_test[:, j]),
                          "auc_interno_en_C": max(p["auc_interno_medio"] for p in r.curva_c[n])})
        filas.append({"fold": k, "rep": "stack", "auc": roc_auc_score(r.y_test, r.p_test @ w),
                      "auc_interno_en_C": np.nan})
        print(f"  fold {k} listo", flush=True)
    df = pd.DataFrame(filas)
    df.to_csv(SALIDA / f"auc_por_fold_{nombre_corrida}.csv", index=False)
    return df, pt, stack, nombres


def modo(etiquetas, nombre):
    df, pt, stack, nombres = correr(etiquetas, nombre)
    print(df.pivot(index="rep", columns="fold", values="auc").round(3)
          .assign(media=lambda d: d.mean(axis=1).round(3)).to_string())
    print("\nAUC interno maximo vs externo:")
    print(df[df.rep != "stack"].groupby("rep")[["auc_interno_en_C", "auc"]].mean().round(3).to_string())
    if (SALIDA / "maxsim.npy").exists():
        ms = np.load(SALIDA / "maxsim.npy")
        cols = nombres + ["stack"]
        allp = np.column_stack([pt, stack])
        print("\nAUC por cubeta de similitud test->train:")
        for lo, hi in CUBETAS:
            m = (ms >= lo) & (ms < hi)
            if m.sum() > 30 and len(set(etiquetas[m])) == 2:
                aucs = [roc_auc_score(etiquetas[m], allp[m, j]) for j in range(len(cols))]
                print(f"  [{lo:.1f},{min(hi, 1):.1f}) n={int(m.sum()):5d} "
                      + "  ".join(f"{c}={a:.3f}" for c, a in zip(cols, aucs)))


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "splits"
    if arg == "splits":
        modo_splits()
    elif arg == "real":
        modo(y, "real")
    elif arg == "permutada":
        modo(np.random.default_rng(12345).permutation(y), "permutada")
    else:
        sys.exit("modo: splits | real | permutada")
