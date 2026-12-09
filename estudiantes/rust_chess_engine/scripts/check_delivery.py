"""Checks this repo against the course's delivery rules, as if it were already moved.

    python3 scripts/check_delivery.py <team_folder>             # as the proposal
    python3 scripts/check_delivery.py <team_folder> --entrega   # as the final delivery
    python3 scripts/check_delivery.py <team_folder> --entrega --docker

It clones the delivery repo into a temporary folder, copies every file git would commit here into
estudiantes/<team_folder>/, and runs the course's own checker (herramientas/revisar.py) on it.
--entrega checks with estado = "entrega" (and demo = "no aplica" if demo is empty), without changing
this repo. --docker also builds the Docker image there, like the delivery PR's check does.
Standard library only; needs git and network access (and Docker for --docker).
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DELIVERY_REPO = "https://github.com/raya-lucaria/ia_o26_proyecto_final.git"


def run(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("team", help="the folder name in estudiantes/ (3-30 chars: a-z, 0-9, _)")
    ap.add_argument("--entrega", action="store_true", help="check as the final delivery")
    ap.add_argument("--docker", action="store_true", help="also build the Docker image")
    ap.add_argument("--autor", help="GitHub login opening the PR (default: the first one in equipo)")
    args = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)  # keep our lines in order with the tools' output

    repo = Path(run("git", "rev-parse", "--show-toplevel").strip())
    files = [f for f in run("git", "ls-files", "-z", "-c", "-o", "--exclude-standard", cwd=repo).split("\0") if f]

    with tempfile.TemporaryDirectory(prefix="delivery-") as tmp:
        clone = Path(tmp) / "delivery"
        print(f"Cloning {DELIVERY_REPO} ...")
        run("git", "clone", "-q", "--depth", "1", DELIVERY_REPO, str(clone))
        folder = clone / "estudiantes" / args.team
        for f in files:
            src = repo / f
            if src.is_file():
                (folder / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, folder / f)
        print(f"Copied {len(files)} files into estudiantes/{args.team}/\n")

        if args.entrega:
            toml = folder / "proyecto.toml"
            text = re.sub(r'(?m)^estado\s*=\s*"[^"]*"', 'estado = "entrega"', toml.read_text(encoding="utf-8"))
            text = re.sub(r'(?m)^demo\s*=\s*""', 'demo = "no aplica"', text)
            toml.write_text(text, encoding="utf-8")

        # Commit the folder and run the checker the way the PR check does: it also checks that only
        # this folder changes and that the PR's author is in `equipo`.
        equipo = re.search(r'(?m)^equipo\s*=\s*\[\s*"([^"]+)"', (folder / "proyecto.toml").read_text(encoding="utf-8"))
        autor = args.autor or (equipo.group(1) if equipo else "unknown")
        base = run("git", "rev-parse", "HEAD", cwd=clone).strip()
        run("git", "add", "-A", cwd=clone)
        run("git", "-c", "user.name=check", "-c", "user.email=check@example.invalid", "commit", "-q", "-m", "check", cwd=clone)
        ok = subprocess.run(
            [sys.executable, "herramientas/revisar.py", "--pr", "--base", base, "--head", "HEAD", "--autor", autor],
            cwd=clone,
        ).returncode == 0

        if args.docker:
            print("Building the Docker image ...")
            built = subprocess.run(["docker", "compose", "build"], cwd=folder).returncode == 0
            print("✅ The Docker image builds." if built else "❌ The Docker image does not build.")
            ok = ok and built
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
