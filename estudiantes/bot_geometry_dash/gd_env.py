"""gd_env.py - Unified RL environments for Geometry Dash (Simulator and Real-Game Bridge).

Both GDSimEnv (SimuladorModos) and GDRealEnv (Geode TCP bridge) expose the exact same
Gymnasium API, 280-dim observation vector, and binary action space (0=release, 1=hold).
"""
from __future__ import annotations

import random
from typing import Any

from gd_bridge import (
    GDBridgeClient,
    KIND_HAZARD,
    KIND_ORB,
    KIND_PAD,
    KIND_PORTAL,
    KIND_SLOPE,
    KIND_SOLID,
    MAX_LOOKAHEAD_OBJECTS,
    OBS_DIM,
    encode_observation,
)
from gd_modos import (
    Nivel,
    SUELO,
    SimuladorDual,
    SimuladorModos,
    TECHO,
    _desempacar,
    _mov,
    _rango,
    simulador,
)

try:
    import gymnasium as gym
    import numpy as np
    from gymnasium import spaces

    _HAS_GYM = True
except ImportError:  # pragma: no cover - allows pure-stdlib unit tests
    gym = None  # type: ignore[assignment]
    np = None  # type: ignore[assignment]
    spaces = None  # type: ignore[assignment]
    _HAS_GYM = False

_BaseEnv = gym.Env if _HAS_GYM else object

_ORB_SUBTYPE = {
    "yellow": 11, "pink": 12, "blue": 13, "green": 29, "black": 32,
    "red": 35, "dash": 37, "dash_up": 38, "dash_down": 38, "spider": 43,
}
_PAD_SUBTYPE = {"yellow": 8, "pink": 9, "blue": 10, "red": 34, "spider": 44}
_MODE_SUBTYPE = {
    "nave": 5, "cubo": 6, "bola": 16, "ovni": 19, "onda": 26, "robot": 27, "arana": 33,
}


def _to_obs_array(vec: list[float]) -> Any:
    if np is not None:
        return np.asarray(vec, dtype=np.float32)
    return vec


def extract_sim_state(
    sim: SimuladorModos,
    t: int,
    s: Any,
    prev_hold: int,
    dead: bool = False,
    won: bool = False,
    lookahead: float = 600.0,
    max_objects: int = MAX_LOOKAHEAD_OBJECTS,
) -> dict[str, Any]:
    """Build a bridge-compatible state dict from a SimuladorModos / SimuladorDual step."""
    p = sim._jugador1(s)
    w, wv, suelo, _prev, _usados, gd, L, _ext, _sube = p
    px = sim.X[min(t, len(sim.X) - 1)]
    H = sim.alt(px)
    py = float(sim.a_y(w, gd, L, H))
    vy = float(wv if gd == 1 else -wv)
    modo = sim.modo(px)
    mini = sim.mini(px)
    dual = isinstance(sim, SimuladorDual) and sim.dual(px)
    speed = [spd for x0, spd in sim.n.speed_segments if x0 <= px][-1]

    nearby: list[tuple[float, float, float, float, int, int]] = []

    def _add(ox: float, oy_center: float, ow: float, oh: float, kind: int, subtype: int) -> None:
        dx = ox - px
        if -60.0 <= dx <= lookahead:
            nearby.append((dx, oy_center - py, ow, oh, kind, subtype))

    for obj in sim.n.spikes:
        x, wd, h, lado, kf = _desempacar(obj, 4)
        dx_m, dy_m = _mov(kf, px)
        by, bh = _rango(lado, h, H)
        _add(x + dx_m, by + dy_m + bh / 2.0, wd, bh, KIND_HAZARD, 2)

    for obj in sim.n.blocks:
        x, wd, h, lado, kf = _desempacar(obj, 4)
        dx_m, dy_m = _mov(kf, px)
        by, bh = _rango(lado, h, H)
        _add(x + dx_m, by + dy_m + bh / 2.0, wd, bh, KIND_SOLID, 0)

    for obj in sim.n.sierras:
        cx, cy, r, kf = _desempacar(obj, 3)
        dx_m, dy_m = _mov(kf, px)
        _add(cx + dx_m, cy + dy_m, 2 * r, 2 * r, KIND_HAZARD, 47)

    for x, wd, h0, h1, lado in sim.n.rampas:
        h_mid = (h0 + h1) / 2.0
        by = 0.0 if lado == SUELO else H - h_mid
        _add(x, by + h_mid / 2.0, wd, abs(h1 - h0) + 10.0, KIND_SLOPE, 25)

    for ox, oy, tipo in sim.n.orbs:
        _add(ox, oy, sim.f.orb_size, sim.f.orb_size, KIND_ORB, _ORB_SUBTYPE.get(tipo, 11))

    for x, wd, tipo, lado in sim.n.pads:
        by = 0.0 if lado == SUELO else H - 10.0
        _add(x, by + 5.0, wd, 10.0, KIND_PAD, _PAD_SUBTYPE.get(tipo, 8))

    for xm, nombre in sim.n.modos:
        _add(xm, H / 2.0, 30.0, H, KIND_PORTAL, _MODE_SUBTYPE.get(nombre, 6))
    for xg, ng in sim.n.gravedad:
        _add(xg, H / 2.0, 30.0, H, KIND_PORTAL, 3 if ng == -1 else 4)
    for xt, tam in sim.n.tamanos:
        _add(xt, H / 2.0, 30.0, H, KIND_PORTAL, 18 if tam == "mini" else 17)
    for xs, _spd in sim.n.speed_segments:
        if xs > 0:
            _add(xs, H / 2.0, 30.0, H, KIND_PORTAL, 20)
    for xtp, ytp in sim.n.teletransportes:
        _add(xtp, ytp, 30.0, 60.0, KIND_PORTAL, 28)

    nearby.sort(key=lambda item: item[0])
    if len(nearby) > max_objects:
        nearby = nearby[:max_objects]

    end_x = max(float(sim.n.end_x), 1.0)
    return {
        "x": float(px),
        "y": py,
        "vy": vy,
        "on_ground": bool(suelo),
        "upside_down": gd == -1,
        "mini": bool(mini),
        "speed": float(speed),
        "mode": modo,
        "dual": bool(dual),
        "prev_hold": bool(prev_hold),
        "percent": min(100.0, 100.0 * float(px) / end_x),
        "level_length": end_x,
        "dead": bool(dead),
        "won": bool(won),
        "step": int(t),
        "objects": [list(o) for o in nearby],
    }


def generar_nivel_aleatorio(
    seed: int | None = None,
    longitud: float = 2400.0,
    modos_permitidos: tuple[str, ...] = ("cubo", "nave", "bola", "ovni", "onda", "robot", "arana"),
) -> Nivel:
    """Generate a randomized playable multi-mode level for RL/imitation generalization."""
    rng = random.Random(seed)
    spikes: list[tuple[Any, ...]] = []
    blocks: list[tuple[Any, ...]] = []
    orbs: list[tuple[Any, ...]] = []
    pads: list[tuple[Any, ...]] = []
    modos: list[tuple[float, str]] = [(0, rng.choice(modos_permitidos))]
    speed_segments: list[tuple[float, int]] = [(0, rng.choice((6, 8, 10)))]

    cursor = 320.0
    cur_mode = modos[0][1]
    while cursor < longitud - 240.0:
        if rng.random() < 0.25:
            cur_mode = rng.choice(modos_permitidos)
            modos.append((cursor, cur_mode))
            cursor += 120.0
            continue

        if cur_mode in ("nave", "onda", "ovni"):
            lado = rng.choice((SUELO, TECHO))
            h = rng.randint(50, 110)
            w = rng.randint(90, 180)
            blocks.append((cursor, w, h, lado))
            cursor += w + rng.randint(150, 230)
        elif cur_mode in ("bola", "arana"):
            lado = rng.choice((SUELO, TECHO))
            spikes.append((cursor, 30, 30, lado))
            cursor += rng.randint(200, 300)
        else:  # cubo / robot
            r = rng.random()
            if r < 0.45:
                count = rng.choice((1, 2))
                for i in range(count):
                    spikes.append((cursor + 30 * i, 30, 30, SUELO))
                cursor += 30 * count + rng.randint(180, 260)
            elif r < 0.75:
                w = rng.randint(90, 160)
                h = rng.randint(25, 40)
                blocks.append((cursor, w, h, SUELO))
                cursor += w + rng.randint(160, 240)
            else:
                spikes.append((cursor, 30, 30, SUELO))
                spikes.append((cursor + 30, 30, 30, SUELO))
                orbs.append((cursor + 15, 55, rng.choice(("yellow", "pink"))))
                cursor += rng.randint(240, 320)

    return Nivel(
        spikes=spikes,
        blocks=blocks,
        orbs=orbs,
        pads=pads,
        modos=modos,
        speed_segments=speed_segments,
        end_x=longitud,
    )


class GDSimEnv(_BaseEnv):
    """Gymnasium environment backed by SimuladorModos for fast pre-training and testing."""

    metadata = {"render_modes": []}

    def __init__(
        self,
        nivel: Nivel | None = None,
        procedural: bool = True,
        longitud: float = 2400.0,
        seed: int | None = None,
    ):
        if _HAS_GYM:
            super().__init__()
            self.observation_space = spaces.Box(
                low=-10.0, high=10.0, shape=(OBS_DIM,), dtype=np.float32
            )
            self.action_space = spaces.Discrete(2)

        self.fixed_nivel = nivel
        self.procedural = procedural if nivel is None else False
        self.longitud = longitud
        self._rng = random.Random(seed)
        self.sim: SimuladorModos | None = None
        self.t = 0
        self.state: Any = None
        self.prev_hold = 0
        self.last_state_dict: dict[str, Any] = {}

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[Any, dict[str, Any]]:
        if seed is not None:
            self._rng.seed(seed)
        nivel = self.fixed_nivel
        if nivel is None or self.procedural:
            nivel = generar_nivel_aleatorio(seed=self._rng.randint(0, 10**9), longitud=self.longitud)
        self.sim = simulador(nivel)
        self.t = 0
        self.state = self.sim.estado_inicial
        self.prev_hold = 0
        self.last_state_dict = extract_sim_state(self.sim, 0, self.state, self.prev_hold)
        return _to_obs_array(encode_observation(self.last_state_dict)), {
            "percent": self.last_state_dict["percent"],
            "x": self.last_state_dict["x"],
        }

    def step(self, action: int) -> tuple[Any, float, bool, bool, dict[str, Any]]:
        assert self.sim is not None, "Call reset() before step()"
        hold = 1 if int(action) else 0
        prev_x = self.sim.X[self.t]
        ns = self.sim.paso(self.t, self.state, hold)

        if ns is None:
            dead_dict = extract_sim_state(
                self.sim, self.t, self.state, hold, dead=True, won=False
            )
            self.last_state_dict = dead_dict
            return (
                _to_obs_array(encode_observation(dead_dict)),
                -20.0,
                True,
                False,
                {"dead": True, "won": False, "percent": dead_dict["percent"], "x": prev_x},
            )

        self.t += 1
        self.state = ns
        self.prev_hold = hold
        won = self.t >= self.sim.T
        cur_x = self.sim.X[self.t]
        dx = max(0.0, cur_x - prev_x)
        reward = 0.1 + dx / 30.0 + (50.0 if won else 0.0)

        state_dict = extract_sim_state(self.sim, self.t, self.state, hold, dead=False, won=won)
        self.last_state_dict = state_dict
        return (
            _to_obs_array(encode_observation(state_dict)),
            float(reward),
            bool(won),
            False,
            {"dead": False, "won": won, "percent": state_dict["percent"], "x": cur_x},
        )


class GDRealEnv(_BaseEnv):
    """Gymnasium environment talking to live Geometry Dash via the Geode TCP bridge."""

    metadata = {"render_modes": []}

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 5555,
        timeout: float = 5.0,
        max_episode_steps: int = 30000,
    ):
        if _HAS_GYM:
            super().__init__()
            self.observation_space = spaces.Box(
                low=-10.0, high=10.0, shape=(OBS_DIM,), dtype=np.float32
            )
            self.action_space = spaces.Discrete(2)

        from gd_session import StrictSession
        self.session = StrictSession(host=host, port=port, timeout=timeout)
        self.max_episode_steps = max_episode_steps
        self._connected = False
        self._steps = 0
        self._prev_x = 0.0
        self.last_state_dict: dict[str, Any] = {}

    def _ensure_connected(self) -> None:
        if not self._connected:
            self.session.connect()
            self._connected = True

    def close(self) -> None:
        self.session.close()
        self._connected = False

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[Any, dict[str, Any]]:
        self._ensure_connected()
        state = self.session.reset()

        self._steps = 0
        self._prev_x = float(state.get("x", 0.0))
        self.last_state_dict = state
        return _to_obs_array(encode_observation(state)), {
            "percent": float(state.get("percent", 0.0)),
            "x": self._prev_x,
        }

    def step(self, action: int) -> tuple[Any, float, bool, bool, dict[str, Any]]:
        self._ensure_connected()
        hold = 1 if int(action) else 0
        state = self.session.step(hold)
        self._steps += 1

        dead = bool(state.get("dead", False))
        won = bool(state.get("won", False))
        cur_x = float(state.get("x", self._prev_x))
        dx = max(0.0, cur_x - self._prev_x)
        self._prev_x = cur_x

        if dead:
            reward = -20.0
        else:
            reward = 0.1 + dx / 30.0 + (50.0 if won else 0.0)

        terminated = dead or won
        truncated = (not terminated) and (self._steps >= self.max_episode_steps)
        self.last_state_dict = state
        return (
            _to_obs_array(encode_observation(state)),
            float(reward),
            terminated,
            truncated,
            {
                "dead": dead,
                "won": won,
                "percent": float(state.get("percent", 0.0)),
                "x": cur_x,
            },
        )
