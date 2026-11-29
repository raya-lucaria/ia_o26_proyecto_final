"""Audit conditional continuation matrices against the held-macro control."""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil

_spec = importlib.util.spec_from_file_location('replanning_base', Path(__file__).with_name('collect_albatross.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)


def utilities(root, t):
    offset = 0 if root['continuation_mode'] == 'hold' else 256 * t
    q = root['proxy_policies'][16 * t:16 * (t + 1)]
    return [sum(root['payoffs'][offset + a * 16 + b] * q[b] for b in range(16)) for a in range(16)]


def policy(root, t):
    u = utilities(root, t)
    exp = [math.exp(10 * (x - max(u))) for x in u]
    return [x / sum(exp) for x in exp]


def validate_targets(root, proxy_weights):
    count = 256 if root['continuation_mode'] == 'hold' else 512
    for name, length in [('features', 24), ('opponent_features', 24), ('payoffs', count),
                         ('proxy_policies', 32), ('target_policies', 32), ('target_values', 2)]:
        if len(root[name]) != length or any(not math.isfinite(x) for x in root[name]):
            raise ValueError('Invalid conditional matrix dimensions or values')
    if root['target_temperatures'] != [0, 10] or any(abs(x) > 1.00001 for x in root['payoffs']):
        raise ValueError('Invalid temperature contract or payoff range')
    samples = root.get('continuation_samples', 1)
    if root['continuation_mode'] == 'replan' and samples > 1:
        raw = root.get('payoff_samples', [])
        if len(raw) != 512 * samples or any(not math.isfinite(x) or abs(x) > 1.00001 for x in raw):
            raise ValueError('Missing independent continuation samples')
        mean = [sum(raw[r * 512 + i] for r in range(samples)) / samples for i in range(512)]
        if max(abs(a - b) for a, b in zip(mean, root['payoffs'])) > .00001:
            raise ValueError('Payoff mean differs from raw continuations')
    for t, tau in enumerate([0, 10]):
        q = root['proxy_policies'][16 * t:16 * (t + 1)]
        p = root['target_policies'][16 * t:16 * (t + 1)]
        for distribution in [q, p]:
            if min(distribution) < 0 or abs(sum(distribution) - 1) > .0001:
                raise ValueError('Invalid probability distribution')
        expected_q = [1 / 16] * 16 if tau == 0 else base.predict_policy(proxy_weights, root['opponent_features'], tau)
        if max(abs(x - y) for x, y in zip(q, expected_q)) > .00001:
            raise ValueError('Root rival policy differs from frozen proxy')
        expected = policy(root, t)
        if max(abs(x - y) for x, y in zip(p, expected)) > .00001:
            raise ValueError('Teacher used the wrong temperature-specific continuation matrix')
        value = sum(x * y for x, y in zip(expected, utilities(root, t)))
        if abs(value - root['target_values'][t]) > .00001:
            raise ValueError('Incorrect teacher value')


def signal(roots):
    changed = robust = 0
    seeds = set()
    tv = 0
    for r in roots:
        p, q = policy(r, 0), policy(r, 1)
        a, b = max(range(16), key=p.__getitem__), max(range(16), key=q.__getitem__)
        tv += sum(abs(x - y) for x, y in zip(p, q)) / 2
        if a != b:
            changed += 1
            u, v = utilities(r, 0), utilities(r, 1)
            if u[a] - u[b] + v[b] - v[a] >= .005:
                robust += 1
                seeds.add(r['seed'])
    return dict(states=len(roots), changed_actions=changed, exploratory_robust_states=robust,
                exploratory_robust_seeds=len(seeds), mean_target_total_variation=tv / max(1, len(roots)))


def validate(source):
    m = json.loads((source / 'run.json').read_text())
    if not m['complete'] or m['status'] != 'measured' or not m['replanning_study']:
        raise ValueError('Replanning audit is not measured')
    if m['collected'] != 12 or m['optimizer_updates'] or m['evaluated'] or m['candidate_sha256']:
        raise ValueError('Audit must finish collection without training or evaluation')
    models = {}
    for name, key in [('source-frozen', 'source_sha256'), ('proxy-frozen', 'proxy_sha256'), ('initial-response', 'parent_response_sha256')]:
        data = (source / (name + '.txt')).read_bytes()
        if hashlib.sha256(data).hexdigest() != m[key]:
            raise ValueError('Frozen reference changed')
        if name != 'source-frozen':
            lines = data.decode().splitlines()
            if lines[:2] != ['GangFightAlbatross-v1', '25 16 16'] or len(lines[3:]) != 705 or int(lines[2].split()[1]) != 24:
                raise ValueError('Unexpected model schema or counter')
            models[name] = list(map(float, lines[3:]))
    records = base.rows(source / 'rounds.jsonl')
    roots = base.rows(source / 'roots.jsonl')
    if len(records) != 12:
        raise ValueError('Missing collection episodes')
    grouped = defaultdict(list)
    for root in roots:
        if root['seed'] not in range(72001, 72007) or root['seat'] not in [0, 1] or root['tick'] < 100 or root['tick'] % 10 or root['tick'] + 60 >= 500:
            raise ValueError('Bad state provenance or timeout truncation')
        if root['horizon_ticks'] != 60 or root['continuation_mode'] not in ['hold', 'replan'] or not root['interaction_flags']:
            raise ValueError('Bad horizon or continuation mode')
        if root['split'] != ('validation' if root['seed'] >= 72005 else 'train'):
            raise ValueError('Validation seed leakage')
        validate_targets(root, models['proxy-frozen'])
        grouped[root['seed'], root['seat'], root['tick']].append(root)
    for pair in grouped.values():
        if len(pair) != 2 or {r['continuation_mode'] for r in pair} != {'hold', 'replan'}:
            raise ValueError('Missing matched continuation control')
        for key in ['features', 'opponent_features', 'proxy_policies', 'target_temperatures', 'interaction_flags', 'distance', 'edge_clearance', 'split']:
            if pair[0][key] != pair[1][key]:
                raise ValueError('Continuation control did not start from the same state')
    for split in ['train', 'validation']:
        if sum(r['split'] == split for r in roots) != m[split + '_roots']:
            raise ValueError('Root split count mismatch')
    accepted = 0
    samples = m.get('continuation_samples', 1)
    for i, r in enumerate(records):
        v = r['metrics']
        expected = ('collection', i, 72001 + i // 2, i % 2, 0 if i // 2 % 2 == 0 else 10)
        if (r['phase'], r['index'], v['seed'], v['seat'], r['true_temperature']) != expected:
            raise ValueError('Collection schedule mismatch')
        states = [tick for seed, seat, tick in grouped if (seed, seat) == (v['seed'], v['seat'])]
        if len(states) > 2 or len(states) == 2 and abs(states[0] - states[1]) < 100:
            raise ValueError('State sampling exceeds declared budget')
        good = v['gate_failures'] == 0 and v['budget_fallbacks'] == 0
        if good:
            accepted += 1
            if v['oracle_evaluations'] != (1 + 2 * samples) * 256 * len(states) or v['continuation_prefix_checks'] != 2 * samples * 256 * len(states):
                raise ValueError('Missing held/replanned rollouts or shared-prefix checks')
            if not math.isfinite(v['continuation_prefix_max_position_error']) or v['continuation_prefix_max_position_error'] > .02:
                raise ValueError('The first macro was not controlled')
        elif states:
            raise ValueError('Rejected episode leaked targets')
    if accepted != m['accepted_episodes'] or 12 - accepted != m['rejected_episodes']:
        raise ValueError('Episode acceptance mismatch')
    return m, records, roots, grouped


def collect(source, output):
    m, records, roots, grouped = validate(source)
    summary = {mode: {split: signal([r for r in roots if r['continuation_mode'] == mode and r['split'] == split])
                      for split in ['train', 'validation']} for mode in ['hold', 'replan']}
    mode_changes = {tau: 0 for tau in [0, 10]}
    for pair in grouped.values():
        by_mode = {r['continuation_mode']: r for r in pair}
        for t, tau in enumerate([0, 10]):
            p, q = policy(by_mode['hold'], t), policy(by_mode['replan'], t)
            mode_changes[tau] += max(range(16), key=p.__getitem__) != max(range(16), key=q.__getitem__)
    states = [pair[0] for pair in grouped.values()]
    coverage = {name: sum(bool(r['interaction_flags'] & bit) for r in states) for name, bit in [('near', 1), ('edge', 2), ('rival_grip', 4), ('recovery', 8)]}
    prefix_checks = sum(r['metrics']['continuation_prefix_checks'] for r in records)
    prefix_error = max(r['metrics']['continuation_prefix_max_position_error'] for r in records)
    analysis = dict(physical_states=len(states), coverage=coverage, signal=summary, best_action_changes_hold_to_replan=mode_changes,
                    prefix_checks=prefix_checks, prefix_max_position_error=prefix_error, continuation_replication_required=True)
    output.mkdir(parents=True, exist_ok=True)
    for name in ['run.json', 'rounds.jsonl', 'roots.jsonl', 'source-frozen.txt', 'proxy-frozen.txt', 'initial-response.txt']:
        shutil.copy2(source / name, output / name)
    shutil.copy2(Path(__file__).with_name('albatross-replanning-protocol.json'), output / 'protocol.json')
    (output / 'analysis.json').write_text(json.dumps(analysis, indent=2) + '\n')
    lines = ['# Albatross: macro sostenida frente a decisiones futuras', '',
        f"{m['accepted_episodes']}/12 episodios aceptados. {len(states)} estados físicos y {len(roots)} registros emparejados. Duración {m['wall_seconds']:.1f} s. Sin nuevas actualizaciones, partidas finales de fuerza ni promoción de modelo.", '',
        'Ambos métodos ejecutan la misma macro inicial durante 0.2 segundos y alcanzan 1.2 segundos de horizonte. El control repite esa macro hasta el final. La variante replanteada consulta de nuevo las redes congeladas cada 0.2 s: argmax de la respuesta y muestreo del proxy, ambos condicionados a τ=0 o τ=10. El crítico final es el mismo a τ=5 en todos los casos.', '',
        'Para cada una de las 256 combinaciones iniciales se simulan tres ramas: control, continuación a τ0 y continuación a τ10. Las dos temperaturas comparten la semilla aleatoria de continuación para cada par de acciones. Hay una sola muestra de continuación por temperatura/par; esto introduce ruido en las utilidades.', '',
        'Cobertura observada (categorías superpuestas): ' + ', '.join(f'{name}={n}' for name, n in coverage.items()) + '.', '',
        '## Señal de adaptación en los objetivos', '',
        '| Continuación | Datos | Estados | Cambia acción τ0/τ10 | Cambios con margen ≥0.005 | Semillas con margen | TV media |',
        '|---|---|---:|---:|---:|---:|---:|']
    for mode, values in summary.items():
        for split, g in values.items():
            lines.append(f"| {mode} | {split} | {g['states']} | {g['changed_actions']} | {g['exploratory_robust_states']} | {g['exploratory_robust_seeds']} | {g['mean_target_total_variation']:.5f} |")
    lines += ['', 'El margen suma la pérdida de utilidad al intercambiar las acciones óptimas entre ambos rivales. En esta prueba es exploratorio: el ruido de una continuación muestreada puede crear cambios de argmax y márgenes aparentes. No equivale a una señal estable validada para entrenar.', '',
        f"Pasar de mantener la macro a replantearla cambió la mejor acción en {mode_changes[0]}/{len(states)} estados para τ0 y {mode_changes[10]}/{len(states)} para τ10.", '',
        '## Comprobaciones y límites', '',
        f"Se realizaron {prefix_checks} comprobaciones del prefijo físico común. Máximo error de posición: {prefix_error:.6f} m. Se comparan 12 cuerpos, velocidades, rotaciones, velocidades angulares y banderas de agarre. La fidelidad del estado inicial usa también las verificaciones completas de replay existentes.", '',
        f"Fallos de reconstrucción/prefijo: {m['gate_failures']}; presupuestos agotados: {m['budget_fallbacks']}. Todo episodio con fallos se excluye. El presupuesto activo es 90 s por estado y el Editor cede control tras cada rama física.", '',
        'Las matrices del control son comunes a ambas temperaturas; las del replanteamiento son específicas de cada temperatura y no se reutilizan indebidamente entre ellas. Los colectores comprueban dimensiones, probabilidades del proxy, objetivos de política/valor y procedencia emparejada.', '',
        'La recolección usa guiones de golpe o agarre/llevar, semillas nuevas 72001–72006 y dos posiciones. Se reservan 72005–72006 para validación. Los pesos de proxy y respuesta permanecen congelados. Una temperatura mayor no garantiza mayor habilidad real.', '',
        'Esta comparación modifica la continuación de ambos agentes. No aísla qué lado explica los cambios, no construye un árbol MCTS y no demuestra una mejora de victorias. Si la señal parece más fuerte, la siguiente prueba debe repetir continuaciones con varias semillas aleatorias y promediar sus utilidades antes de generar un dataset de entrenamiento. No se ajustaron pesos con estos objetivos muestreados.']
    (output / 'RESULTADOS.md').write_text('\n'.join(lines) + '\n')
    return analysis


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.source, args.output), indent=2))
