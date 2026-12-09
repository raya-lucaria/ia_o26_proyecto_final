"""
gd_niveles.py - Niveles de prueba, uno por mecanica.

Cada nivel esta pensado para que SOLO se pueda pasar usando la mecanica que lo nombra:
los tests comprueban que sin ella no hay solucion.
"""
from gd_modos import Nivel, SUELO, TECHO


def nivel_gravedad() -> Nivel:
    """Muro de 120 de alto: solo se pasa invirtiendo la gravedad con el orbe azul."""
    return Nivel(blocks=[(800, 200, 120, SUELO)], spikes=[(1150, 30, 30, TECHO)],
                 orbs=[(700, 60, "blue")], end_x=1300)


def nivel_nave() -> Nivel:
    """Tramo de nave: pasar bajo un techo y luego sobre un bloque, y volver a cubo."""
    return Nivel(modos=[(300, "nave"), (1300, "cubo")],
                 blocks=[(600, 200, 110, TECHO), (900, 200, 110, SUELO)],
                 spikes=[(1500, 30, 30, SUELO)], end_x=1800)


def nivel_bola() -> Nivel:
    """Picos alternados en suelo y techo: la bola tiene que cambiar de lado cada vez."""
    return Nivel(modos=[(0, "bola")],
                 spikes=[(300, 30, 30, SUELO), (600, 30, 30, TECHO), (900, 30, 30, SUELO)],
                 end_x=1200)


def nivel_arana() -> Nivel:
    """Lo mismo que la bola, pero la araña se teletransporta (y se frena en los bloques)."""
    return Nivel(modos=[(0, "arana")],
                 spikes=[(300, 30, 30, SUELO), (600, 30, 30, TECHO), (900, 30, 30, SUELO)],
                 end_x=1200)


def nivel_ovni() -> Nivel:
    """Cada pulsacion nueva da un impulso: hay que 'aletear' para subir sobre el bloque."""
    return Nivel(modos=[(0, "ovni")],
                 blocks=[(500, 200, 110, SUELO), (900, 200, 110, TECHO)], end_x=1300)


def nivel_onda() -> Nivel:
    """Pasillo en zigzag: la onda solo sube o baja a velocidad fija."""
    return Nivel(modos=[(0, "onda")],
                 blocks=[(400, 100, 100, SUELO), (650, 100, 100, TECHO), (900, 100, 100, SUELO)],
                 end_x=1200)


def nivel_robot() -> Nivel:
    """Bloque de 60: el cubo salta 45, el robot llega a 70 si mantiene pulsado."""
    return Nivel(modos=[(0, "robot")], blocks=[(400, 120, 60, SUELO)], end_x=800)


def nivel_robot_como_cubo() -> Nivel:
    """El mismo nivel del robot, jugado con cubo (debe ser imposible)."""
    n = nivel_robot()
    n.modos = []
    return n


def nivel_portal_gravedad() -> Nivel:
    """Pasillo de picos en el suelo: el portal voltea la gravedad y el cubo pasa por el techo."""
    return Nivel(spikes=[(600 + 30 * i, 30, 30, SUELO) for i in range(10)],
                 gravedad=[(500, -1), (1000, 1)], end_x=1300)


def nivel_mini() -> Nivel:
    """Rendija de 25 de alto: el cubo (30) no cabe, el mini (20) si."""
    return Nivel(blocks=[(500, 300, 24, SUELO), (560, 200, 191, TECHO)],
                 tamanos=[(300, "mini"), (900, "normal")], end_x=1100)


def nivel_mini_sin_portal() -> Nivel:
    n = nivel_mini()
    n.tamanos = []
    return n


def nivel_sierra() -> Nivel:
    """Sierra baja de hitbox circular: hay que saltarla (su caja no es un rectangulo)."""
    return Nivel(sierras=[(400, 10, 18)], end_x=800)


def nivel_movil() -> Nivel:
    """Bloque de 60 que baja hasta 20 mientras te acercas: solo se pasa con el movimiento."""
    return Nivel(blocks=[(500, 200, 60, SUELO, [(300, 0), (500, -40)])], end_x=900)


def nivel_movil_estatico() -> Nivel:
    """El mismo bloque, pero quieto en 60: el cubo salta 45, es imposible."""
    return Nivel(blocks=[(500, 200, 60, SUELO)], end_x=900)


def nivel_rampa() -> Nivel:
    """Rampa de 0 a 60 seguida de una plataforma de 60: la rampa te sube sin saltar."""
    return Nivel(rampas=[(400, 120, 0, 60, SUELO)], blocks=[(520, 200, 60, SUELO)], end_x=900)


def nivel_rampa_sin_rampa() -> Nivel:
    n = nivel_rampa()
    n.rampas = []
    return n


def nivel_dual() -> Nivel:
    """Pico solo en el techo: inofensivo para un jugador, pero en dual el 2o jugador lo sufre."""
    return Nivel(spikes=[(600, 30, 30, TECHO)], duales=[(300, 900)], end_x=1000)


def nivel_dual_sin_dual() -> Nivel:
    n = nivel_dual()
    n.duales = []
    return n


def nivel_dash() -> Nivel:
    """Hilera de 4 picos: el dash estira el salto en linea recta y alcanza a cruzarla."""
    return Nivel(spikes=[(500 + 30 * i, 30, 30, SUELO) for i in range(4)],
                 orbs=[(520, 45, "dash")], end_x=1020)


def nivel_orbe_arana() -> Nivel:
    """La misma hilera, pero con un orbe de araña: teletransporta al techo y la esquiva."""
    return Nivel(spikes=[(500 + 30 * i, 30, 30, SUELO) for i in range(4)],
                 orbs=[(440, 45, "spider")], end_x=900)


def nivel_horizontal() -> Nivel:
    """Un pico que avanza hacia el jugador: hay que saltar antes que con el pico quieto."""
    return Nivel(spikes=[(700, 30, 30, SUELO, [(300, 0, 0), (600, 0, -150)])], end_x=1000)


def nivel_horizontal_quieto() -> Nivel:
    return Nivel(spikes=[(700, 30, 30, SUELO)], end_x=1000)


TODOS = {
    "gravedad": nivel_gravedad, "nave": nivel_nave, "bola": nivel_bola, "arana": nivel_arana,
    "ovni": nivel_ovni, "onda": nivel_onda, "robot": nivel_robot,
    "portal de gravedad": nivel_portal_gravedad, "mini": nivel_mini,
    "sierra": nivel_sierra, "movil": nivel_movil, "rampa": nivel_rampa, "dual": nivel_dual,
    "dash": nivel_dash, "orbe araña": nivel_orbe_arana, "horizontal": nivel_horizontal,
}
