"""gd_bridge.py - TCP client and shared state->observation encoder for Geometry Dash.

Talks to the Geode C++ mod (geode_bridge) over localhost TCP using newline-delimited JSON,
and encodes both real-GD frames and SimuladorModos frames into the exact same 280-dim vector.
"""
from __future__ import annotations

import json
import socket
from typing import Any

MODES = ("cubo", "nave", "bola", "ovni", "onda", "robot", "arana", "swing")
MODE_INDEX = {m: i for i, m in enumerate(MODES)}

KIND_NONE = 0
KIND_SOLID = 1
KIND_HAZARD = 2
KIND_SLOPE = 3
KIND_ORB = 4
KIND_PAD = 5
KIND_PORTAL = 6
NUM_KINDS = 6  # one-hot indices 1..6

MAX_LOOKAHEAD_OBJECTS = 24
PLAYER_FEAT_DIM = 16
OBJ_FEAT_DIM = 11  # dx, dy, w, h, 6-dim kind one-hot, subtype_norm
OBS_DIM = PLAYER_FEAT_DIM + MAX_LOOKAHEAD_OBJECTS * OBJ_FEAT_DIM  # 280


def encode_observation(state: dict[str, Any]) -> list[float]:
    """Encode a bridge/sim state dictionary into a fixed-length float vector of size OBS_DIM."""
    mode = str(state.get("mode", "cubo"))
    mode_idx = MODE_INDEX.get(mode, 0)

    player_feats = [
        float(state.get("y", 0.0)) / 300.0,
        float(state.get("vy", 0.0)) / 20.0,
        1.0 if state.get("on_ground", False) else 0.0,
        1.0 if state.get("upside_down", False) else 0.0,
        1.0 if state.get("mini", False) else 0.0,
        float(state.get("speed", 1.0)) / 15.0,
        1.0 if state.get("dual", False) else 0.0,
        1.0 if state.get("prev_hold", False) else 0.0,
    ]
    mode_one_hot = [1.0 if i == mode_idx else 0.0 for i in range(len(MODES))]
    obs = player_feats + mode_one_hot

    objects = state.get("objects") or []
    for i in range(MAX_LOOKAHEAD_OBJECTS):
        if i < len(objects):
            dx, dy, w, h, kind, subtype = objects[i]
            k_int = int(kind)
            kind_oh = [1.0 if (k_int == k) else 0.0 for k in range(1, NUM_KINDS + 1)]
            obs.extend([
                float(dx) / 600.0,
                float(dy) / 300.0,
                float(w) / 100.0,
                float(h) / 100.0,
                *kind_oh,
                float(subtype) / 50.0,
            ])
        else:
            obs.extend([0.0] * OBJ_FEAT_DIM)

    return obs


class GDBridgeClient:
    """Synchronous newline-delimited JSON TCP client for the Geode RL Bridge mod."""

    def __init__(self, host: str = "127.0.0.1", port: int = 5555, timeout: float = 5.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock: socket.socket | None = None
        self._buffer = ""

    def connect(self) -> None:
        if self._sock is not None:
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.connect((self.host, self.port))
        self._sock = sock
        self._buffer = ""

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None
                self._buffer = ""

    def __enter__(self) -> GDBridgeClient:
        self.connect()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def recv_state(self) -> dict[str, Any]:
        if self._sock is None:
            raise RuntimeError("GDBridgeClient is not connected")
        while "\n" not in self._buffer:
            chunk = self._sock.recv(8192)
            if not chunk:
                self.close()
                raise ConnectionError("Geometry Dash bridge closed the connection")
            self._buffer += chunk.decode("utf-8")
        line, self._buffer = self._buffer.split("\n", 1)
        return json.loads(line)

    def send_action(self, hold: int | bool, reset: bool = False) -> None:
        if self._sock is None:
            raise RuntimeError("GDBridgeClient is not connected")
        cmd = {"hold": 1 if hold else 0, "reset": 1 if reset else 0}
        payload = (json.dumps(cmd, separators=(",", ":")) + "\n").encode("utf-8")
        self._sock.sendall(payload)
