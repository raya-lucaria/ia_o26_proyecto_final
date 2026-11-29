"""Validate and archive the offline planning pilot, including rejected runs."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import shutil


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def summarize(records):
    groups = defaultdict(list)
    for row in records:
        groups[row['phase'], row['model'], row['mode'], row['opponent']].append(row['metrics'])
    result = []
    for key, values in sorted(groups.items()):
        decisions = sum(v['decisions'] for v in values)
        result.append(dict(phase=key[0], model=key[1], mode=key[2], opponent=key[3], rounds=len(values),
            wins=sum(v['winner'] == 0 for v in values), losses=sum(v['winner'] == 1 for v in values),
            draws=sum(v['winner'] == -1 for v in values), gate_failures=sum(v['gate_failures'] for v in values),
            budget_fallbacks=sum(v['budget_fallbacks'] for v in values),
            oracle_evaluations=sum(v['oracle_evaluations'] for v in values),
            selection_ms_per_decision=sum(v['selection_ms'] for v in values) / max(1, decisions),
            max_selection_ms=max(v['max_selection_ms'] for v in values),
            max_replay_position_error=max(v['replay_max_position_error'] for v in values),
            replay_retries=sum(v.get('replay_retries', 0) for v in values),
            max_accepted_position_error=max(v.get('max_accepted_position_error', 0) for v in values)))
    return result


def validate_targets(targets):
    for sample in targets:
        if len(sample['features']) != 24 or len(sample['policy']) != 16:
            raise ValueError('Target contract mismatch')
        if sample['result'] not in [-1, 0, 1] or any(not math.isfinite(x) or abs(x) > 1.00001 for x in sample['features']):
            raise ValueError('Invalid outcome or features')
        p = sample['policy']
        if any(not math.isfinite(x) or x < 0 for x in p) or abs(sum(p) - 1) > .0001:
            raise ValueError('Invalid search target policy')


def collect(source, output, allow_partial=False):
    m = json.loads((source / 'run.json').read_text())
    if not m['complete'] and not allow_partial:
        raise ValueError('Incomplete pilot')
    records = rows(source / 'rounds.jsonl')
    if len([r for r in records if r['phase'] == 'benchmark']) != m['benchmark_completed']:
        raise ValueError('Missing benchmark rounds')
    targets = rows(source / 'search-targets.jsonl')
    validate_targets(targets)
    if len(targets) != m['training_examples']:
        raise ValueError('Missing search targets')
    accepted = [r for r in records if r['phase'] == 'selfplay' and r['metrics']['gate_failures'] == 0 and r['metrics']['budget_fallbacks'] == 0]
    if len(targets) != 2 * sum(r['metrics']['decisions'] for r in accepted):
        raise ValueError('Training examples do not match accepted self-play decisions')
    offset = 0
    for episode in accepted:
        z = 1 if episode['metrics']['winner'] == 0 else -1 if episode['metrics']['winner'] == 1 else 0
        for i in range(2 * episode['metrics']['decisions']):
            if targets[offset + i]['result'] != (z if i % 2 == 0 else -z):
                raise ValueError('Value target differs from actual terminal outcome')
        offset += 2 * episode['metrics']['decisions']
    if m.get('execution', '').startswith('cooperative'):
        final = [r for r in records if r['phase'] == 'evaluation']
        trials = [r for r in records if r['phase'] == 'selfplay']
        if len(final) != m['final_completed'] or len(trials) != m['selfplay_completed']:
            raise ValueError('Missing cooperative rounds')
        for i, row in enumerate(final):
            if (row['index'], row['model'], row['opponent'], row['metrics']['seed'], row['metrics']['seat']) != (
                    i, 'v3' if i < 12 else 'candidate', ['chase', 'edge'][i % 12 // 6], 59001 + i % 6 // 2, i % 2):
                raise ValueError('Final evaluation pairing mismatch')
        if m.get('candidate_checkpoint', 0) and m['candidate_sha256']:
            last = max(r['index'] for r in accepted) + 1
            if m['candidate_checkpoint'] != last:
                raise ValueError('Candidate is not the last physically valid checkpoint')
            if (source / 'candidate-frozen.txt').read_bytes() != (source / f'checkpoint-{last:02d}.txt').read_bytes():
                raise ValueError('Candidate differs from accepted checkpoint')
            original_games = int((source / 'source-frozen.txt').read_text().splitlines()[2].split()[1])
            candidate_games = int((source / 'candidate-frozen.txt').read_text().splitlines()[2].split()[1])
            if candidate_games != original_games + len(accepted):
                raise ValueError('Candidate training counter differs from accepted episodes')
    digest = hashlib.sha256((source / 'source-frozen.txt').read_bytes()).hexdigest()
    if digest != m['source_sha256']:
        raise ValueError('Source weights changed')
    if m['candidate_sha256']:
        if hashlib.sha256((source / 'candidate-frozen.txt').read_bytes()).hexdigest() != m['candidate_sha256']:
            raise ValueError('Candidate weights changed')
    if m['training_skipped_reason'] and m['candidate_sha256']:
        raise ValueError('Rejected run must not publish learned search targets')
    output.mkdir(parents=True, exist_ok=True)
    for p in source.iterdir():
        if p.name in ['run.json', 'rounds.jsonl', 'search-targets.jsonl', 'benchmark-parent.json', 'training-parent.json'] or p.suffix == '.txt':
            shutil.copy2(p, output / p.name)
    protocol = Path(__file__).with_name('planning-protocol.json')
    if source.name in ('minizero-planning-validated-pilot', 'minizero-planning-cooperative-pilot', 'minizero-planning-cooperative-evaluated'):
        shutil.copy2(protocol, output / 'protocol.json')
    summary = summarize(records)
    (output / 'analysis.json').write_text(json.dumps(summary, indent=2) + '\n')
    lines = ['# Piloto de planificación simultánea', '',
        ('CORRIDA INCOMPLETA: archivo de diagnóstico, no evaluación final.' if not m['complete'] else 'Corrida completada.'), '',
        f"Unity {m['unity_version']}, {m['processor']}. Duración: {m['wall_seconds']:.1f} s. Horizonte: 0.4 s. Límite por duelo: 8 s.", '',
        '| Fase | Modelo | Decisión | Rival | V / D / E | Fallos de reconstrucción | Media ms/decisión | Máximo ms |',
        '|---|---|---|---|---|---:|---:|---:|']
    for g in summary:
        lines.append(f"| {g['phase']} | {g['model']} | {g['mode']} | {g['opponent']} | {g['wins']} / {g['losses']} / {g['draws']} | {g['gate_failures']} | {g['selection_ms_per_decision']:.2f} | {g['max_selection_ms']:.2f} |")
    lines += ['', f"Intentos de autojuego: {m['selfplay_completed']}; aceptados: {len(accepted)}; rechazados: {m['selfplay_completed'] - len(accepted)}. Ejemplos de búsqueda aceptados: {m['training_examples']}. Evaluaciones finales: {m['final_completed']}.", '',
        ('Entrenamiento bloqueado: ' + m['training_skipped_reason']) if m['training_skipped_reason'] else ('Ciclo piloto completado; resultados insuficientes para declarar una mejora de fuerza.' if m['complete'] else 'Piloto incompleto; no se ha validado el ciclo de entrenamiento completo.'), '',
        'Cada decisión física compara hasta cuatro candidatos por jugador (16 pares), con 512 iteraciones baratas de regret matching sobre la matriz. La búsqueda planar usa 16 simulaciones y profundidad 2. Los costes de una simulación planar y un par físico son distintos: esta comparación no iguala tiempo de cómputo. El límite de 2 s se comprueba entre ramas completas, no garantiza tiempo real.', '',
        'La evaluación física muestrea la estrategia mixta con semilla reproducible; red sola y búsqueda planar usan argmax. Si falla la reconstrucción, la versión corregida vuelve al argmax de la red. Un resultado con fallos no demuestra que la planificación funcione.', '',
        'El piloto no es MCTS completo ni Gumbel AlphaZero. Implementa búsqueda conjunta corta y entrenamiento de política/valor con autojuego, condicionado a la fidelidad de reconstrucción. Solo tres semillas por celda; no extrapolar a duelos largos ni otras familias de rivales.', '']
    if m.get('execution', '').startswith('cooperative'):
        lines += ['', '## Recuperación y episodios filtrados', '',
            f"La continuación cooperativa conserva el benchmark previo de {m.get('benchmark_wall_seconds', 0):.1f} s. Sus tiempos se midieron con la ejecución síncrona anterior; no deben usarse como tiempos de la ejecución cooperativa. El trabajo de entrenamiento previo a esta evaluación duró {m.get('training_wall_seconds', m['wall_seconds']):.1f} s.", '',
            f"Máximo tramo de trabajo del Editor registrado: {m.get('max_editor_slice_ms', 0):.2f} ms. Se cede control entre alternativas y pasos físicos y se espera a descargar las escenas. El límite de dos segundos usa trabajo activo, excluyendo la espera entre actualizaciones; la latencia de selección informada sí incluye esa espera.", '',
            'Los episodios con reconstrucciones rechazadas no aportan gradientes. Se conservan los checkpoints de episodios previos válidos y se evalúa el último de ellos sin seleccionar por victorias. Los rechazos señalan límites de fidelidad todavía pendientes, especialmente en situaciones con agarres.', '',
            'En este piloto los tres episodios aceptados terminaron por tiempo con resultado 0; el valor solo recibió objetivos de empate. Haber completado el ciclo no demuestra aprendizaje de victorias ni superioridad frente a v3.']
    (output / 'RESULTADOS.md').write_text('\n'.join(lines))
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--allow-partial', action='store_true')
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(collect(a.source, a.output, a.allow_partial), indent=2))
