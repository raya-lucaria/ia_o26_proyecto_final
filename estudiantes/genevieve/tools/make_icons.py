"""Genera el símbolo de Genevieve (SVG) y los íconos de la PWA (PNG).

    .venv/bin/python tools/make_icons.py

El símbolo ("la musa"):
    Un solo trazo que dibuja una G suelta, como un mechón de cabello en
    movimiento, y termina en un punto que es a la vez una nota musical y un
    destello. Es la firma de Genevieve: su origen es personal (cabello
    rubio, la música desde la infancia, la "otra identidad" de escenario),
    pero está abstraído para que cualquier artista lo sienta suyo.

    - El trazo va en champaña (rubio, luz de sol).
    - El punto va en rosa arena.
    - El fondo del ícono es rosa bebé: el color emocional de la marca.

Por qué un trazo grueso y casi sin detalles: tiene que reconocerse a
16 px (favicon) y recortado en círculo (ícono adaptable de Android).

El mismo dibujo se usa en dos formatos:
    - SVG (dentro de la app): curvas exactas.
    - PNG (íconos): se dibuja punto por punto con Pillow, 4 veces más
      grande, y se reduce para que los bordes queden suaves.
"""

# Path: rutas. Pillow: dibujar los PNG.
from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).resolve().parents[1] / "src" / "genevieve" / "static"

# Colores de la marca (ver app.css).
ROSA_BEBE = "#F6DCE5"
ROSA_ARENA = "#B97D8C"
CHAMPANA = "#C9A15E"
# Paso 38 (logo pulido): un mechón de luz y el brillo del punto.
CHAMPANA_LUZ = "#E6CB98"
BRILLO = "#F7E3EA"

# El trazo, en una caja de 100 x 100: tramos de curva Bézier cúbica
# (inicio, control 1, control 2, fin). Cada tramo empieza donde acaba el anterior.
TRAZO = [
    ((85, 19), (72, 6), (36, 9), (26, 40)),     # el remate que se levanta, como un mechón, y el arco superior
    ((26, 40), (17, 70), (44, 90), (66, 77)),   # curva inferior
    ((66, 77), (79, 69), (78, 55), (64, 52)),   # el rizo que entra: la barra de la G
]
GROSOR = 9          # grosor medio del trazo
# Paso 38: el trazo ya no es parejo; engrosa en la curva y adelgaza en las puntas,
# como un mechón de cabello. Grosor en el inicio, en lo más ancho y en el final.
GROSOR_PUNTA, GROSOR_MAX, GROSOR_FINAL = 5.0, 11.5, 6.0
# El mechón de luz: una línea fina por dentro del arco superior.
MECHON = ((79, 15), (64, 7), (40, 13), (31.5, 36))
GROSOR_MECHON = 2.2
BRILLO_PUNTO = (-2.1, -2.1, 2.0)   # desplazamiento x, y y radio del brillo del punto
PUNTO = (52, 52)    # la nota / el destello
RADIO_PUNTO = 6.5

# Nombre del archivo → lado en píxeles; "relleno" = cuánto ocupa el símbolo (zona segura).
ICONOS = {"icon-192.png": (192, 0.66), "icon-512.png": (512, 0.66),
          "apple-touch-icon.png": (180, 0.70), "icon-maskable-512.png": (512, 0.52),
          "favicon-32.png": (32, 0.86)}


def _bezier(p0, p1, p2, p3, pasos=80):
    """Puntos a lo largo de una curva Bézier cúbica."""
    puntos = []
    for i in range(pasos + 1):
        t = i / pasos
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        puntos.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                       a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return puntos


def _centro() -> list[tuple[float, float]]:
    """Los puntos del centro del trazo, de principio a fin."""
    puntos: list[tuple[float, float]] = []
    for i, tramo in enumerate(TRAZO):
        puntos += _bezier(*tramo)[(1 if i else 0):]
    return puntos


def _grosor(t: float) -> float:
    """Grosor en la posición t (0 = inicio, 1 = final): sube rápido y baja suave."""
    import math
    if t < 0.35:
        return GROSOR_PUNTA + (GROSOR_MAX - GROSOR_PUNTA) * math.sin(t / 0.35 * math.pi / 2)
    return GROSOR_FINAL + (GROSOR_MAX - GROSOR_FINAL) * math.cos((t - 0.35) / 0.65 * math.pi / 2)


def contorno() -> list[tuple[float, float]]:
    """El trazo como una figura cerrada: un borde de ida y el otro de vuelta.

    En cada punto se mide la dirección de la línea y se sale hacia los dos lados
    (la "normal") la mitad del grosor. Así el mismo dibujo sirve para el SVG y el PNG.
    """
    import math
    centro = _centro()
    n = len(centro)
    izquierda, derecha = [], []
    for i, (x, y) in enumerate(centro):
        ax, ay = centro[max(i - 1, 0)]
        bx, by = centro[min(i + 1, n - 1)]
        dx, dy = bx - ax, by - ay
        largo = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / largo, dx / largo
        mitad = _grosor(i / (n - 1)) / 2
        izquierda.append((x + nx * mitad, y + ny * mitad))
        derecha.append((x - nx * mitad, y - ny * mitad))
    return izquierda + derecha[::-1]


def _puntas() -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Círculos en las dos puntas para que terminen redondas: (x, y, radio)."""
    centro = _centro()
    return ((*centro[0], GROSOR_PUNTA / 2), (*centro[-1], GROSOR_FINAL / 2))


def svg() -> str:
    """El símbolo como SVG, con colores fijos (para el ícono y el logo de la app)."""
    figura = " ".join(f"{x:.2f} {y:.2f}" for x, y in contorno())
    (x0, y0, r0), (x1, y1, r1) = _puntas()
    m = MECHON
    bx, by, br = BRILLO_PUNTO
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img" aria-label="Genevieve">\n'
        f'  <path d="M {figura} Z" fill="{CHAMPANA}"/>\n'
        f'  <circle cx="{x0:.2f}" cy="{y0:.2f}" r="{r0}" fill="{CHAMPANA}"/>\n'
        f'  <circle cx="{x1:.2f}" cy="{y1:.2f}" r="{r1}" fill="{CHAMPANA}"/>\n'
        f'  <path d="M {m[0][0]} {m[0][1]} C {m[1][0]} {m[1][1]}, {m[2][0]} {m[2][1]}, {m[3][0]} {m[3][1]}" '
        f'fill="none" stroke="{CHAMPANA_LUZ}" stroke-width="{GROSOR_MECHON}" stroke-linecap="round"/>\n'
        f'  <circle cx="{PUNTO[0]}" cy="{PUNTO[1]}" r="{RADIO_PUNTO}" fill="{ROSA_ARENA}"/>\n'
        f'  <circle cx="{PUNTO[0] + bx}" cy="{PUNTO[1] + by}" r="{br}" fill="{BRILLO}"/>\n'
        '</svg>\n'
    )


def icono(lado: int, relleno: float) -> Image.Image:
    escala = 4
    grande = lado * escala
    imagen = Image.new("RGB", (grande, grande), ROSA_BEBE)
    dibujo = ImageDraw.Draw(imagen)
    # De la caja de 100 a píxeles, centrado y ocupando "relleno" del lado.
    factor = grande * relleno / 100
    margen = (grande - 100 * factor) / 2

    def px(x, y):
        return margen + x * factor, margen + y * factor

    dibujo.polygon([px(x, y) for x, y in contorno()], fill=CHAMPANA)
    for x, y, r in _puntas():
        cx, cy = px(x, y)
        dibujo.ellipse([cx - r * factor, cy - r * factor, cx + r * factor, cy + r * factor], fill=CHAMPANA)
    # Los detalles finos solo donde se alcanzan a ver (no en el favicon de 32 px).
    if lado >= 64:
        radio = GROSOR_MECHON * factor / 2
        for x, y in _bezier(*MECHON):
            cx, cy = px(x, y)
            dibujo.ellipse([cx - radio, cy - radio, cx + radio, cy + radio], fill=CHAMPANA_LUZ)
    cx, cy = px(*PUNTO)
    r = RADIO_PUNTO * factor
    dibujo.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ROSA_ARENA)
    if lado >= 64:
        bx, by, br = BRILLO_PUNTO
        cx, cy = px(PUNTO[0] + bx, PUNTO[1] + by)
        dibujo.ellipse([cx - br * factor, cy - br * factor, cx + br * factor, cy + br * factor], fill=BRILLO)
    return imagen.resize((lado, lado), Image.LANCZOS)


def muestra(claro: str, oscuro: str) -> str:
    """Muestra de un color de acento para Ajustes: mitad su tono claro, mitad su tono oscuro."""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">'
            f'<path d="M10 0 A10 10 0 0 0 10 20 Z" fill="{claro}"/>'
            f'<path d="M10 0 A10 10 0 0 1 10 20 Z" fill="{oscuro}"/></svg>\n')


# --- Íconos dentro de la app (Paso 38) ----------------------------------------
# Dibujados a mano en el mismo espíritu que el símbolo: líneas suaves y un poco
# onduladas (como cabello, no de regla) y, en casi todos, el punto rosa como firma.
# Caja de 32 x 32. "l" = línea (toma el color del texto: currentColor);
# "p" = el punto (toma el color de marca desde el CSS: fill de .icono).
# Salen en UN archivo (iconos.svg, un <symbol> por ícono) que la página usa con <use>,
# y los que el CSS pone solo (flecha, seguir, hecho) también como archivo suelto.
ICONOS_APP = {
    "menu": [("l", "M5 10 C12 7 20 13 27 10"), ("l", "M5 16 C12 13 20 19 27 16"),
             ("l", "M5 22 C12 19 18 24 22 22"), ("p", 26.5, 22, 1.8)],
    "atras": [("l", "M19 7 C12 12 11 20 19 25"), ("p", 22, 16, 1.8)],
    "seguir": [("l", "M13 7 C20 12 21 20 13 25")],
    "flecha": [("l", "M6 17 C12 15 18 18 25 16"), ("l", "M20 11 C23 13 25 15 25.5 16 C24 18 22 20 20 21")],
    "flecha-atras": [("l", "M26 17 C20 15 14 18 7 16"), ("l", "M12 11 C9 13 7 15 6.5 16 C8 18 10 20 12 21")],
    "hecho": [("l", "M7 17 C10 19 12 22 13 24 C16 16 21 10 26 7")],
    "reproducir": [("l", "M11 8 C13 9 23 14 24 16 C23 18 13 23 11 24 C10 19 10 13 11 8 Z")],
    "cerrar": [("l", "M9 9 C14 14 18 19 23 23"), ("l", "M23 9 C18 14 14 19 9 23")],
    "inicio": [("l", "M6 15 L16 7 L26 15"), ("l", "M9 13 V25 H23 V13"), ("p", 16, 19, 2)],
    "pedir": [("l", "M8 24 C10 18 18 9 25 6 C24 12 16 21 10 24 Z"), ("l", "M6 27 C8 26 9 25 10 24"),
              ("p", 24, 25, 1.8)],
    "biblioteca": [("l", "M8 8 H24 Q26 8 26 10 V22 Q26 24 24 24 H8 Q6 24 6 22 V10 Q6 8 8 8 Z"),
                   ("l", "M6 21 L13 15 L18 19 L21 17 L26 21"), ("p", 20, 12.5, 1.8)],
    "calendario": [("l", "M8 8 H24 Q26 8 26 10 V24 Q26 26 24 26 H8 Q6 26 6 24 V10 Q6 8 8 8 Z"),
                   ("l", "M6 13 H26 M11 5 V9 M21 5 V9"), ("p", 16, 19.5, 2)],
    "perfil": [("l", "M21 9 C18 5 11 6 10 12 C9 17 13 20 17 18 C19 17 19 14 17 14"),
               ("l", "M7 27 C9 22 13 21 16 21 C19 21 23 22 25 27"), ("p", 14.5, 13.5, 1.4)],
    "apariencia": [("l", "M26 16 A10 10 0 1 1 6 16 A10 10 0 1 1 26 16 Z"), ("l", "M16 6 C11 10 11 22 16 26"),
                   ("p", 20, 13, 1.8), ("p", 21, 19, 1.8)],
    "conoce": [("l", "M11 23 V9 L24 6 V20"), ("l", "M11.1 23 A2.6 2.6 0 1 1 5.9 23 A2.6 2.6 0 1 1 11.1 23 Z"),
               ("p", 21.5, 20, 2.6)],
}
LINEA_ICONO = 2.2


def _partes(partes) -> str:
    salida = []
    for parte in partes:
        if parte[0] == "l":
            salida.append(f'<path d="{parte[1]}" fill="none" stroke="currentColor" stroke-width="{LINEA_ICONO}" '
                          'stroke-linecap="round" stroke-linejoin="round"/>')
        else:
            salida.append(f'<circle cx="{parte[1]}" cy="{parte[2]}" r="{parte[3]}"/>')
    return "".join(salida)


def _rizo_d() -> str:
    """El trazo del símbolo como un solo camino (la línea central, sin grosor variable)."""
    inicio = TRAZO[0][0]
    return f"M {inicio[0]} {inicio[1]} " + " ".join(
        f"C {c1[0]} {c1[1]}, {c2[0]} {c2[1]}, {fin[0]} {fin[1]}" for _, c1, c2, fin in TRAZO)


def rizo_simbolo() -> str:
    """El rizo de la marca como motivo (Paso 40): la clave del pentagrama en cada sección."""
    return (f'<symbol id="rizo" viewBox="0 0 100 100"><path d="{_rizo_d()}" fill="none" '
            f'stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{PUNTO[0]}" cy="{PUNTO[1]}" r="{RADIO_PUNTO * 0.8}"/></symbol>')


def sprite() -> str:
    """Todos los íconos en un archivo: un <symbol id="…"> por ícono, más el rizo."""
    simbolos = "\n".join(f'  <symbol id="{nombre}" viewBox="0 0 32 32">{_partes(partes)}</symbol>'
                         for nombre, partes in ICONOS_APP.items())
    return f'<svg xmlns="http://www.w3.org/2000/svg">\n{simbolos}\n  {rizo_simbolo()}\n</svg>\n'


def rizo_suelto() -> str:
    """El rizo grueso, para usarlo como marca de agua desde el CSS (mask-image)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path d="{_rizo_d()}" fill="none" '
            f'stroke="#000" stroke-width="{GROSOR}" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{PUNTO[0]}" cy="{PUNTO[1]}" r="{RADIO_PUNTO}"/></svg>\n')


def suelto(nombre: str) -> str:
    """Un ícono solo, para usarlo como máscara desde el CSS (mask-image)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">{_partes(ICONOS_APP[nombre])}</svg>\n')


if __name__ == "__main__":
    (STATIC / "logo-mark.svg").write_text(svg(), encoding="utf-8")
    print("logo-mark.svg")
    (STATIC / "iconos.svg").write_text(sprite(), encoding="utf-8")
    print("iconos.svg")
    (STATIC / "iconos").mkdir(exist_ok=True)
    for nombre in ("seguir", "flecha", "hecho"):
        (STATIC / "iconos" / f"{nombre}.svg").write_text(suelto(nombre), encoding="utf-8")
        print(f"iconos/{nombre}.svg")
    (STATIC / "iconos" / "rizo.svg").write_text(rizo_suelto(), encoding="utf-8")
    print("iconos/rizo.svg")
    # Las muestras de color salen de design_tokens: una sola fuente de verdad.
    import sys
    sys.path.insert(0, str(STATIC.parents[1]))
    from genevieve.design_tokens import ACCENTS
    (STATIC / "muestras").mkdir(exist_ok=True)
    for nombre, acento in ACCENTS.items():
        (STATIC / "muestras" / f"{nombre}.svg").write_text(
            muestra(acento["claro"]["acento"], acento["oscuro"]["acento"]), encoding="utf-8")
        print(f"muestras/{nombre}.svg")
    for nombre, (lado, relleno) in ICONOS.items():
        icono(lado, relleno).save(STATIC / nombre, "PNG", optimize=True)
        print(f"{nombre}: {lado}x{lado}")
