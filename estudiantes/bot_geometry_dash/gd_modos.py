"""
gd_modos.py - Todos los modos y objetos de Geometry Dash sobre la misma recursion hacia atras.

Modos    : cubo, nave, bola, ovni, onda, robot, arana
Orbes    : pink / yellow / red (impulso), blue (invierte g), green (invierte g con impulso)
Pads     : pink / yellow / red (impulso), blue (invierte g)
Orbes extra: black (cae rapido), spider (teletransporte), dash / dash_up / dash_down (vuelo recto)
Obstaculos: picos, bloques, sierras (hitbox circular), rampas (pendientes)
Moviles  : picos, bloques y sierras se mueven en vertical y horizontal (keyframes por posicion)
Tunel    : la altura del tunel (techo) puede cambiar a lo largo del nivel
Portales : modo, gravedad, tamano (mini), velocidad, espejo, teletransporte
Dual     : dos jugadores con el mismo input (el 2o espejado y con gravedad opuesta)

Idea clave: la fisica se calcula en coordenadas "de gravedad" (w, wv):
  w  = distancia desde la superficie sobre la que "cae" el jugador (suelo si g normal,
       techo si esta invertida);  wv = velocidad alejandose de esa superficie.
Invertir la gravedad es el cambio de variable  w <- H - L - w,  wv <- -wv.

Estado = (w, wv, apoyado, prev, usados, gd, L, ext, sube)
  prev   : si estaba pulsado el frame anterior (orbes, ovni, bola y araña piden pulsacion nueva)
  usados : mascara de bits de orbes ya activados
  gd     : +1 gravedad normal, -1 invertida
  L      : lado de la caja del jugador (cambia con el tamano y con la onda)
  ext    : frames de impulso extra que le quedan al robot mientras mantienes pulsado
  sube   : cuanto subio la superficie en el ultimo frame (rampas): al salir de ella, impulsa
Accion = mantener (1) o soltar (0).

Todo es entero a proposito: asi el espacio de estados es finito, la memoizacion funciona
y se puede decidir en cada frame (nave, onda, ovni) sin que la busqueda explote.
Los parametros de Fisica son valores de ejemplo: hay que medirlos del juego real.

Objetos moviles: un objeto lleva como ultimo elemento una lista de keyframes [(x, dy[, dx]), ...].
Como el tiempo avanza con la posicion del jugador, (dx, dy) se interpola segun la x del jugador.

Dash: ext < 0 cuenta los frames de vuelo recto que le quedan (mientras mantengas pulsado).
No acelera al jugador en horizontal: la posicion sigue siendo el tiempo del nivel.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

from gd_cubo import posiciones, pulsaciones  # noqa: F401  (pulsaciones se reexporta)

EPS = 1e-9
SUELO, TECHO = "suelo", "techo"

MODOS = ("cubo", "nave", "bola", "ovni", "onda", "robot", "arana")
CON_SUPERFICIE = ("cubo", "robot", "bola", "arana")          # se "apoyan" en suelo/techo/bloques
MODOS_ORBE = ("cubo", "robot", "bola", "ovni", "arana")      # donde los orbes responden
MODOS_PAD = ("cubo", "robot", "bola", "ovni", "arana")       # donde los pads empujan


@dataclass(frozen=True)
class Fisica:
    # cubo
    v0: int = 10
    g: int = 1
    lado: int = 30
    spike_shrink: int = 8
    # pads y orbes
    pad_v: dict = field(default_factory=lambda: {"pink": 10, "yellow": 14, "red": 19, "blue": 0,
                                                 "spider": 0})
    orb_v: dict = field(default_factory=lambda: {"pink": 7, "yellow": 10, "red": 14,
                                                 "blue": 0, "green": 10, "black": -15,
                                                 "spider": 0, "dash": 0, "dash_up": 0,
                                                 "dash_down": 0})
    orb_size: int = 30
    # nave
    nave_acc: int = 1
    nave_g: int = 1
    nave_vmax: int = 5
    # ovni
    ufo_v: int = 7          # impulso de cada pulsacion nueva
    ufo_vmax: int = 7       # velocidad maxima de caida
    # onda
    onda_v: int = 6         # velocidad vertical constante (45 grados a velocidad 1x)
    onda_lado: int = 14     # su caja es mas chica que la del cubo
    onda_lado_mini: int = 10
    # bola
    bola_g: int = 2
    bola_vmax: int = 14
    # robot
    robot_v: int = 7        # velocidad de subida mientras mantienes pulsado
    robot_frames: int = 6   # cuantos frames puede sostener el impulso
    # mini
    mini_lado: int = 20     # el mini tambien escala saltos, orbes y pads por 4/5
    # objetos nuevos
    sierra_shrink: int = 4  # la hitbox de la sierra es mas chica que su dibujo
    plat_sube: int = 8      # una plataforma que sube hasta esto por frame levanta al jugador
    dash_frames: int = 8    # duracion maxima del dash
    dash_vy: int = 5        # velocidad vertical de los dash en diagonal


@dataclass
class Nivel:
    spikes: list = field(default_factory=list)   # (x, ancho, alto, lado[, keyframes])
    blocks: list = field(default_factory=list)   # (x, ancho, alto, lado[, keyframes])
    sierras: list = field(default_factory=list)  # (cx, cy, radio[, keyframes])
    rampas: list = field(default_factory=list)   # (x, ancho, h_inicio, h_fin, lado)
    pads: list = field(default_factory=list)     # (x, ancho, tipo, lado)
    orbs: list = field(default_factory=list)     # (x_centro, y_centro, tipo)
    modos: list = field(default_factory=list)    # (x_inicio, modo); por defecto "cubo"
    gravedad: list = field(default_factory=list)  # (x, +1 | -1): portal de gravedad
    tamanos: list = field(default_factory=list)  # (x, "mini" | "normal"): portal de tamano
    espejos: list = field(default_factory=list)  # x: portal de espejo (no cambia la fisica)
    teletransportes: list = field(default_factory=list)  # (x, y_destino): portal de teletransporte
    duales: list = field(default_factory=list)   # (x_inicio, x_fin): tramos de modo dual
    speed_segments: list = field(default_factory=lambda: [(0, 6)])  # portales de velocidad
    altura: int = 240                            # altura del tunel (suelo a techo)
    alturas: list = field(default_factory=list)  # (x, altura): el techo sube o baja desde x
    end_x: float = 1000.0


def _rango(lado, h, H):
    """(y_inferior, alto) de un objeto de altura h pegado al suelo o al techo."""
    return (0, h) if lado == SUELO else (H - h, h)


def _mov(keyframes, px):
    """(dx, dy) de un objeto movil cuando el jugador esta en px. Keyframes: (x, dy[, dx])."""
    if not keyframes:
        return (0, 0)

    def v(k):
        return (k[2] if len(k) > 2 else 0, k[1])

    if px <= keyframes[0][0]:
        return v(keyframes[0])
    for a, b in zip(keyframes, keyframes[1:]):
        if px <= b[0]:
            (dxa, dya), (dxb, dyb) = v(a), v(b)
            d, t = b[0] - a[0], px - a[0]
            return (dxa + int((dxb - dxa) * t // d), dya + int((dyb - dya) * t // d))
    return v(keyframes[-1])


def _dy(keyframes, px):
    """Desplazamiento vertical (en y real) de un objeto movil cuando el jugador esta en px."""
    return _mov(keyframes, px)[1]


def _desempacar(obj, n_fijos):
    """(campos fijos..., keyframes o None) de un objeto con keyframes opcionales."""
    return tuple(obj[:n_fijos]) + ((obj[n_fijos] if len(obj) > n_fijos else None),)


class SimuladorModos:
    def __init__(self, nivel: Nivel, fisica: Fisica | None = None,
                 usar_pads: bool = True, usar_orbes: bool = True):
        if nivel.duales and type(self) is SimuladorModos:
            raise ValueError("el nivel tiene tramos duales: usa simulador(nivel) o SimuladorDual")
        self.n = nivel
        self.f = fisica or Fisica()
        self.H = nivel.altura
        self.usar_pads, self.usar_orbes = usar_pads, usar_orbes
        for _, m in nivel.modos:
            if m not in MODOS:
                raise ValueError(f"modo desconocido: {m!r} (validos: {', '.join(MODOS)})")
        self.X = posiciones(nivel)
        self.T = len(self.X) - 1
        m0 = self.modo(self.X[0])
        self.estado_inicial = (0, 0, True, 0, 0, 1, self.lado(m0, self.mini(self.X[0])), 0, 0)

    # ---- portales por posicion ----
    def modo(self, px):
        m = "cubo"
        for x0, nombre in sorted(self.n.modos):
            if x0 <= px:
                m = nombre
        return m

    def mini(self, px):
        es = False
        for x0, tam in sorted(self.n.tamanos):
            if x0 <= px:
                es = tam == "mini"
        return es

    def lado(self, modo, mini):
        if modo == "onda":
            return self.f.onda_lado_mini if mini else self.f.onda_lado
        return self.f.mini_lado if mini else self.f.lado

    def alt(self, px):
        """Altura del tunel cuando el jugador esta en px."""
        h = self.n.altura
        for x0, hh in sorted(self.n.alturas):
            if x0 <= px:
                h = hh
        return h

    def a_y(self, w, gd, L, H=None):
        return w if gd == 1 else (self.H if H is None else H) - L - w

    # ---- geometria ----
    @staticmethod
    def _overlap(L, px, y, bx, by, bw, bh):
        return px < bx + bw and px + L > bx and y < by + bh - EPS and y + L > by + EPS

    def choca(self, px, y, L, H=None):
        k = self.f.spike_shrink
        H = self.H if H is None else H
        for obj in self.n.spikes:
            x, w, h, lado, kf = _desempacar(obj, 4)
            by, bh = _rango(lado, h - k, H)
            dx, dy = _mov(kf, px)
            if self._overlap(L, px, y, x + k + dx, by + dy, w - 2 * k, bh):
                return True
        for obj in self.n.blocks:
            x, w, h, lado, kf = _desempacar(obj, 4)
            by, bh = _rango(lado, h, H)
            dx, dy = _mov(kf, px)
            if self._overlap(L, px, y, x + dx, by + dy, w, bh):
                return True
        r_menos = self.f.sierra_shrink
        for obj in self.n.sierras:
            cx, cy, r, kf = _desempacar(obj, 3)
            dx, dy = _mov(kf, px)
            cx, cy = cx + dx, cy + dy
            qx = min(max(cx, px), px + L)              # punto de la caja mas cercano al centro
            qy = min(max(cy, y), y + L)
            if (qx - cx) ** 2 + (qy - cy) ** 2 < (r - r_menos) ** 2:
                return True
        return False

    def _alto_ef(self, lado, h, kf, px):
        """Altura de un bloque medida desde su superficie, contando su movimiento."""
        dy = _dy(kf, px)
        return h + dy if lado == SUELO else h - dy

    def soporte(self, w_prev, px, gd, L, tol=0):
        """Altura (en coordenadas de gravedad) de la superficie de bloques que sostiene."""
        lado_actual = SUELO if gd == 1 else TECHO
        best = 0
        for obj in self.n.blocks:
            x, w, h, lado, kf = _desempacar(obj, 4)
            x += _mov(kf, px)[0]
            if lado == lado_actual and px < x + w and px + L > x:
                he = self._alto_ef(lado, h, kf, px)
                if he <= w_prev + tol + EPS:
                    best = max(best, he)
        return best

    def soporte_rampa(self, px, gd, L, vel):
        """(altura, subida por frame) de la rampa bajo el jugador; (0, 0) si no hay."""
        lado_actual = SUELO if gd == 1 else TECHO
        best, subida = 0, 0
        for x, w, h0, h1, lado in self.n.rampas:
            if lado != lado_actual or not (px < x + w and px + L > x):
                continue
            muestras = {min(max(px, x), x + w), min(max(px + L, x), x + w)}
            for xs in muestras:
                alto = h0 + int((h1 - h0) * (xs - x) // w)
                if alto > best or (alto == best and subida == 0):
                    best, subida = alto, int((h1 - h0) * vel // w)
        return best, subida

    def limite_arriba(self, w, px, gd, L, H=None):
        """w del primer obstaculo solido por encima del jugador (lo que frena a la arana)."""
        lado_actual = SUELO if gd == 1 else TECHO
        H = self.H if H is None else H
        lim = H
        for obj in self.n.blocks:
            x, wd, h, lado, kf = _desempacar(obj, 4)
            x += _mov(kf, px)[0]
            if px < x + wd and px + L > x:
                he = self._alto_ef(lado, h, kf, px)
                lo = 0 if lado == lado_actual else H - he
                if lo >= w + L - EPS:
                    lim = min(lim, lo)
        return lim

    def _teletransportar(self, w, gd, L, px, H):
        """Salto instantaneo a la superficie opuesta (o al primer obstaculo): (gd nuevo, w nuevo)."""
        lim = self.limite_arriba(w, px, gd, L, H)
        return -gd, H - L - (lim - L)

    def _orbe_activado(self, px, y, fresh, usados, L):
        if not fresh:
            return None
        r = self.f.orb_size
        for i, (ox, oy, _) in enumerate(self.n.orbs):
            if usados >> i & 1:
                continue
            if self._overlap(L, px, y, ox - r / 2, oy - r / 2, r, r):
                return i
        return None

    # ---- dinamica ----
    def paso(self, t, s, hold):
        f = self.f
        w, wv, suelo, prev, usados, gd, L, ext, sube = s
        x0, x1 = self.X[t], self.X[t + 1]
        H = self.alt(x1)                               # el estado queda referido al techo en x1
        modo = self.modo(x0)
        modo_prev = self.modo(self.X[t - 1]) if t > 0 else modo
        mini = self.mini(x0)

        def esc(v):                                    # el mini salta y rebota menos
            return (v * 4) // 5 if mini else v

        # 0. cambios de tamano / modo y portales de gravedad y teletransporte
        nuevo_L = self.lado(modo, mini)
        if nuevo_L != L:
            if gd == -1:
                w += L - nuevo_L                       # el techo es la referencia
            L = nuevo_L
        H_ant = self.alt(x0)
        if gd == -1 and H != H_ant and not suelo:
            w += H - H_ant                             # en el aire conserva su y; apoyado, sigue al techo
        if modo != modo_prev:
            ext = 0
            if modo not in CON_SUPERFICIE:
                suelo = False
            if modo == "onda":
                wv = 0
        for xg, ng in self.n.gravedad:
            if x0 <= xg < x1 and ng != gd:
                gd, w, wv, suelo, ext, sube = ng, H - L - w, -wv, False, 0, 0
        for xt, yd in self.n.teletransportes:
            if x0 <= xt < x1:
                w = yd if gd == 1 else H - L - yd
                suelo, sube = False, 0

        fresh = bool(hold) and not prev
        orbe = None
        if modo in MODOS_ORBE and self.usar_orbes:
            orbe = self._orbe_activado(x0, self.a_y(w, gd, L, H), fresh, usados, L)
        w0 = w

        # 1. movimiento segun el modo
        if orbe is not None:                           # un orbe tiene prioridad sobre el modo
            tipo = self.n.orbs[orbe][2]
            usados |= 1 << orbe
            suelo, ext = False, 0
            wv = esc(f.orb_v[tipo])
            if tipo in ("blue", "green"):
                gd, w = -gd, H - L - w
            elif tipo == "spider":
                gd, w = self._teletransportar(w, gd, L, x1, H)
                wv, suelo = 0, True
            elif tipo.startswith("dash"):
                ext = -f.dash_frames
                wv = {"dash": 0, "dash_up": f.dash_vy, "dash_down": -f.dash_vy}[tipo]
            w0 = w
        elif ext < 0 and modo not in ("nave", "onda"):    # dash: vuelo recto mientras mantengas
            if hold:
                ext += 1
                w += wv
            else:
                ext = 0
                wv -= f.g
                w += wv
        elif modo == "cubo":
            if suelo and hold:
                wv, suelo = esc(f.v0), False
            elif not suelo:
                wv -= f.g
                w += wv
        elif modo == "robot":
            if suelo and hold:
                wv, suelo, ext = esc(f.robot_v), False, f.robot_frames
            elif not suelo:
                if hold and ext > 0:                   # sostiene el impulso mientras mantienes
                    ext -= 1
                    wv = esc(f.robot_v)
                else:
                    ext = 0
                    wv -= f.g
                w += wv
        elif modo == "nave":
            suelo = False
            wv += f.nave_acc if hold else -f.nave_g
            wv = max(-f.nave_vmax, min(f.nave_vmax, wv))
            w += wv
        elif modo == "ovni":
            suelo = False
            wv = f.ufo_v if fresh else max(wv - f.g, -f.ufo_vmax)
            w += wv
        elif modo == "onda":
            suelo = False
            wv = f.onda_v if hold else -f.onda_v
            w += wv
        elif modo == "bola":
            if suelo and fresh:                        # invierte la gravedad desde una superficie
                gd, w = -gd, H - L - w
                wv, suelo = 0, False
                w0 = w
            elif not suelo:
                wv = max(wv - f.bola_g, -f.bola_vmax)
                w += wv
        elif modo == "arana":
            if suelo and fresh:                        # teletransporte a la superficie opuesta
                gd, w = self._teletransportar(w, gd, L, x1, H)
                wv, suelo = 0, True
                w0 = w
            elif not suelo:
                wv -= f.g
                w += wv

        # 2. aterrizaje, plataformas (que pueden moverse), rampas y topes
        top_b = self.soporte(w0, x1, gd, L, f.plat_sube if suelo else 0)
        top_r, subida_r = self.soporte_rampa(x1, gd, L, x1 - x0)
        top = max(top_b, top_r)
        if suelo:
            en_rampa = top_r > 0 and top_r >= top_b
            if top < w - EPS and not (en_rampa and subida_r < 0 and w - top <= -subida_r + 1):
                wv = sube if sube > 0 else 0           # se acabo la superficie: cae o sale disparado
                suelo, sube = False, 0
            else:                                      # sigue la superficie (sube o baja pegado)
                w = top
                sube = subida_r if en_rampa else 0
        else:
            sube = 0
            if wv <= 0 and w <= top + EPS:             # aterriza (nave, onda y ovni solo se deslizan)
                w, wv, ext = top, 0, 0
                suelo = modo in CON_SUPERFICIE
        if w > H - L:                                  # tope de la superficie opuesta
            w, wv = H - L, min(wv, 0)

        # 3. pads
        if self.usar_pads and modo in MODOS_PAD and abs(w) < EPS and (suelo or modo == "ovni"):
            lado_actual = SUELO if gd == 1 else TECHO
            for x, wd, tipo, lado in self.n.pads:
                if lado == lado_actual and x1 < x + wd and x1 + L > x:
                    wv, suelo, ext, sube = esc(f.pad_v[tipo]), False, 0, 0
                    if tipo == "blue":
                        gd, w = -gd, H - L - w
                    elif tipo == "spider":
                        gd, w = self._teletransportar(w, gd, L, x1, H)
                        wv, suelo = 0, True
                    break

        if self.choca(x1, self.a_y(w, gd, L, H), L, H):
            return None
        r = f.orb_size
        for i, (ox, _, _) in enumerate(self.n.orbs):   # limpiar orbes ya superados
            if ox + r / 2 <= x1:
                usados &= ~(1 << i)
        return (w, wv, suelo, hold, usados, gd, L, ext, sube)

    # ---- recursion hacia atras ----
    def resolver(self):
        @lru_cache(maxsize=None)
        def viable(t, s):
            if t == self.T:
                return True
            return any((ns := self.paso(t, s, h)) is not None and viable(t + 1, ns)
                       for h in (0, 1))

        s, inputs = self.estado_inicial, []
        if not viable(0, s):
            return None
        for t in range(self.T):
            for h in (0, 1):
                ns = self.paso(t, s, h)
                if ns is not None and viable(t + 1, ns):
                    inputs.append(h)
                    s = ns
                    break
        self.estados = viable.cache_info().currsize
        return inputs

    def reproducir(self, inputs):
        """Frame de muerte, o None si la secuencia completa el nivel."""
        s = self.estado_inicial
        for t, h in enumerate(inputs):
            s = self.paso(t, s, h)
            if s is None:
                return t
        return None

    def _jugador1(self, s):
        return s

    def trayectoria(self, inputs):
        """[(x, y, gd, modo)] por frame, para graficar."""
        s, out = self.estado_inicial, []
        for t, h in enumerate(inputs):
            s = self.paso(t, s, h)
            if s is None:
                break
            p = self._jugador1(s)
            out.append((self.X[t + 1], self.a_y(p[0], p[5], p[6], self.alt(self.X[t + 1])), p[5],
                        self.modo(self.X[t + 1])))
        return out


class SimuladorDual(SimuladorModos):
    """Tramos de modo dual: dos jugadores con el mismo input; si muere uno, muere el intento.

    El estado es (jugador1, jugador2 o None). El 2o aparece al entrar al tramo, espejado
    verticalmente y con la gravedad opuesta; al salir del tramo solo sigue el primero.
    """

    def __init__(self, nivel, fisica=None, usar_pads=True, usar_orbes=True):
        super().__init__(nivel, fisica, usar_pads, usar_orbes)
        self.estado_inicial = (self.estado_inicial, None)

    def dual(self, px):
        return any(a <= px < b for a, b in self.n.duales)

    @staticmethod
    def _espejo(s):
        w, wv, suelo, prev, usados, gd, L, ext, sube = s
        return (w, wv, suelo, prev, usados, -gd, L, ext, sube)

    def paso(self, t, s, hold):
        s1, s2 = s
        en_dual = self.dual(self.X[t])
        if en_dual and s2 is None:
            s2 = self._espejo(s1)
        elif not en_dual:
            s2 = None
        n1 = super().paso(t, s1, hold)
        if n1 is None:
            return None
        if s2 is None:
            return (n1, None)
        n2 = super().paso(t, s2, hold)
        return None if n2 is None else (n1, n2)

    def _jugador1(self, s):
        return s[0]


def simulador(nivel: Nivel, **kw):
    """El simulador adecuado para el nivel (dual si tiene tramos duales)."""
    return (SimuladorDual if nivel.duales else SimuladorModos)(nivel, **kw)
