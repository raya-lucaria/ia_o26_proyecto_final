"""Estilo común de las tres figuras: una sola decisión de color para todas.

Los valores salen de la paleta de referencia ya validada (modo claro, superficie
blanca): ΔE CVD del par adyacente peor 11.8 sobre el objetivo de 8, y ΔE de
visión normal 20.5 sobre el piso de 15. No se inventa ningún color: se usan los
slots en el orden documentado.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

SALIDA = Path(__file__).resolve().parent

# --- slots categóricos, en orden fijo. Nunca se ciclan. ---------------------
SERIE_1 = "#257de0"  # azul
SERIE_2 = "#f47230"  # naranja

# --- par divergente: azul <-> rojo, con punto medio GRIS NEUTRO -------------
# El medio es gris a propósito: un tono en el centro haría que "cero" pareciera
# un valor con signo. R² cruza el cero, así que la codificación es divergente,
# no secuencial.
DIV_NEGATIVO = "#ec4647"  # rojo
DIV_MEDIO = "#efefef"  # gris neutro
DIV_POSITIVO = "#257de0"  # azul

# --- tinta y cromo ----------------------------------------------------------
TINTA = "#191919"
TINTA_SECUNDARIA = "#666666"
REJILLA = "#e7e7e7"
EJE = "#c2c2c2"
SUPERFICIE = "#ffffff"

CMAP_DIVERGENTE = LinearSegmentedColormap.from_list(
    "r2_divergente", [DIV_NEGATIVO, DIV_MEDIO, DIV_POSITIVO], N=256
)

# Secuencial, para cuando la magnitud NO cruza el cero y una divergente
# desperdiciaría media barra. Va del blanco de la superficie al mismo extremo
# positivo que la divergente, así que las dos figuras se leen como una familia
# y un valor alto es el mismo color en ambas. Claro a oscuro monotónico, que es
# lo que una secuencial tiene que ser para que el orden se lea sin la leyenda.
CMAP_SECUENCIAL = LinearSegmentedColormap.from_list(
    "r2_secuencial", [DIV_MEDIO, DIV_POSITIVO], N=256
)


def aplicar_estilo() -> None:
    """rcParams: marcas finas, rejilla recesiva, texto en tinta, no en color."""
    mpl.rcParams.update({
        "figure.facecolor": SUPERFICIE,
        "axes.facecolor": SUPERFICIE,
        "savefig.facecolor": SUPERFICIE,
        # Sans del sistema. En Windows, Segoe UI.
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "sans-serif"],
        "font.size": 9,
        "text.color": TINTA,
        "axes.labelcolor": TINTA_SECUNDARIA,
        "axes.titlecolor": TINTA,
        "axes.edgecolor": EJE,
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "axes.axisbelow": True,  # la rejilla detrás de las marcas, siempre
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": REJILLA,
        "grid.linewidth": 0.6,
        "xtick.color": TINTA_SECUNDARIA,
        "ytick.color": TINTA_SECUNDARIA,
        "xtick.labelcolor": TINTA_SECUNDARIA,
        "ytick.labelcolor": TINTA_SECUNDARIA,
        "legend.frameon": False,
        "lines.linewidth": 2.0,
        "lines.markersize": 8,
        "figure.dpi": 110,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
    })


def guardar(fig, nombre: str) -> Path:
    ruta = SALIDA / nombre
    fig.savefig(ruta)
    plt.close(fig)
    return ruta


def nota_tabla(ax, csv: str) -> None:
    """La vista de tabla es obligatoria y en una figura estática es el CSV.

    La guía de visualización pide que la identidad y los valores no dependan
    sólo del color; en una imagen para imprimir, el respaldo es el CSV que la
    generó, así que la figura dice cuál es.
    """
    ax.figure.text(
        0.0, -0.02, f"Valores por fold: {csv}", fontsize=7,
        color=TINTA_SECUNDARIA, ha="left", va="top",
    )
