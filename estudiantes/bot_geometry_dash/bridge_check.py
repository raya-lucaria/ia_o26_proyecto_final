"""bridge_check.py - Smoke test and telemetry logger for the Geometry Dash Geode bridge.

Run on Windows while Geometry Dash is inside a level with the gd_rl_bridge Geode mod loaded:
    python bridge_check.py --steps 300 --pattern pulse --log datos/trace.jsonl
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from gd_bridge import GDBridgeClient, encode_observation


def choose_hold(pattern: str, step: int) -> int:
    if pattern == "hold":
        return 1
    if pattern == "pulse":
        return 1 if (step % 30) < 4 else 0
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description="Verify live connection to GD Geode RL bridge.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--pattern", choices=("idle", "hold", "pulse"), default="idle")
    ap.add_argument("--log", type=Path, default=None, help="Optional JSONL path to save telemetry")
    args = ap.parse_args()

    log_file = None
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        log_file = args.log.open("w", encoding="utf-8")

    print(f"Connecting to GD RL Bridge at {args.host}:{args.port} ...")
    t0 = time.perf_counter()
    deaths = 0
    wins = 0

    try:
        with GDBridgeClient(host=args.host, port=args.port, timeout=10.0) as client:
            print("Connected! Waiting for frames inside PlayLayer...")
            for i in range(args.steps):
                state = client.recv_state()
                obs = encode_observation(state)
                if log_file is not None:
                    log_file.write(json.dumps(state) + "\n")

                if state.get("dead"):
                    deaths += 1
                if state.get("won"):
                    wins += 1

                if i % 30 == 0 or state.get("dead") or state.get("won"):
                    print(
                        f"[{i:4d}] x={state.get('x', 0):7.1f} y={state.get('y', 0):6.1f} "
                        f"vy={state.get('vy', 0):6.2f} mode={state.get('mode', '?'):6s} "
                        f"objs={len(state.get('objects', [])):2d} obs_dim={len(obs)} "
                        f"pct={state.get('percent', 0):5.1f}% dead={state.get('dead')}"
                    )

                if state.get("dead") or state.get("won"):
                    continue

                client.send_action(choose_hold(args.pattern, i), reset=False)
    finally:
        if log_file is not None:
            log_file.close()

    elapsed = max(time.perf_counter() - t0, 1e-6)
    print(
        f"Done: {args.steps} frames in {elapsed:.2f}s ({args.steps / elapsed:.1f} steps/s), "
        f"deaths={deaths}, wins={wins}"
    )


if __name__ == "__main__":
    main()
