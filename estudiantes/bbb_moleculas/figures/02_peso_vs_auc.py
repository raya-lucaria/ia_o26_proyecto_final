"""Figura 2: peso de stacking contra ROC-AUC en solitario, un punto por representación.

La pregunta que contesta: ¿el meta-aprendiz usa las representaciones que son
buenas por su cuenta, o usa otras? Un punto por representación; si todo cayera
en la diagonal, el stacking no estaría añadiendo nada que el benchmark no diga.

Decisión de color: NO se colorea por representación. Con cinco series, el gate
de "todos los pares" de la paleta no se puede pasar — su tope validado para
formas dispersas es de tres slots —, así que un solo color y etiquetas directas
con el nombre. La identidad la carga el texto, no el color.

    python figures/02_peso_vs_auc.py --raiz sintetico
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from figures import estilo
from src import comun


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    csv_base = rutas.resultados / "base_por_fold.csv"
    csv_pesos = rutas.resultados / "stack_pesos_por_fold.csv"
    for c in (csv_base, csv_pesos):
        if not c.is_file():
            raise FileNotFoundError(f"falta {c}. Corre 04_base.py y 05_stack.py.")

    base = pd.read_csv(csv_base)
    pesos = pd.read_csv(csv_pesos)

    # Se cruzan por representación. La mayoritaria no entra: no es una columna
    # de la matriz de stacking, así que no tiene peso que graficar.
    auc = base[base.representacion != "mayoritaria"].groupby("representacion")["roc_auc"]
    w = pesos.groupby("representacion")["peso"]

    tabla = pd.DataFrame({
        "auc_media": auc.mean(),
        "auc_desv": auc.std(ddof=1),
        "peso_medio": w.mean(),
        "peso_desv": w.std(ddof=1),
    }).dropna(subset=["peso_medio"])

    estilo.aplicar_estilo()
    fig, ax = plt.subplots(figsize=(7.0, 5.0))

    # Barras de error en LOS DOS ejes: las dos cantidades son medias entre
    # folds, así que las dos tienen dispersión. Mostrar sólo una sugeriría que
    # la otra es exacta.
    ax.errorbar(
        tabla["auc_media"], tabla["peso_medio"],
        xerr=tabla["auc_desv"], yerr=tabla["peso_desv"],
        fmt="o", color=estilo.SERIE_1,
        markersize=9, markeredgecolor=estilo.SUPERFICIE, markeredgewidth=1.5,
        ecolor=estilo.EJE, elinewidth=1.0, capsize=3, zorder=3,
    )

    # Las representaciones buenas se amontonan en una esquina, así que las
    # etiquetas no pueden ir pegadas a su punto. Van en una COLUMNA a la
    # derecha, repartidas de arriba abajo en el mismo orden que los puntos, con
    # una línea guía desde cada punto. Es determinista y, al contrario que
    # empujar etiquetas hasta que dejen de chocar, no puede salirse del área.
    rango_x = tabla["auc_media"].max() - tabla["auc_media"].min()
    ax.set_xlim(
        tabla["auc_media"].min() - 0.15 * rango_x,
        tabla["auc_media"].max() + 0.50 * rango_x,
    )
    ymin, ymax = ax.get_ylim()
    margen = 0.06 * (ymax - ymin)

    orden_etiquetas = tabla.sort_values("peso_medio", ascending=False)
    # El orden vertical de las etiquetas respeta el de los puntos, así que las
    # líneas guía nunca se cruzan entre sí.
    alturas = np.linspace(ymax - margen, ymin + margen, len(orden_etiquetas))
    x_etiqueta = tabla["auc_media"].max() + 0.12 * rango_x

    for (nombre, fila), y_eti in zip(orden_etiquetas.iterrows(), alturas):
        ax.annotate(
            nombre,
            xy=(fila["auc_media"], fila["peso_medio"]),
            xytext=(x_etiqueta, y_eti),
            fontsize=8.5, color=estilo.TINTA, va="center", ha="left",
            arrowprops=dict(
                arrowstyle="-", color=estilo.EJE, linewidth=0.8,
                shrinkA=0, shrinkB=7,
            ),
        )

    # Referencia de azar en el eje del AUC, SÓLO si cae dentro del rango que se
    # está mirando. Sobre B3DB real todas las representaciones están entre 0.83
    # y 0.89, así que el 0.5 queda muy fuera: dibujarlo igual metía una anotación
    # a 0.33 de distancia del borde izquierdo, y con `bbox_inches="tight"` el
    # lienzo crecía hasta volverse ilegible (la figura salía ~5000 px de ancho
    # con el gráfico aplastado en la esquina derecha). Si no cabe, no se dibuja:
    # la línea de peso cero de abajo ya da la referencia que importa aquí.
    x0, x1 = ax.get_xlim()
    if x0 <= 0.5 <= x1:
        ax.axvline(0.5, color=estilo.EJE, linewidth=1.0, linestyle=(0, (4, 3)), zorder=1)
        ax.annotate(
            "azar", xy=(0.5, 1.0), xycoords=("data", "axes fraction"),
            xytext=(4, -6), textcoords="offset points",
            fontsize=7.5, color=estilo.TINTA_SECUNDARIA, va="top", ha="left",
        )
    # Peso cero: la frontera entre "el meta-aprendiz la usa" y "la descarta".
    ax.axhline(0.0, color=estilo.EJE, linewidth=1.0, zorder=1)

    ax.set_xlabel("ROC-AUC en solitario (media entre folds externos)")
    ax.set_ylabel("Peso del meta-aprendiz NNLS (media entre folds)")
    ax.set_title(
        "¿Usa el meta-aprendiz las representaciones que son buenas solas?\n"
        f"un punto por representación · barras de error en ambos ejes · raíz: {a.raiz}",
        fontsize=10, loc="left",
    )
    estilo.nota_tabla(ax, str(csv_pesos.relative_to(comun.CARPETA)))

    ruta = estilo.guardar(fig, "02_peso_vs_auc.png")
    print(f"escrito: {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
