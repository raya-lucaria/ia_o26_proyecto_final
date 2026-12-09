"""Compara separación al azar vs. por estructura base (scaffold) con varias semillas.

Uso:  python -m src.evaluar [--semillas 10]
Escribe resultados/resultados.csv (una fila por semilla, split y modelo) y
resultados/resumen.md (media ± desviación entre semillas).
"""
import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, balanced_accuracy_score, matthews_corrcoef, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import datos

SALIDA = Path(__file__).resolve().parent.parent / "resultados"
FRACCIONES = (0.8, 0.1, 0.1)


def split_azar(y, semilla):
    idx = np.arange(len(y))
    train, resto = train_test_split(idx, test_size=0.2, stratify=y, random_state=semilla)
    val, test = train_test_split(resto, test_size=0.5, stratify=y[resto], random_state=semilla)
    return train, val, test


def split_scaffold(registros, semilla):
    """Scaffold aleatorizado: grupos barajados con la semilla, asignados hasta 80/10/10.

    Un mismo scaffold nunca queda en dos particiones. Se reintenta con la misma
    semilla derivada si val o test salen sin las dos clases.
    """
    grupos = defaultdict(list)
    for i, r in enumerate(registros):
        grupos[r["scaffold"]].append(i)
    lista = list(grupos.values())
    n = len(registros)
    meta = (FRACCIONES[0] * n, (FRACCIONES[0] + FRACCIONES[1]) * n)
    for intento in range(100):
        rng = random.Random(semilla * 1000 + intento)
        rng.shuffle(lista)
        # los grupos más grandes primero a train evita que un grupo gigante desborde test
        orden = sorted(lista, key=lambda g: -len(g)) if intento % 2 else lista
        particiones = ([], [], [])
        for g in orden:
            if len(particiones[0]) + len(g) <= meta[0]:
                particiones[0].extend(g)
            elif len(particiones[0]) + len(particiones[1]) + len(g) <= meta[1]:
                particiones[1].extend(g)
            else:
                particiones[2].extend(g)
        y = np.array([r["y"] for r in registros])
        if all(len(set(y[p])) == 2 and len(p) > 0 for p in particiones[1:]):
            return tuple(np.array(p) for p in particiones)
    raise RuntimeError("no se pudo armar un scaffold split con ambas clases")


def split_scaffold_det(registros):
    """Scaffold split estilo MoleculeNet/deepchem: determinista.

    Scaffolds ordenados de mayor a menor grupo; los grandes llenan train y los raros
    caen en val/test. No tiene aleatoriedad: la variación entre semillas es solo la del modelo.
    """
    grupos = defaultdict(list)
    for i, r in enumerate(registros):
        grupos[r["scaffold"]].append(i)
    # desempate como deepchem (índices altos primero); depende del orden de filas del CSV
    orden = sorted(grupos.values(), key=lambda g: (-len(g), -g[0]))
    n = len(registros)
    particiones = ([], [], [])
    for g in orden:
        if len(particiones[0]) + len(g) > FRACCIONES[0] * n:
            if len(particiones[0]) + len(particiones[1]) + len(g) > (FRACCIONES[0] + FRACCIONES[1]) * n:
                particiones[2].extend(g)
            else:
                particiones[1].extend(g)
        else:
            particiones[0].extend(g)
    return tuple(np.array(p) for p in particiones)


def modelos(semilla):
    return {
        "mayoritaria": ("huella", DummyClassifier(strategy="prior")),
        "TPSA+MW (LR)": ("tpsa_mw", make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))),
        "LR (huella)": ("huella", LogisticRegression(max_iter=2000, C=0.1)),
        "RF (huella)": ("huella", RandomForestClassifier(n_estimators=300, random_state=semilla, n_jobs=-1)),
        "LR (descriptores)": ("desc", make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))),
        "RF (descriptores)": ("desc", RandomForestClassifier(n_estimators=300, random_state=semilla, n_jobs=-1)),
    }


def mejor_umbral(y, p):
    """Umbral que maximiza MCC en validación (nunca en test)."""
    cand = np.unique(np.round(p, 3))
    mccs = [matthews_corrcoef(y, p >= u) for u in cand]
    return cand[int(np.argmax(mccs))]


def metricas(y, p, umbral):
    pred = p >= umbral
    return {
        "roc_auc": roc_auc_score(y, p),
        "pr_auc": average_precision_score(y, p),
        "mcc": matthews_corrcoef(y, pred),
        "bal_acc": balanced_accuracy_score(y, pred),
    }


def correr(semillas):
    registros, conteos = datos.cargar_limpio()
    y = datos.etiquetas(registros)
    X = {"huella": datos.huellas(registros), "desc": datos.descriptores(registros)}
    nombres = list(datos.DESCRIPTORES)
    X["tpsa_mw"] = X["desc"][:, [nombres.index("TPSA"), nombres.index("MolWt")]]
    filas = []
    for s in range(semillas):
        for tipo in ("azar", "scaffold", "scaffold_det"):
            if tipo == "azar":
                tr, va, te = split_azar(y, s)
            elif tipo == "scaffold":
                tr, va, te = split_scaffold(registros, s)
            else:
                tr, va, te = split_scaffold_det(registros)
            for nombre, (rep, modelo) in modelos(s).items():
                modelo.fit(X[rep][tr], y[tr])
                umbral = mejor_umbral(y[va], modelo.predict_proba(X[rep][va])[:, 1])
                p_test = modelo.predict_proba(X[rep][te])[:, 1]
                fila = {"semilla": s, "split": tipo, "modelo": nombre, "n_train": len(tr), "n_test": len(te)}
                fila.update(metricas(y[te], p_test, umbral))
                filas.append(fila)
        print(f"semilla {s} lista", flush=True)
    return filas, conteos


def escribir(filas, conteos):
    SALIDA.mkdir(exist_ok=True)
    with open(SALIDA / "resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    claves = ["roc_auc", "pr_auc", "mcc", "bal_acc"]
    por = defaultdict(list)
    for r in filas:
        por[(r["modelo"], r["split"])].append(r)
    lineas = ["# Resultados (media ± desviación entre semillas)", "",
              f"Datos tras limpieza: {conteos}", "",
              "| modelo | split | ROC-AUC | PR-AUC | MCC | bal. acc. |", "|---|---|---|---|---|---|"]
    for (modelo, split), rs in sorted(por.items()):
        celdas = [f"{np.mean([r[k] for r in rs]):.3f} ± {np.std([r[k] for r in rs], ddof=1):.3f}" for k in claves]
        lineas.append(f"| {modelo} | {split} | " + " | ".join(celdas) + " |")
    lineas += ["", "split `scaffold_det`: estilo MoleculeNet, determinista; su desviación es solo la del modelo.", f"Semillas: {len({r['semilla'] for r in filas})}. Las semillas comparten datos: la desviación es indicativa, no un IC formal."]
    (SALIDA / "resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--semillas", type=int, default=10)
    a = ap.parse_args()
    escribir(*correr(a.semillas))
