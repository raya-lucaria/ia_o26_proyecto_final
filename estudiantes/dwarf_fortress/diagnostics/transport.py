"""Read-only DFHack transport for the installed 53.17 proof of concept.

DF_ROOT must name the installation; no installation path is stored here.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess

BEGIN = "DF_AI_JSON_BEGIN"
END = "DF_AI_JSON_END"


def executable(root):
    root = Path(root).resolve()
    candidates = (root / "hack" / "dfhack-run.exe", root / "hack" / "dfhack-run",
                  root / "dfhack-run")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"DFHack client not found under {root}")


def parse_output(stdout, stderr="", returncode=0):
    combined = stdout + "\n" + stderr
    if returncode or "stack traceback:" in combined or "(lua command):" in combined:
        raise RuntimeError(f"DFHack failed (exit {returncode}): {combined.strip()}")
    start = stdout.find(BEGIN)
    finish = stdout.find(END, start + len(BEGIN)) if start >= 0 else -1
    if start < 0 or finish < 0:
        raise ValueError(f"missing JSON markers: {stdout!r}")
    payload = stdout[start + len(BEGIN):finish].strip()
    result, offset = json.JSONDecoder().raw_decode(payload)
    if payload[offset:].strip() or not isinstance(result, dict):
        raise ValueError("expected exactly one JSON object")
    required = {"world": bool, "map": bool, "fort": bool, "paused": bool,
                "citizens": int, "year": int, "year_tick": int,
                "frame": int, "orders": int}

    if any(type(result.get(k)) is not t for k, t in required.items()):
        raise ValueError("snapshot schema mismatch")

    if (result["citizens"] < 0
            or result["frame"] < 0
            or result["orders"] < 0):
        raise ValueError("negative snapshot count")

    return result



def read_snapshot(root, timeout=15):
    if timeout <= 0 or timeout > 60:
        raise ValueError("timeout must be within (0, 60] seconds")
    code = ("local s={world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded(),"
            "fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState(),"
            "year=df.global.cur_year,year_tick=df.global.cur_year_tick,"
            "frame=df.global.world.frame_counter,citizens=#dfhack.units.getCitizens(),"
            "orders=#df.global.world.manager_orders.all};"
            f"print[[{BEGIN}]];print(require[[json]].encode(s));print[[{END}]]")
    run = subprocess.run([str(executable(root)), "lua", code], cwd=root,
                         capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=timeout, check=False)
    return parse_output(run.stdout, run.stderr, run.returncode)


def require_mutation_prerequisites(state, disposable_save_authorized=False):
    if not all(state[k] for k in ("world", "map", "fort", "paused")):
        raise RuntimeError("mutation requires loaded, paused Fortress Mode")
    if not disposable_save_authorized:
        raise RuntimeError("mutation requires an authorized disposable save copy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--df-root", default=os.environ.get("DF_ROOT"))
    args = parser.parse_args()
    if not args.df_root:
        parser.error("set DF_ROOT or pass --df-root")
    print(json.dumps(read_snapshot(Path(args.df_root)), indent=2))
