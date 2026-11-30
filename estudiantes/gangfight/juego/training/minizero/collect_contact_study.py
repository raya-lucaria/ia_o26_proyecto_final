"""Validate paired physical horizons and the predeclared response-training signal gate."""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil

_spec = importlib.util.spec_from_file_location('contact_response_base', Path(__file__).with_name('collect_response_study.py'))
response = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(response)
base = response.base


def switches(roots, low=0, high=5):
    seeds = set()
    changed = robust = 0
    tv = 0
    for r in roots:
        p, q = response.teacher(r, low), response.teacher(r, high)
        a, b = max(range(16), key=p.__getitem__), max(range(16), key=q.__getitem__)
        tv += sum(abs(x - y) for x, y in zip(p, q)) / 2
        if a != b:
            changed += 1
            u, v = response.utility(r, low), response.utility(r, high)
            regret = u[a] - u[b] + v[b] - v[a]
            if regret >= .005:
                robust += 1
                seeds.add(r['seed'])
    return dict(states=len(roots), changed_actions=changed, robust_states=robust, robust_seeds=len(seeds),
                mean_target_tv=tv / max(1, len(roots)))


def choose_horizon(roots):
    signals = {h: switches([r for r in roots if r['horizon_ticks'] == h and r['split'] == 'train']) for h in [20, 60]}
    selected = 0
    best = -1
    for h, g in signals.items():
        if g['robust_states'] >= 2 and g['robust_seeds'] >= 2 and g['robust_states'] > best:
            selected, best = h, g['robust_states']
    return selected, signals


def validate(source):
    m = json.loads((source / 'run.json').read_text())
    if not m['complete'] or m['status'] not in ['measured', 'measured-no-signal'] or not m['interaction_study']:
        raise ValueError('Interaction study is incomplete')
    models = {}
    names = [('source-frozen', 'source_sha256'), ('proxy-frozen', 'proxy_sha256'), ('initial-response', 'parent_response_sha256')]
    if m['candidate_sha256']:
        names.append(('candidate-frozen', 'candidate_sha256'))
    for name, key in names:
        data = (source / (name + '.txt')).read_bytes()
        if hashlib.sha256(data).hexdigest() != m[key]:
            raise ValueError('Frozen model hash mismatch')
        if name != 'source-frozen':
            lines = data.decode().splitlines()
            if lines[:2] != ['GangFightAlbatross-v1', '25 16 16'] or len(lines[3:]) != 705 or int(lines[2].split()[1]) != 24:
                raise ValueError('Model schema or played episode counter changed')
            models[name] = list(map(float, lines[3:]))
            if any(not math.isfinite(x) for x in models[name]):
                raise ValueError('Non-finite model')
    roots = base.rows(source / 'roots.jsonl')
    records = base.rows(source / 'rounds.jsonl')
    if m['collected'] != 12 or len(records) != 12 + m['evaluated']:
        raise ValueError('Missing interaction rounds')
    groups = defaultdict(list)
    for r in roots:
        groups[r['seed'], r['seat'], r['tick']].append(r)
        if r['tick'] < 100 or r['tick'] % 10 or r['tick'] + 60 >= 500 or not 0 < r['interaction_flags'] <= 15:
            raise ValueError('Invalid interaction state or timeout contamination')
        if not math.isfinite(r['distance']) or not math.isfinite(r['edge_clearance']):
            raise ValueError('Invalid interaction metadata')
        if bool(r['interaction_flags'] & 1) != (r['distance'] <= 2.2) or bool(r['interaction_flags'] & 2) != (r['edge_clearance'] <= 1.2):
            raise ValueError('Incorrect proximity or edge flag')
    for pair in groups.values():
        if len(pair) != 2 or {r['horizon_ticks'] for r in pair} != {20, 60}:
            raise ValueError('Physical state lacks matched horizons')
        for key in ['features', 'opponent_features', 'proxy_policies', 'interaction_flags', 'distance', 'edge_clearance', 'split']:
            if pair[0][key] != pair[1][key]:
                raise ValueError('Horizon comparison did not use the same state')
    for h in [20, 60]:
        subset = [r for r in roots if r['horizon_ticks'] == h]
        response.validate_roots(subset, models['proxy-frozen'], 70001, 70005, sorted({r['tick'] for r in roots}), [70005, 70006], 6)
    for split in ['train', 'validation']:
        if sum(r['split'] == split for r in roots) != m[split + '_roots']:
            raise ValueError('Root split count mismatch')
    accepted = 0
    for i, r in enumerate(records[:12]):
        v = r['metrics']
        expected = ('collection', i, 70001 + i // 2, i % 2, 0 if i // 2 % 2 == 0 else 10,
                    'script-strike' if i % 2 == 0 else 'script-grab-carry')
        if (r['phase'], r['index'], v['seed'], v['seat'], r['true_temperature'], r['variant']) != expected:
            raise ValueError('Collection trajectory mismatch')
        states = [tick for seed, seat, tick in groups if (seed, seat) == (v['seed'], v['seat'])]
        if len(states) > 2 or len(states) == 2 and abs(states[1] - states[0]) < 100:
            raise ValueError('Interaction state sampling budget exceeded')
        good = v['gate_failures'] == 0 and v['budget_fallbacks'] == 0
        if good:
            accepted += 1
            if v['oracle_evaluations'] != len(states) * 256:
                raise ValueError('Paired horizons must share one complete 256-pair rollout set')
        elif states:
            raise ValueError('Rejected episode supplied roots')
    if accepted != m['accepted_episodes'] or 12 - accepted != m['rejected_episodes']:
        raise ValueError('Episode filtering mismatch')
    selected, signals = choose_horizon(roots)
    audit = json.loads((source / 'signal-audit.json').read_text())
    if selected != m['selected_horizon_ticks'] or selected != audit['selected_horizon_ticks']:
        raise ValueError('Horizon was not selected by the declared training-only gate')
    for g in audit['horizons']:
        expected = signals[g['horizon_ticks']]
        if any(g[k] != expected[k] for k in ['changed_actions', 'robust_states', 'robust_seeds']) or g['train_states'] != expected['states']:
            raise ValueError('Signal audit mismatch')
    if selected == 0:
        if m['status'] != 'measured-no-signal' or m['optimizer_updates'] or m['evaluated'] or m['candidate_sha256']:
            raise ValueError('No-signal gate must prevent training and evaluation')
    else:
        if m['optimizer_updates'] != 4096 or m['evaluated'] != 64 or m['status'] != 'measured':
            raise ValueError('Selected horizon has incomplete training or evaluation')
        for i, r in enumerate(records[12:]):
            v = r['metrics']
            expected = ('evaluation', i, ['parent-fixed', 'parent-oracle', 'candidate-fixed', 'candidate-oracle'][i // 16],
                        0 if i % 16 < 8 else 10, 71001 + i % 8 // 2, i % 2)
            if (r['phase'], r['index'], r['variant'], r['true_temperature'], v['seed'], v['seat']) != expected:
                raise ValueError('Evaluation pairing mismatch')
            if v['oracle_evaluations'] or v['albatross_examples']:
                raise ValueError('Final evaluation trained or searched')
    return m, records, roots, models, signals


def collect(source, output):
    m, records, roots, models, signals = validate(source)
    horizon_analysis = {}
    physical = list({(r['seed'], r['seat'], r['tick']): r for r in roots}.values())
    coverage = {name: sum(bool(r['interaction_flags'] & bit) for r in physical)
                for bit, name in [(1, 'near'), (2, 'edge'), (4, 'rival_grip'), (8, 'recovery')]}
    fits = {}
    for h in [20, 60]:
        horizon_analysis[h] = {split: {'primary_tau0_tau10': switches([r for r in roots if r['horizon_ticks'] == h and r['split'] == split]),
            'secondary_tau1_tau8': switches([r for r in roots if r['horizon_ticks'] == h and r['split'] == split], 1, 4)} for split in ['train', 'validation']}
    groups = base.summarize(records)
    paired = {}
    selected = m['selected_horizon_ticks']
    if selected:
        for split in ['train', 'validation']:
            subset = [r for r in roots if r['horizon_ticks'] == selected and r['split'] == split]
            fits[split] = {name: response.fit_metrics(subset, models[name]) for name in ['initial-response', 'candidate-frozen']}
        index = {(r['variant'], r['opponent'], r['metrics']['seed'], r['metrics']['seat']): r for r in records[12:]}
        score = lambda r: 1 if r['metrics']['winner'] == 0 else .5 if r['metrics']['winner'] == -1 else 0
        for mode in ['fixed', 'oracle']:
            delta = [score(r) - score(index['parent-' + mode, r['opponent'], r['metrics']['seed'], r['metrics']['seat']])
                     for r in records[12:] if r['variant'] == 'candidate-' + mode]
            paired[mode] = dict(better=sum(d > 0 for d in delta), worse=sum(d < 0 for d in delta), equal=sum(d == 0 for d in delta), mean_score_delta=sum(delta) / len(delta))
    output.mkdir(parents=True, exist_ok=True)
    for name in ['run.json', 'roots.jsonl', 'rounds.jsonl', 'signal-audit.json', 'source-frozen.txt', 'proxy-frozen.txt', 'initial-response.txt', 'candidate-frozen.txt']:
        if (source / name).exists():
            shutil.copy2(source / name, output / name)
    shutil.copy2(Path(__file__).with_name('albatross-contact-protocol.json'), output / 'protocol.json')
    analysis = dict(physical_states=len(physical), coverage=coverage, horizons=horizon_analysis, fit=fits, evaluation=groups, paired_candidate_vs_parent=paired)
    (output / 'analysis.json').write_text(json.dumps(analysis, indent=2) + '\n')
    lines = ['# Albatross: interacción y horizontes emparejados', '',
        f"Estado: {m['status']}. {m['accepted_episodes']}/12 episodios aceptados; {len(physical)} estados físicos, {len(roots)} matrices de horizonte y {sum(r['metrics']['oracle_evaluations'] for r in records[:12])} pares simulados. Duración {m['wall_seconds']:.1f} s.", '',
        'Dos guiones generan trayectorias: golpear/patear/saltar y agarrar/llevar hacia fuera. Los rivales de recolección son proxy τ=0 (uniforme) y τ=10. Cada estado cumple proximidad, borde, agarre del rival o recuperación. Los horizontes 0.4 y 1.2 segundos parten del mismo replay y usan las mismas 256 combinaciones de acciones; la macro conjunta se mantiene durante la rama, sin replantear acciones en nodos posteriores.', '',
        'Cobertura observada (categorías no excluyentes): ' + ', '.join(f'{name}={n}' for name, n in coverage.items()) + '.', '',
        '## Señal de los objetivos', '',
        '| Horizonte | Datos | Estados | Cambia argmax τ0/τ10 | Cambios robustos | Semillas robustas | Cambia argmax τ1/τ8 |',
        '|---|---|---:|---:|---:|---:|---:|']
    for h, values in horizon_analysis.items():
        for split, g in values.items():
            p, s = g['primary_tau0_tau10'], g['secondary_tau1_tau8']
            lines.append(f"| {h * .02:.1f} s | {split} | {p['states']} | {p['changed_actions']} | {p['robust_states']} | {p['robust_seeds']} | {s['changed_actions']} |")
    lines += ['', 'Un cambio es robusto si las acciones óptimas difieren y la suma de las pérdidas de utilidad al intercambiarlas entre ambos rivales alcanza 0.005. La regla exige dos estados robustos en dos semillas de entrenamiento; selecciona el horizonte con más estados robustos, el corto en empate. La validación no decide la selección.', '',
        '## Entrenamiento y prueba', '']
    if not selected:
        lines += ['No se superó el criterio de señal. Se completó la auditoría sin nuevas actualizaciones ni duelos finales; los pesos anteriores se conservan. Esto no demuestra imposibilidad de adaptación: la cobertura y el crítico siguen siendo limitados.']
    else:
        lines += [f"Se seleccionó {selected * .02:.1f} s y se realizaron 4,096 actualizaciones, manteniendo arquitectura y proxy. Los 64 duelos finales usan otras semillas y actores neuronales sin los guiones de recolección.", '',
                  '| Datos | Modelo | KL política ↓ | MSE valor ↓ | Regret argmax ↓ |', '|---|---|---:|---:|---:|']
        for split, values in fits.items():
            for name, g in values.items():
                lines.append(f"| {split} | {name} | {g['policy_kl']:.6f} | {g['value_mse']:.6f} | {g['argmax_utility_regret']:.6f} |")
        lines += ['', '| Variante | Rival | Victorias / derrotas / empates |', '|---|---|---|']
        for g in groups:
            lines.append(f"| {g['variant']} | {g['opponent']} | {g['wins']} / {g['losses']} / {g['draws']} |")
        for mode, g in paired.items():
            lines += ['', f"Candidata frente a anterior ({mode}): mejor {g['better']}, peor {g['worse']}, igual {g['equal']}; diferencia media de puntuación {g['mean_score_delta']:+.4f}."]
    lines += ['', '## Límites', '',
        'El proxy τ=10 no representa una garantía de mayor habilidad real que el rival aleatorio. La elección de extremos 0/10 cambia la pregunta respecto a los ensayos anteriores con 1/8. No comparar directamente porcentajes entre corridas. Las semillas 70005–70006 se reservan para validar objetivos; el entrenamiento usa 70001–70004.', '',
        'Los guiones fuerzan interacción pero no aseguran representar todos los contactos o estrategias humanas. La cobertura indica qué se observó realmente. El horizonte largo mantiene las macros más tiempo; no equivale a búsqueda de profundidad mayor con replanteamiento. Ambos dependen del mismo crítico congelado a τ=5.', '',
        f"Fallos de reconstrucción: {m['gate_failures']}; presupuestos agotados: {m['budget_fallbacks']}. Se descartan todos los estados de episodios con fallos. Se conserva la protección frente al corte temporal, y el presupuesto activo es 30 segundos por estado físico. No se promueve automáticamente ninguna candidata.", '',
        'La muestra es pequeña y los estados de un mismo episodio están correlacionados. Mejorar objetivos o imitar al crítico no basta para acreditar fuerza. Los pesos iniciales y el proxy se verifican por hash; los contadores de episodios permanecen en 24 y las actualizaciones se informan aparte.']
    (output / 'RESULTADOS.md').write_text('\n'.join(lines) + '\n')
    return analysis


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    print(json.dumps(collect(a.source, a.output), indent=2))
