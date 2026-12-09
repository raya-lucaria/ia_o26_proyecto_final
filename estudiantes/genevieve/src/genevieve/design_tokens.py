"""Sistema de color de Genevieve: temas claro y oscuro, y colores de acento.

Una sola fuente de verdad:
    Los colores viven aquí, en Python. De aquí sale el CSS de los temas
    (theme_css(), que la app sirve en /tema.css) y aquí miden las pruebas
    el contraste de cada combinación (WCAG). Si alguien cambia un color y
    rompe la legibilidad, una prueba falla.

La identidad (ver docs/GENEVIEVE_BRAND.md):
    - Rosa bebé y rosa arena son el origen emocional de la marca; champaña
      evoca el rubio y la luz. Se usan en acentos, estados seleccionados y
      momentos de marca, no en todas partes.
    - El modo oscuro está DISEÑADO aparte: carbón con un toque ciruela y
      rosa apagado; nunca negro puro ni rosa saturado.
    - Cada artista puede elegir otro color de acento: la marca da el origen,
      pero el espacio es de ella.

Contraste mínimo (WCAG 2.1 AA): 4.5 para el texto normal y 3 para los
bordes de los controles. Lo comprueba tests/test_design.py.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# Colores de la marca (también en el símbolo: tools/make_icons.py).
BRAND = {
    "rosa_bebe": "#F6DCE5",
    "rosa_arena": "#C68F9D",
    "champana": "#C9A15E",
    "marfil": "#FAF7F4",
    "carbon": "#29262B",
}

# Colores base de cada tema (no cambian con el acento).
THEMES: dict[str, dict[str, str]] = {
    "claro": {
        "fondo": "#FAF7F4",        # marfil cálido
        "superficie": "#FFFDFB",
        "tinta": "#29262B",        # carbón
        "tenue": "#6E5C62",        # taupe, oscurecido para que el texto secundario se lea
        "linea": "#E9DEE1",
        "control": "#8F7B7D",      # taupe suave del brief: borde de los campos (contraste ≥ 3)
        "marca": "#C68F9D",        # rosa arena: detalles de marca, no texto
        "champana": "#C9A15E",
        "exito": "#2F6B4A", "exito_fondo": "#E3F1E8",
        "aviso": "#7A4E10", "aviso_fondo": "#FBEEDB",
        "error": "#9B2F3A", "error_fondo": "#FBE3E5",
    },
    "oscuro": {
        "fondo": "#1E1B1F",        # carbón con un toque ciruela, no negro
        "superficie": "#28232A",
        "tinta": "#F3EAEC",
        "tenue": "#BCADB2",
        "linea": "#3A3239",
        "control": "#7E6F76",
        "marca": "#D9A3B1",
        "champana": "#D9B97C",
        "exito": "#9FD3B2", "exito_fondo": "#1F3328",
        "aviso": "#F0C88A", "aviso_fondo": "#3A2E1C",
        "error": "#F2A7AF", "error_fondo": "#3D2228",
    },
}

# Colores de acento que puede elegir la artista. Cada uno define, por tema:
#   acento:  botones, enlaces y estados activos
#   sobre:   el texto encima de un botón con ese color
#   suave:   fondos de selección y etiquetas
ACCENTS: dict[str, dict[str, dict[str, str]]] = {
    "rosa": {      # el de Genevieve (por defecto)
        "claro": {"acento": "#8E4A5D", "sobre": "#FFFFFF", "suave": "#F6DCE5"},
        "oscuro": {"acento": "#E3A9B8", "sobre": "#2A1F24", "suave": "#3D2B33"},
    },
    "champana": {
        "claro": {"acento": "#7A5A22", "sobre": "#FFFFFF", "suave": "#F3E7CF"},
        "oscuro": {"acento": "#D9B97C", "sobre": "#231C10", "suave": "#3A3122"},
    },
    "salvia": {
        "claro": {"acento": "#4A6652", "sobre": "#FFFFFF", "suave": "#E1EBE2"},
        "oscuro": {"acento": "#A9C5AF", "sobre": "#18221B", "suave": "#26332A"},
    },
    "oceano": {
        "claro": {"acento": "#345C76", "sobre": "#FFFFFF", "suave": "#DCE8F0"},
        "oscuro": {"acento": "#9EC3DB", "sobre": "#12202A", "suave": "#22323D"},
    },
    "grafito": {
        "claro": {"acento": "#3E3A40", "sobre": "#FFFFFF", "suave": "#E8E5E8"},
        "oscuro": {"acento": "#D3CCD0", "sobre": "#1E1B1F", "suave": "#35303A"},
    },
}

# Nombres que ve la artista.
THEME_NAMES = {"auto": "Como mi teléfono", "claro": "Claro", "oscuro": "Oscuro"}
ACCENT_NAMES = {"rosa": "Rosa Genevieve", "champana": "Champaña", "salvia": "Salvia",
                "oceano": "Océano", "grafito": "Grafito"}

DEFAULT_THEME = "auto"
DEFAULT_ACCENT = "rosa"


def _block(selector: str, values: dict[str, str]) -> str:
    """Un bloque CSS con variables: --fondo: #...; etc."""
    lines = "".join(f"  --{name.replace('_', '-')}: {value};\n" for name, value in values.items())
    return f"{selector} {{\n{lines}}}\n"


def theme_css() -> str:
    """El CSS de los temas y acentos, generado desde los diccionarios de arriba.

    Cómo se elige el tema:
      - <html data-theme="claro"> o "oscuro": lo eligió la artista.
      - sin data-theme (o "auto"): sigue al teléfono (prefers-color-scheme).
    Cómo se elige el acento: <html data-accent="salvia">; sin él, rosa.
    """
    css = ["/* Generado por genevieve.design_tokens.theme_css(): no editar a mano. */\n"]
    dark_auto = ':root:not([data-theme="claro"])'
    dark_forced = ':root[data-theme="oscuro"]'

    # 1. Colores base: claro por defecto; oscuro si el teléfono lo pide o la artista lo eligió.
    css.append(_block(":root", {**THEMES["claro"], **ACCENTS[DEFAULT_ACCENT]["claro"]}))
    css.append("@media (prefers-color-scheme: dark) {\n"
               + _block(dark_auto, {**THEMES["oscuro"], **ACCENTS[DEFAULT_ACCENT]["oscuro"]}) + "}\n")
    css.append(_block(dark_forced, {**THEMES["oscuro"], **ACCENTS[DEFAULT_ACCENT]["oscuro"]}))

    # 2. Acentos elegidos (el rosa ya es el de base).
    for name, accent in ACCENTS.items():
        if name == DEFAULT_ACCENT:
            continue
        css.append(_block(f':root[data-accent="{name}"]', accent["claro"]))
        css.append("@media (prefers-color-scheme: dark) {\n"
                   + _block(f'{dark_auto}[data-accent="{name}"]', accent["oscuro"]) + "}\n")
        css.append(_block(f'{dark_forced}[data-accent="{name}"]', accent["oscuro"]))

    # 3. El navegador también dibuja sus controles en el tema correcto.
    css.append(':root { color-scheme: light dark; }\n:root[data-theme="claro"] { color-scheme: light; }\n'
               ':root[data-theme="oscuro"] { color-scheme: dark; }\n')
    return "".join(css)


# --- Contraste (WCAG 2.1) ---------------------------------------------------


def _luminance(hex_color: str) -> float:
    """Luminancia relativa de un color, según la fórmula de WCAG."""
    hex_color = hex_color.lstrip("#")
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    """Contraste entre dos colores: de 1 (iguales) a 21 (negro sobre blanco)."""
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)
