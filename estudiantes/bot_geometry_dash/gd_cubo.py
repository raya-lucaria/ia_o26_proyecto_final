"""
gd_cubo.py - Analisis exacto del modo cubo (fase 1 del proyecto).

Recursion hacia atras sobre (frame, estado) con memoizacion.
Estado = (y, v, en_suelo, prev, usados)
  prev   : si estaba pulsado el frame anterior (los orbes piden pulsacion nueva)
  usados : mascara de bits de orbes ya activados (un orbe = un uso)
Accion = mantener (1) o soltar (0).

Todos los parametros de Fisica son valores de ejemplo: hay que medirlos del juego real.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from functools import lru_cache

sys.setrecursionlimit(50000)
EPS = 1e-9


@dataclass(frozen=True)
class Fisica:
    v0: float = 10.0          # velocidad de salto
    g: float = 1.0            # gravedad por frame
    lado: float = 30.0        # lado del cubo
    spike_shrink: float = 8.0  # recorte de hitbox de los picos
    pad_v: dict = field(default_factory=lambda: {"pink": 10, "yellow": 14, "red": 19})
    orb_v: dict = field(default_factory=lambda: {"pink": 7, "yellow": 10, "red": 14})
    orb_size: float = 30.0


@dataclass
class Nivel:
    spikes: list = field(default_factory=list)   # (x, ancho, alto)
    blocks: list = field(default_factory=list)   # (x, ancho, alto)
    pads: list = field(default_factory=list)     # (x, ancho, tipo)
    orbs: list = field(default_factory=list)     # (x_centro, y_centro, tipo)
    speed_segments: list = field(default_factory=lambda: [(0, 6)])  # (x_inicio, u/frame)
    end_x: float = 1000.0


def posiciones(nivel: Nivel) -> list[float]:
    """X[t] = posicion horizontal del cubo en el frame t."""
    X = [0.0]
    while X[-1] < nivel.end_x:
        v = [s for x0, s in nivel.speed_segments if x0 <= X[-1]][-1]
        X.append(X[-1] + v)
    return X


class Simulador:
    def __init__(self, nivel: Nivel, fisica: Fisica | None = None,
                 usar_pads: bool = True, usar_orbes: bool = True):
        self.n = nivel
        self.f = fisica or Fisica()
        self.usar_pads, self.usar_orbes = usar_pads, usar_orbes
        self.X = posiciones(nivel)
        self.T = len(self.X) - 1

    # ---- geometria ----
    def _overlap(self, px, y, bx, by, bw, bh):
        s = self.f.lado
        return px < bx + bw and px + s > bx and y < by + bh - EPS and y + s > by + EPS

    def choca(self, px, y) -> bool:
        k = self.f.spike_shrink
        for x, w, h in self.n.spikes:
            if self._overlap(px, y, x + k, 0, w - 2 * k, h - k):
                return True
        return any(self._overlap(px, y, x, 0, w, h) for x, w, h in self.n.blocks)

    def soporte(self, y_prev, px) -> float:
        """Superficie mas alta que esta a la altura del cubo o por debajo."""
        s, best = self.f.lado, 0.0
        for x, w, h in self.n.blocks:
            if px < x + w and px + s > x and h <= y_prev + EPS:
                best = max(best, h)
        return best

    def _orbe_activado(self, px, y, hold, prev, usados):
        if not hold or prev:
            return None
        r = self.f.orb_size
        for i, (ox, oy, _) in enumerate(self.n.orbs):
            if usados >> i & 1:
                continue
            if self._overlap(px, y, ox - r / 2, oy - r / 2, r, r):
                return i
        return None

    # ---- dinamica ----
    def paso(self, t, s, hold):
        """Siguiente estado, o None si el cubo muere."""
        f = self.f
        y, v, suelo, prev, usados = s
        y0 = y
        orbe = (self._orbe_activado(self.X[t], y, hold, prev, usados)
                if self.usar_orbes else None)

        if orbe is not None:                      # impulso de orbe (incluso en el aire)
            v, suelo = f.orb_v[self.n.orbs[orbe][2]], False
            usados |= 1 << orbe
        elif suelo and hold:                      # salto desde una superficie
            v, suelo = f.v0, False
        elif not suelo:                           # fisica en el aire
            v -= f.g
            y += v

        px = self.X[t + 1]
        top = self.soporte(y0, px)
        if suelo:
            if top < y - EPS:                     # se acabo la plataforma: cae
                suelo, v = False, 0
        elif v <= 0 and y <= top + EPS:           # aterriza
            y, v, suelo = top, 0, True

        if suelo and self.usar_pads:              # pad: impulso forzado
            for x, w, tipo in self.n.pads:
                if px < x + w and px + f.lado > x and abs(y) < EPS:
                    v, suelo = f.pad_v[tipo], False
                    break

        if self.choca(px, y):
            return None
        r = f.orb_size
        for i, (ox, _, _) in enumerate(self.n.orbs):   # limpiar orbes ya superados
            if ox + r / 2 <= px:
                usados &= ~(1 << i)
        return (round(y, 6), round(v, 6), suelo, hold, usados)

    # ---- recursion hacia atras ----
    def resolver(self):
        """Lista de inputs (0/1 por frame) que completa el nivel, o None."""
        @lru_cache(maxsize=None)
        def viable(t, s):
            if t == self.T:
                return True
            return any((ns := self.paso(t, s, h)) is not None and viable(t + 1, ns)
                       for h in (0, 1))

        s, inputs = (0.0, 0, True, 0, 0), []
        if not viable(0, s):
            return None
        for t in range(self.T):
            for h in (0, 1):
                ns = self.paso(t, s, h)
                if ns is not None and viable(t + 1, ns):
                    inputs.append(h)
                    s = ns
                    break
        return inputs

    def reproducir(self, inputs):
        """Aplica una secuencia de inputs; devuelve el frame de muerte o None si sobrevive."""
        s = (0.0, 0, True, 0, 0)
        for t, h in enumerate(inputs):
            s = self.paso(t, s, h)
            if s is None:
                return t
        return None


def pulsaciones(inputs):
    """Frames donde empieza cada pulsacion."""
    return [t for t, h in enumerate(inputs) if h and (t == 0 or not inputs[t - 1])]


def ventana_salto(spike_x: float, velocidad: float, fisica: Fisica | None = None):
    """Frames de espera (antes de un unico salto) que esquivan un pico solo."""
    nivel = Nivel(spikes=[(spike_x, 30, 30)], speed_segments=[(0, velocidad)],
                  end_x=spike_x + 200)
    sim = Simulador(nivel, fisica)
    ok = []
    for espera in range(sim.T):
        inputs = [1 if t == espera else 0 for t in range(sim.T)]
        if sim.reproducir(inputs) is None:
            ok.append(espera)
    return ok


# ---------- Niveles de prueba ----------
def nivel_basico() -> Nivel:
    return Nivel(spikes=[(300, 30, 30), (900, 30, 30)], blocks=[(600, 90, 30)],
                 speed_segments=[(0, 6), (700, 12)], end_x=1200)


def nivel_orbes() -> Nivel:
    return Nivel(spikes=[(300, 30, 30)] + [(1500 + 30 * i, 30, 30) for i in range(6)],
                 blocks=[(600, 90, 30), (1100, 60, 60)],
                 pads=[(1000, 30, "yellow")], orbs=[(1590, 40, "yellow")],
                 speed_segments=[(0, 6), (700, 12)], end_x=2000)
