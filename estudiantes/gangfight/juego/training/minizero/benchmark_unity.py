"""Paired, frozen MiniZero ablation IN UNITY; refuses stale builds and model mismatches."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def bundle_hash(player):
    """Include managed assemblies/resources, not only Unity's launcher executable."""
    root = next((parent for parent in player.parents if parent.suffix == '.app'), player.parent)
    digest = hashlib.sha256()
    for path in sorted(root.rglob('*')):
        if not path.is_file():
            continue
        digest.update(str(path.relative_to(root)).encode('utf-8') + b'\0')
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
    return digest.hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--player', type=Path, required=True, help='Executable inside .app/Contents/MacOS, not the .app folder.')
    cli.add_argument('--model', type=Path, default=ROOT / 'Assets/GangFight/Resources/Policies/MiniZero/Seed41.txt')
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--rounds', type=int, default=40, help='Even rounds PER cell, two seats per seed.')
    cli.add_argument('--simulations', type=int, default=32)
    cli.add_argument('--seed', type=int, default=9001)
    args = cli.parse_args()
    if args.rounds < 2 or args.rounds % 2 or not 1 <= args.simulations <= 512:
        cli.error('Use even positive rounds and 1..512 simulations.')
    if not args.player.is_file() or not args.model.is_file() or args.output.exists():
        cli.error('Need an existing player/model and a NEW output directory.')
    args.output.mkdir(parents=True)
    expected_hash = hashlib.sha256(args.model.read_bytes()).hexdigest()
    player_bundle_sha256 = bundle_hash(args.player.resolve())
    source_sha256 = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in sorted((ROOT / "Assets/GangFight/Runtime/MiniZero").glob("*.cs"))}
    matrix = []
    for mode in ('minizero-random', 'minizero-policy', 'minizero'):
        for opponent in ('passive', 'random', 'chase', 'edge'):
            destination = args.output / f'{mode}-vs-{opponent}'
            subprocess.run([sys.executable, str(ROOT / 'training/evaluation/evaluate.py'),
                            '--player', str(args.player.resolve()), '--roles', f'{mode},{opponent}',
                            '--output', str(destination), '--rounds', str(args.rounds), '--seed', str(args.seed),
                            '--zero-simulations', str(args.simulations), '--fan', '0', '--timeout', '30', '--jobs', '1'], check=True)
            summary = json.loads((destination / 'summary.json').read_text())
            if not summary['minizero_decisions'] or summary['minizero_model_hashes'] != [expected_hash]:
                raise RuntimeError('Player lacks MiniZero telemetry or embeds different weights. Rebuild it; no valid matrix was produced.')
            matrix.append(summary)
    manifest = dict(domain='unity-physx-v1', model_sha256=expected_hash,
                    player_bundle_sha256=player_bundle_sha256, local_source_sha256=source_sha256,
                    rounds_per_cell=args.rounds, evaluation_seed=args.seed, simulations=args.simulations,
                    physics_hz=50, controls_hz=25, macro_hz=5, summary=matrix)
    (args.output / 'matrix.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'UNITY_MINIZERO_BENCHMARK_OK: {args.output / "matrix.json"}')


if __name__ == '__main__':
    main()
