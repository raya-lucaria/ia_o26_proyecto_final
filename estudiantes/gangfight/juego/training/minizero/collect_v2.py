"""Validate and archive the predeclared PhysX v2 warm-up and held-out evaluation."""
import argparse
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def summarize(records):
    groups = defaultdict(list)
    for row in records:
        groups[(row['variant'], row['opponent'])].append(row['metrics'])
    result = []
    for (variant, opponent), group in sorted(groups.items()):
        decisions = sum(r['decisions'] for r in group)
        result.append(dict(variant=variant, opponent=opponent, rounds=len(group),
            wins=sum(r['winner'] == 0 for r in group), losses=sum(r['winner'] == 1 for r in group),
            draws=sum(r['winner'] == -1 for r in group), timeouts=sum(r['timeout'] for r in group),
            hits=sum(r['hits'] for r in group), rounds_with_hits=sum(r['hits'] > 0 for r in group),
            idle_percent=100 * sum(r['idle'] for r in group) / max(1, decisions),
            mean_final_distance=sum(r['final_distance'] for r in group) / len(group)))
    return result


def collect(source, target):
    manifest = json.loads((source / 'run.json').read_text())
    if not manifest['complete'] or (manifest['trained'], manifest['evaluated']) != (512, 120):
        raise ValueError('Expected a completed predeclared 512/120 run')
    train, evaluation = rows(source / 'training.jsonl'), rows(source / 'evaluation.jsonl')
    if len(train) != 512 or len(evaluation) != 120:
        raise ValueError('Missing episodes')
    for label in ('v1', 'v2'):
        digest = hashlib.sha256((source / f'{label}-frozen.txt').read_bytes()).hexdigest()
        if digest != manifest[f'{label}_sha256']:
            raise ValueError(f'{label} hash mismatch')
    if [r['metrics']['seed'] for r in train] != list(range(100001, 100513)):
        raise ValueError('Unexpected training seeds')
    for i, row in enumerate(evaluation):
        if row['metrics']['seed'] != 32001 + i % 20 // 2 or row['metrics']['seat'] != i % 2:
            raise ValueError('Evaluation pairing mismatch')
    groups = summarize(evaluation)
    if len(groups) != 6 or any(g['rounds'] != 20 for g in groups):
        raise ValueError('Incomplete evaluation cells')
    target.mkdir(parents=True, exist_ok=True)
    for name in ['run.json', 'training.jsonl', 'evaluation.jsonl', 'v1-frozen.txt', 'v2-frozen.txt']:
        shutil.copy2(source / name, target / name)
    for path in source.glob('checkpoint-*.txt'):
        shutil.copy2(path, target / path.name)
    (target / 'analysis.json').write_text(json.dumps(groups, indent=2) + '\n')
    lines = ['# MiniZero v2: primera corrida en PhysX', '',
        'Calentamiento Monte Carlo actor-critic; no es todavía autojuego AlphaZero con objetivos de búsqueda.', '',
        f"512 episodios y 120 rondas de evaluación. Tiempo total: {manifest['wall_seconds']:.1f} s en {manifest['processor']}, Unity {manifest['unity_version']}.", '',
        'Cada celda contiene diez semillas nuevas, con dos posiciones por semilla. Evaluación argmax sin actualizaciones. Ventilador desactivado.', '',
        '| Red | Rival | Victorias | Derrotas | Empates | Cortes por tiempo | Impactos | Rondas con impactos | Idle |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for g in groups:
        lines.append(f"| {g['variant']} | {g['opponent']} | {g['wins']}/20 | {g['losses']} | {g['draws']} | {g['timeouts']} | {g['hits']} | {g['rounds_with_hits']} | {g['idle_percent']:.1f}% |")
    lines += ['', 'Los cortes por tiempo son un subconjunto de los empates. Los impactos no equivalen a victorias. Son diez escenarios pareados por celda, una sola semilla de entrenamiento y un solo rival de entrenamiento; no demuestran generalización ni superioridad estadística.', '',
        'Datos de entrenamiento completos, evaluación por ronda, cuatro checkpoints y pesos congelados incluidos. Los eventos crudos permanecen en `results/minizero-v2-physx-seed42/eval-*.jsonl`.', '',
        f"SHA-256 v1: `{manifest['v1_sha256']}`", '', f"SHA-256 v2: `{manifest['v2_sha256']}`", '']
    (target / 'RESULTADOS.md').write_text('\n'.join(lines))
    return groups


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('results/minizero-v2-physx-seed42'))
    parser.add_argument('--output', type=Path, default=Path('training/minizero/physx-v2-seed42'))
    args = parser.parse_args()
    print(json.dumps(collect(args.source, args.output), indent=2))
