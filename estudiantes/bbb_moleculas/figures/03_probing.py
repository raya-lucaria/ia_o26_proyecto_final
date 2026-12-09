"""Figura 3: heatmap de probing, representaciones × descriptores, color por R².

Decisión de codificación, que es la importante: R² CRUZA EL CERO (un modelo
puede predecir peor que la media y dar R² negativo), así que la escala es
DIVERGENTE, no secuencial. Rojo para negativo, GRIS NEUTRO en cero, azul para
positivo, con límites simétricos para que el cero caiga exactamente en el gris.
Una escala secuencial de un solo tono haría que "cero" y "muy negativo" se
vieran como grados de lo mismo, y no lo son.

La fila del encoder aleatorio es el control: debería salir gris de punta a punta.
Si se colorea, el probing tiene un bug.

    python figures/03_probing.py --raiz sintetico
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from figures import estilo
from src import comun

FILA_CONTROL = "chemberta_aleatorio"


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    csv = rutas.resultados / "probing_media.csv"
    if not csv.is_file():
        raise FileNotFoundError(f"falta {csv}. Corre src/06_probe.py primero.")
    tabla = pd.read_csv(csv, index_col=0)

    # El control va SIEMPRE en la última fila, para que se lea como referencia.
    filas = [r for r in tabla.index if r != FILA_CONTROL]
    filas = sorted(filas, key=lambda r: -tabla.loc[r].mean())
    if FILA_CONTROL in tabla.index:
        filas.append(FILA_CONTROL)
    tabla = tabla.loc[filas]

    M = tabla.to_numpy(dtype=float)

    # Límites simétricos: el cero tiene que caer en el punto medio gris. Si se
    # dejara que matplotlib eligiera, el gris se desplazaría y el signo dejaría
    # de leerse.
    limite = float(np.nanmax(np.abs(M)))
    limite = max(limite, 1e-6)

    # La escala divergente existe porque el R² CRUZA el cero: el cero cae en gris
    # neutro y una escala secuencial haría que "cero" y "muy negativo" se leyeran
    # como grados de lo mismo. Ese razonamiento sólo aplica si hay negativos.
    #
    # Sobre B3DB real no los hay (el mínimo es +0.547), y forzar ±límite dejaba
    # toda la tabla en el mismo azul: los valores vivían en [0.60, 1.00], o sea
    # en el 20 % superior de la barra, y el contraste que importa --que el
    # control aleatorio falla en HBD y RotB-- quedaba invisible. Así que la
    # escala se decide por los datos, no por adelantado.
    hay_negativos = bool(np.nanmin(M) < 0)
    if hay_negativos:
        cmap, vmin, vmax = estilo.CMAP_DIVERGENTE, -limite, limite
        nota_escala = "escala divergente, cero en gris"
    else:
        cmap = estilo.CMAP_SECUENCIAL
        vmin, vmax = float(np.nanmin(M)), float(np.nanmax(M))
        nota_escala = f"escala secuencial [{vmin:.2f}, {vmax:.2f}], ningún R² es negativo"

    estilo.aplicar_estilo()
    alto = 1.6 + 0.42 * len(filas)
    fig, ax = plt.subplots(figsize=(1.9 + 0.44 * M.shape[1], alto))

    im = ax.imshow(
        M, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto"
    )
    ax.grid(False)  # una rejilla sobre celdas sólo ensucia

    ax.set_xticks(np.arange(M.shape[1]))
    ax.set_xticklabels(tabla.columns, rotation=55, ha="right", fontsize=8)
    ax.set_yticks(np.arange(len(filas)))
    ax.set_yticklabels(filas, fontsize=8.5)

    # Separación entre celdas con el color de la superficie: el equivalente del
    # hueco de 2 px entre rellenos vecinos.
    ax.set_xticks(np.arange(-0.5, M.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(filas), 1), minor=True)
    ax.tick_params(which="minor", length=0)
    ax.grid(which="minor", color=estilo.SUPERFICIE, linewidth=1.5)

    # Valor escrito en cada celda: la magnitud no depende del color, que es lo
    # que exige el paso de accesibilidad. La tinta se elige por luminancia del
    # fondo, no por el tono.
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = M[i, j]
            # El texto va blanco sobre celda oscura. Con la secuencial, lo
            # oscuro es el extremo ALTO; con la divergente, cualquiera de los
            # dos extremos.
            fuerte = (
                abs(v) > 0.55 * limite if hay_negativos
                else v > vmin + 0.55 * (vmax - vmin)
            )
            ax.text(
                j, i, f"{v:.2f}",
                ha="center", va="center", fontsize=6.6,
                color=("#ffffff" if fuerte else estilo.TINTA),
            )

    barra = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.015)
    barra.set_label("R² validado cruzadamente (media entre folds)", fontsize=8.5)
    barra.outline.set_edgecolor(estilo.EJE)
    barra.ax.tick_params(labelsize=7.5, color=estilo.EJE)

    # Marca la fila de control, para que nadie la confunda con una
    # representación candidata.
    if FILA_CONTROL in filas:
        k = filas.index(FILA_CONTROL)
        ax.get_yticklabels()[k].set_color(estilo.TINTA_SECUNDARIA)
        ax.axhline(k - 0.5, color=estilo.TINTA_SECUNDARIA, linewidth=1.0)

    ax.set_title(
        "Probing lineal: qué descriptor clásico recupera cada representación\n"
        f"{nota_escala} · {FILA_CONTROL} es el control · raíz: {a.raiz}",
        fontsize=10, loc="left", pad=12,
    )
    estilo.nota_tabla(ax, str((rutas.resultados / 'probing_por_fold.csv').relative_to(comun.CARPETA)))

    ruta = estilo.guardar(fig, "03_probing.png")
    print(f"escrito: {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
