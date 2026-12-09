"""Figura 1: benchmark de representaciones con dispersión entre folds visible.

Dos series en la MISMA escala [0, 1] — ROC-AUC y accuracy balanceada — así que
van en un solo eje. Nada de doble eje: es el error más común en gráficas y aquí
además sería gratuito, porque las dos métricas ya comparten rango.

La dispersión se muestra dos veces a propósito: barra de error con la desviación
entre folds, y un punto por fold encima. La barra sola esconde si la variación
viene de un fold raro o está repartida.

    python figures/01_benchmark.py --raiz sintetico
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from figures import estilo
from src import comun

# La accuracy balanceada que se reporta es la del umbral elegido DENTRO del
# train externo (decisión confirmada el 2026-12-05), no la de 0.5 fijo, que es
# sólo la columna de control. Importa cuál se pinta: con 0.5 fijo, `ecfp4` sale
# 0.714 y con el umbral elegido 0.801, porque su C óptima es muy pequeña y eso
# comprime las probabilidades hacia la clase mayoritaria sin cambiar el orden.
# Pintar el control haría ver a ECFP4 mucho peor de lo que es.
METRICAS = [("roc_auc", "ROC-AUC", estilo.SERIE_1),
            ("bal_acc_interno", "Accuracy balanceada (umbral interno)", estilo.SERIE_2)]


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    csv = rutas.resultados / "base_por_fold.csv"
    if not csv.is_file():
        raise FileNotFoundError(f"falta {csv}. Corre src/04_base.py primero.")
    df = pd.read_csv(csv)

    # Orden del eje: por ROC-AUC medio, pero con la mayoritaria SIEMPRE al final
    # como referencia visual. ECFP4 y la mayoritaria aparecen en todas las
    # tablas por invariante del proyecto, así que no se filtra nada.
    medias = df[df.representacion != "mayoritaria"].groupby("representacion")["roc_auc"].mean()
    orden = list(medias.sort_values(ascending=False).index) + ["mayoritaria"]

    estilo.aplicar_estilo()
    fig, ax = plt.subplots(figsize=(8.2, 4.4))

    x = np.arange(len(orden))
    ancho = 0.36
    # Separación de 2 px entre barras vecinas, en unidades de datos.
    hueco = 0.02

    for i, (col, titulo, color) in enumerate(METRICAS):
        desplazamiento = (i - 0.5) * (ancho + hueco)
        alturas, errores = [], []
        for rep in orden:
            g = df[df.representacion == rep][col]
            alturas.append(g.mean())
            # ddof=1: desviación de muestra. Con 5 folds la diferencia con ddof=0
            # no es despreciable y la de muestra es la honesta.
            errores.append(g.std(ddof=1) if len(g) > 1 else 0.0)

        ax.bar(
            x + desplazamiento, alturas, ancho,
            color=color, label=titulo, zorder=2,
            # Anillo de superficie de 2 px: separa barras que se tocan.
            edgecolor=estilo.SUPERFICIE, linewidth=1.5,
        )
        ax.errorbar(
            x + desplazamiento, alturas, yerr=errores,
            fmt="none", ecolor=estilo.TINTA_SECUNDARIA,
            elinewidth=1.0, capsize=3, zorder=4,
        )

        # Un punto por fold, con jitter determinista: hace visible la forma de
        # la dispersión, no sólo su tamaño.
        rng = np.random.default_rng(7)
        for j, rep in enumerate(orden):
            valores = df[df.representacion == rep][col].to_numpy()
            jitter = rng.uniform(-ancho * 0.22, ancho * 0.22, size=len(valores))
            ax.scatter(
                x[j] + desplazamiento + jitter, valores,
                s=10, color=estilo.SUPERFICIE, edgecolor=estilo.TINTA_SECUNDARIA,
                linewidth=0.8, zorder=5,
            )

        # Etiqueta directa del valor. Es la "regla de relieve": el naranja de la
        # serie 2 queda por debajo de 3:1 sobre blanco, así que el valor va
        # escrito y no depende del color. El texto va en tinta, nunca en el
        # color de la serie.
        for j, (h, e) in enumerate(zip(alturas, errores)):
            ax.text(
                x[j] + desplazamiento, h + e + 0.022, f"{h:.3f}",
                ha="center", va="bottom", fontsize=7.5,
                color=estilo.TINTA_SECUNDARIA,
            )

    # Línea de azar: 0.5 es el valor de las dos métricas para un clasificador
    # sin información. Recesiva, detrás de las marcas.
    ax.axhline(0.5, color=estilo.EJE, linewidth=1.0, linestyle=(0, (4, 3)), zorder=1)
    ax.text(
        len(orden) - 0.45, 0.505, "azar", fontsize=7.5,
        color=estilo.TINTA_SECUNDARIA, va="bottom", ha="right",
    )

    ax.set_xticks(x)
    ax.set_xticklabels([r.replace("_", "\n") for r in orden])
    ax.set_ylim(0.0, 1.06)
    ax.set_ylabel("Valor de la métrica")
    ax.set_title(
        "Benchmark de representaciones bajo un solo protocolo\n"
        f"5 folds externos por cluster · media y desviación entre folds · raíz: {a.raiz}",
        fontsize=10, loc="left",
    )
    # Arriba a la derecha: es la zona vacía del gráfico (chemberta_aleatorio y
    # mayoritaria no pasan de 0.5). Una leyenda encima de las barras sería
    # solapamiento de marcas.
    ax.legend(loc="upper right", ncols=1, fontsize=8.5)
    ax.grid(axis="x", visible=False)
    estilo.nota_tabla(ax, str(csv.relative_to(comun.CARPETA)))

    ruta = estilo.guardar(fig, "01_benchmark.png")
    print(f"escrito: {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
