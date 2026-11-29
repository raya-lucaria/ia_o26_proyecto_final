"""Archive mixed-opponent PhysX training, validating selection and held-out seeds."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import random
import shutil

RIVALS = ['passive', 'chase', 'edge', 'minizero-v2-policy']


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[(row['run'], row['opponent'])].append(row['metrics'])
    results = []
    for (run, opponent), records in sorted(groups.items()):
        total = lambda key: sum(r[key] for r in records)
        results.append(dict(run=run, opponent=opponent, rounds=len(records),
            wins=sum(r['winner'] == 0 for r in records), losses=sum(r['winner'] == 1 for r in records),
            draws=sum(r['winner'] == -1 for r in records), timeouts=total('timeout'),
            hits=total('hits'), own_falls=total('own_falls'), rival_falls=total('rival_falls'),
            rival_grabs=total('rival_grabs'), rival_grip_seconds=total('rival_grip_seconds'),
            grip_associated_expulsions=total('grip_associated_expulsions'), recoveries=total('recoveries')))
    return results


def selection(validation):
    """Score wins=1, draws=.5; ties prefer earliest checkpoint, then lowest run."""
    groups = defaultdict(list)
    for row in validation:
        groups[(row['run'], row['checkpoint'])].append(row['metrics'])
    selected, scores = [], []
    for run in range(3):
        candidates = [(sum(1 if r['winner'] == 0 else .5 if r['winner'] == -1 else 0 for r in records) / len(records), checkpoint)
                      for (candidate, checkpoint), records in groups.items() if candidate == run]
        if not candidates:
            raise ValueError('Missing validation run')
        score, checkpoint = max(candidates, key=lambda pair: (pair[0], -pair[1]))
        selected.append(checkpoint)
        scores.append(score)
    return selected, scores, max(range(3), key=lambda run: (scores[run], -run))


def paired_score_interval(rows, selected):
    """Bootstrap paired seed clusters (both seats and all four rivals together)."""
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        r = row['metrics']
        score = 1 if r['winner'] == 0 else .5 if r['winner'] == -1 else 0
        if row['run'] in (-1, selected):
            groups[r['seed']][row['run']].append(score)
    diffs = []
    for pair in groups.values():
        if len(pair[-1]) != 8 or len(pair[selected]) != 8:
            raise ValueError('Incomplete paired seed cluster')
        diffs.append((sum(pair[selected]) - sum(pair[-1])) / 8)
    rng = random.Random(71)
    samples = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(5000))
    return dict(delta_score=sum(diffs) / len(diffs), bootstrap_95=[samples[125], samples[4874]], seed_clusters=len(diffs))


def collect(source, target):
    m = json.loads((source / 'run.json').read_text())
    training, validation, evaluation = [read_rows(source / (phase + '.jsonl')) for phase in ('training', 'validation', 'evaluation')]
    if not m['complete'] or (len(training), len(validation), len(evaluation)) != (2304, 288, 640):
        raise ValueError('Run incomplete')
    checkpoints, scores, chosen = selection(validation)
    if (checkpoints, scores, chosen) != (m['selected_checkpoints'], m['validation_scores'], m['selected_run']):
        raise ValueError('Manifest selection differs from validation-only selection')
    train_seeds = {r['metrics']['seed'] for r in training}
    val_seeds = {r['metrics']['seed'] for r in validation}
    test_seeds = {r['metrics']['seed'] for r in evaluation}
    if train_seeds & val_seeds or train_seeds & test_seeds or val_seeds & test_seeds:
        raise ValueError('Seed leakage')
    for i, row in enumerate(training):
        run, episode = divmod(i, 768)
        if (row['run'], row['metrics']['seed'], row['metrics']['seat'], row['opponent']) != (
                run, 200000 + m['seeds'][run] * 1000 + episode, episode % 2, RIVALS[episode // 2 % 4]):
            raise ValueError('Unexpected training schedule')
    for i, row in enumerate(validation):
        run, offset = divmod(i, 96)
        checkpoint, round_index = divmod(offset, 32)
        if (row['run'], row['checkpoint'], row['metrics']['seed'], row['metrics']['seat'], row['opponent']) != (
                run, (checkpoint + 1) * 256, 42001 + round_index % 8 // 2, round_index % 2, RIVALS[round_index // 8]):
            raise ValueError('Unexpected validation schedule')
    for i, row in enumerate(evaluation):
        if (row['run'], row['metrics']['seed'], row['metrics']['seat'], row['opponent']) != (
                i // 160 - 1, 52001 + i % 40 // 2, i % 2, RIVALS[i % 160 // 40]):
            raise ValueError('Unexpected final pairing')
    for i, row in enumerate(evaluation):
        log = source / f'eval-{i:03d}.jsonl'
        events = read_rows(log)
        measured = dict(
            own_falls=sum(e.get('type') == 'elimination' and e.get('slot') == 0 for e in events),
            rival_falls=sum(e.get('type') == 'elimination' and e.get('slot') == 1 for e in events),
            rival_grabs=sum(e.get('type') in ('grab_left', 'grab_right') and e.get('slot') == 0 and e.get('other') == 1 for e in events),
            hits=sum(e.get('type', '').endswith('_hit') and e.get('slot') == 0 for e in events))
        if any(row['metrics'][key] != value for key, value in measured.items()):
            raise ValueError('Metrics differ from raw physics events')
    for version in ('v2', 'v3'):
        if hashlib.sha256((source / (version + '-frozen.txt')).read_bytes()).hexdigest() != m[version + '_sha256']:
            raise ValueError('Frozen weights hash mismatch')
    if (source / 'v3-frozen.txt').read_bytes() != (source / f'run-{chosen}-selected.txt').read_bytes():
        raise ValueError('Published model differs from validation selection')
    analysis = dict(groups=summarize(evaluation), selected_run=chosen, selected_checkpoints=checkpoints,
                    validation_scores=scores, paired_score=paired_score_interval(evaluation, chosen))
    target.mkdir(parents=True, exist_ok=True)
    for path in source.iterdir():
        if path.name in ('run.json', 'training.jsonl', 'validation.jsonl', 'evaluation.jsonl') or path.suffix == '.txt':
            shutil.copy2(path, target / path.name)
    shutil.copy2(Path(__file__).with_name('v3-protocol.json'), target / 'protocol.json')
    (target / 'analysis.json').write_text(json.dumps(analysis, indent=2) + '\n')
    lines = ['# MiniZero v3: rivales variados', '',
        f"Tres continuaciones de v2 (semillas {m['seeds']}), 768 episodios cada una, 288 rondas de validación y 640 finales. Tiempo del trabajo: {m['wall_seconds']:.1f} s.", '',
        f"La validación eligió la corrida {chosen} (semilla {m['seeds'][chosen]}), checkpoint {checkpoints[chosen]}. No se usó la prueba final para elegirla.", '',
        '| Red | Rival | Victorias | Derrotas | Empates | Caídas propias | Agarres al rival | Segundos sujetándolo | Expulsiones tras agarre |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for g in analysis['groups']:
        if g['run'] not in (-1, chosen):
            continue
        label = 'v2' if g['run'] == -1 else 'v3 seleccionada'
        lines.append(f"| {label} | {g['opponent']} | {g['wins']}/40 | {g['losses']} | {g['draws']} | {g['own_falls']} | {g['rival_grabs']} | {g['rival_grip_seconds']:.1f} | {g['grip_associated_expulsions']} |")
    lines += ['', '## Variación entre corridas', '',
        '| Variante | Victorias / 160 | Derrotas | Empates | Caídas propias |',
        '|---|---:|---:|---:|---:|']
    for run in [-1, 0, 1, 2]:
        groups = [g for g in analysis['groups'] if g['run'] == run]
        label = 'v2' if run == -1 else f"corrida {run}, seed {m['seeds'][run]}" + (' (seleccionada)' if run == chosen else '')
        lines.append('| ' + label + ' | ' + ' | '.join(str(sum(g[k] for g in groups)) for k in ('wins', 'losses', 'draws', 'own_falls')) + ' |')
    lines += ['', 'La selección permanece fijada por validación aunque otra corrida consiga más victorias finales. No se cambia el modelo publicado tras mirar la prueba.']
    p = analysis['paired_score']
    lines += ['', f"Diferencia de puntuación (victoria 1, empate 0.5): {p['delta_score']:+.3f}; intervalo bootstrap pareado por semilla del 95%: [{p['bootstrap_95'][0]:+.3f}, {p['bootstrap_95'][1]:+.3f}], {p['seed_clusters']} grupos. Describe incertidumbre en estas semillas, no variación entre entrenamientos.", '',
        'Una expulsión tras agarre significa que el rival cayó mientras estaba sujeto o hasta dos segundos después del último agarre propio. Es asociación temporal, no prueba causal. Los agarres cuentan manos y adquisiciones; pueden repetirse en una ronda. Las caídas propias incluyen las provocadas por el adversario.', '',
        'Todas las variantes usan el mismo arnés, rivales congelados, paso 0.02 s, límite 30 s, ventilador 0, 20 semillas nuevas y dos asientos por rival. Se conserva el resultado de las tres corridas en `analysis.json`. No son tres inicializaciones nuevas: comparten los pesos iniciales v2, con exploración y escenarios de entrenamiento distintos.', '',
        'El método sigue siendo actor-critic sin MCTS. El rival histórico v2 está congelado: no equivale a autojuego con una liga que se actualiza. Rivales vistos en entrenamiento y semillas finales nuevas: mide transferencia entre escenarios, no entre familias de adversarios.', '',
        'Semillas finales consumidas: 52001–52020. No reutilizarlas para elegir futuras versiones. Eventos crudos en `results/minizero-v3-mixed/eval-*.jsonl`.', '']
    (target / 'RESULTADOS.md').write_text('\n'.join(lines))
    return analysis


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('results/minizero-v3-mixed'))
    parser.add_argument('--output', type=Path, default=Path('training/minizero/physx-v3-mixed'))
    args = parser.parse_args()
    print(json.dumps(collect(args.source, args.output), indent=2))
