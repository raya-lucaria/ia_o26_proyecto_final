"""Validate paired full-matrix teachers, frozen references, and response distillation."""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil

_spec = importlib.util.spec_from_file_location('response_report_base', Path(__file__).with_name('collect_albatross.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
TEMPERATURES = [0, 1, 2, 5, 8, 10]


def utility(root, t):
    q = root['proxy_policies'][t * 16:(t + 1) * 16]
    return [sum(root['payoffs'][a * 16 + b] * q[b] for b in range(16)) for a in range(16)]


def teacher(root, t):
    u = utility(root, t)
    exp = [math.exp(10 * (v - max(u))) for v in u]
    return [v / sum(exp) for v in exp]


def validate_roots(roots, proxy_weights, collection_seed_base=66001, validation_seed=66004, allowed_ticks=(0, 80, 160, 240), validation_seeds=None, collection_seed_count=4):
    seen = set()
    for r in roots:
        key = r['seed'], r['seat'], r['tick']
        if key in seen or r['seed'] not in range(collection_seed_base, collection_seed_base + collection_seed_count) or r['seat'] not in [0, 1] or r['tick'] not in allowed_ticks:
            raise ValueError('Invalid or duplicated root provenance')
        seen.add(key)
        if r['split'] != ('validation' if r['seed'] in (validation_seeds or [validation_seed]) else 'train'):
            raise ValueError('Validation seed leaked into training')
        for name, count in [('features', 24), ('opponent_features', 24), ('payoffs', 256), ('proxy_policies', 96), ('target_policies', 96), ('target_values', 6)]:
            if len(r[name]) != count or any(not math.isfinite(v) for v in r[name]):
                raise ValueError('Invalid full matrix dimensions or numbers')
        if any(abs(x) > 1.00001 for x in r['payoffs']):
            raise ValueError('Payoff outside critic range')
        for t, tau in enumerate(TEMPERATURES):
            q = r['proxy_policies'][t * 16:(t + 1) * 16]
            p = r['target_policies'][t * 16:(t + 1) * 16]
            for pi in [q, p]:
                if min(pi) < 0 or abs(sum(pi) - 1) > .0001:
                    raise ValueError('Invalid teacher probabilities')
            predicted_q = [1 / 16] * 16 if tau == 0 else base.predict_policy(proxy_weights, r['opponent_features'], tau)
            if max(abs(a - b) for a, b in zip(q, predicted_q)) > .00001:
                raise ValueError('Opponent probabilities differ from frozen proxy')
            expected = teacher(r, t)
            if max(abs(a - b) for a, b in zip(p, expected)) > .00001:
                raise ValueError('Target differs from complete joint-action matrix')
            expected_value = sum(a * b for a, b in zip(expected, utility(r, t)))
            if abs(expected_value - r['target_values'][t]) > .00001:
                raise ValueError('Incorrect bootstrapped value target')


def validate(source):
    m = json.loads((source / 'run.json').read_text())
    if not m['complete'] or m['status'] != 'measured':
        raise ValueError('Response study is not measured')
    if m['collected'] != 8 or m['evaluated'] != 64 or m['optimizer_updates'] != 4096:
        raise ValueError('Incomplete study schedule')
    models = {}
    for name, key in [('source-frozen', 'source_sha256'), ('proxy-frozen', 'proxy_sha256'),
                      ('initial-response', 'parent_response_sha256'), ('candidate-frozen', 'candidate_sha256')]:
        data = (source / (name + '.txt')).read_bytes()
        if hashlib.sha256(data).hexdigest() != m[key]:
            raise ValueError('Model checksum mismatch')
        if name != 'source-frozen':
            lines = data.decode().splitlines()
            if lines[:2] != ['GangFightAlbatross-v1', '25 16 16'] or len(lines[3:]) != 705:
                raise ValueError('Wrong model architecture')
            if int(lines[2].split()[1]) != 24:
                raise ValueError('Distillation updates must not masquerade as played episodes')
            models[name] = list(map(float, lines[3:]))
            if any(not math.isfinite(x) for x in models[name]):
                raise ValueError('Invalid model weights')
    records = base.rows(source / 'rounds.jsonl')
    roots = base.rows(source / 'roots.jsonl')
    validate_roots(roots, models['proxy-frozen'], m.get('collection_seed_base', 66001), m.get('validation_seed', 66004),
                   (0, 80, 160) if 'collection_seed_base' in m else (0, 80, 160, 240))
    if len(records) != 72:
        raise ValueError('Missing collection or evaluation rounds')
    counts = {split: sum(r['split'] == split for r in roots) for split in ['train', 'validation']}
    if counts['train'] != m['train_roots'] or counts['validation'] != m['validation_roots']:
        raise ValueError('Root counts differ from manifest')
    accepted = 0
    for i, r in enumerate(records[:8]):
        v = r['metrics']
        if (r['phase'], r['index'], v['seed'], v['seat']) != ('collection', i, m.get('collection_seed_base', 66001) + i // 2, i % 2):
            raise ValueError('Collection schedule mismatch')
        n = sum((x['seed'], x['seat']) == (v['seed'], v['seat']) for x in roots)
        good = v['gate_failures'] == 0 and v['budget_fallbacks'] == 0
        if good:
            accepted += 1
            if v['oracle_evaluations'] != n * 256:
                raise ValueError('Teacher root did not cover all 256 action pairs')
        elif n:
            raise ValueError('Rejected episode leaked training roots')
    if accepted != m['accepted_episodes'] or 8 - accepted != m['rejected_episodes']:
        raise ValueError('Accepted episode mismatch')
    for i, r in enumerate(records[8:]):
        v = r['metrics']
        expected = ('evaluation', i, ['parent-fixed', 'parent-oracle', 'candidate-fixed', 'candidate-oracle'][i // 16],
                    ['proxy-tau1', 'proxy-tau8'][i % 16 // 8], m.get('evaluation_seed_base', 67001) + i % 8 // 2, i % 2)
        if (r['phase'], r['index'], r['variant'], r['opponent'], v['seed'], v['seat']) != expected:
            raise ValueError('Final evaluation schedule mismatch')
        if v['oracle_evaluations'] or v['albatross_examples']:
            raise ValueError('Evaluation must not train or search')
        if r['variant'].endswith('oracle') and v['final_temperature'] != r['true_temperature']:
            raise ValueError('Oracle temperature mismatch')
    return m, records, roots, models


def predict_value(weights, observation, tau):
    f = observation + [tau / 10]
    h = [math.tanh(sum(weights[j * 25 + k] * x for k, x in enumerate(f)) + weights[400 + j]) for j in range(16)]
    return math.tanh(sum(weights[416 + 16 * 16 + j] * x for j, x in enumerate(h)) + weights[704])


def fit_metrics(roots, weights):
    ce = kl = mse = regret = 0
    matches = condition_changes = 0
    for r in roots:
        for t, tau in enumerate(TEMPERATURES):
            p = base.predict_policy(weights, r['features'], tau)
            target = r['target_policies'][t * 16:(t + 1) * 16]
            ce -= sum(q * math.log(max(x, 1e-12)) for q, x in zip(target, p))
            kl += sum(q * math.log(max(q, 1e-12) / max(x, 1e-12)) for q, x in zip(target, p))
            mse += (predict_value(weights, r['features'], tau) - r['target_values'][t]) ** 2
            u = utility(r, t)
            a = max(range(16), key=p.__getitem__)
            regret += max(u) - u[a]
            matches += a == max(range(16), key=target.__getitem__)
        low = base.predict_policy(weights, r['features'], 1)
        high = base.predict_policy(weights, r['features'], 8)
        condition_changes += max(range(16), key=low.__getitem__) != max(range(16), key=high.__getitem__)
    n = len(roots) * 6
    return dict(examples=n, policy_cross_entropy=ce / n, policy_kl=kl / n, value_mse=mse / n,
                argmax_utility_regret=regret / n, target_argmax_agreement=matches / n,
                temperature_action_changes=condition_changes, states=len(roots))


def teacher_metrics(roots):
    changes = 0
    tv = 0
    for r in roots:
        low, high = teacher(r, 1), teacher(r, 4)
        changes += max(range(16), key=low.__getitem__) != max(range(16), key=high.__getitem__)
        tv += sum(abs(a - b) for a, b in zip(low, high)) / 2
    return dict(states=len(roots), different_teacher_argmax_tau1_tau8=changes, mean_teacher_total_variation=tv / len(roots))


def collect(source, output):
    m, records, roots, models = validate(source)
    fits, teachers = {}, {}
    for split in ['train', 'validation']:
        subset = [r for r in roots if r['split'] == split]
        teachers[split] = teacher_metrics(subset)
        fits[split] = {name: fit_metrics(subset, models[name]) for name in ['initial-response', 'candidate-frozen']}
    groups = base.summarize(records)
    paired = {}
    index = {(r['variant'], r['opponent'], r['metrics']['seed'], r['metrics']['seat']): r for r in records if r['phase'] == 'evaluation'}
    score = lambda r: 1 if r['metrics']['winner'] == 0 else .5 if r['metrics']['winner'] == -1 else 0
    for mode in ['fixed', 'oracle']:
        differences = [score(r) - score(index['parent-' + mode, r['opponent'], r['metrics']['seed'], r['metrics']['seat']])
                       for r in records if r['phase'] == 'evaluation' and r['variant'] == 'candidate-' + mode]
        paired[mode] = dict(better=sum(d > 0 for d in differences), worse=sum(d < 0 for d in differences), equal=sum(d == 0 for d in differences),
                            mean_score_delta=sum(differences) / len(differences))
    output.mkdir(parents=True, exist_ok=True)
    for name in ['run.json', 'roots.jsonl', 'rounds.jsonl', 'source-frozen.txt', 'proxy-frozen.txt', 'initial-response.txt', 'candidate-frozen.txt']:
        shutil.copy2(source / name, output / name)
    protocol = 'albatross-response-v2-protocol.json' if 'collection_seed_base' in m else 'albatross-response-protocol.json'
    shutil.copy2(Path(__file__).with_name(protocol), output / 'protocol.json')
    analysis = dict(fit=fits, teacher=teachers, evaluation=groups, paired_candidate_vs_parent=paired)
    (output / 'analysis.json').write_text(json.dumps(analysis, indent=2) + '\n')
    lines = ['# Respuesta Albatross: objetivos completos y estados emparejados', '',
        f"{m['accepted_episodes']}/8 episodios de recolección aceptados. {m['train_roots']} estados de entrenamiento y {m['validation_roots']} de validación; seis objetivos por estado. 4,096 actualizaciones SGD, 64 duelos finales. Duración total {m['wall_seconds']:.1f} s.", '',
        'La arquitectura se mantiene en 705 parámetros. El contador de 24 episodios heredados no aumenta: esta etapa destila objetivos offline y registra sus actualizaciones aparte. Proxy, respuesta anterior y crítico permanecen congelados.', '',
        '## Qué cambió en los objetivos', '',
        'Cada estado examina las 16 acciones propias contra las 16 del rival: 256 pares PhysX y horizonte 0.4 s. Se usa el mismo crítico congelado (respuesta anterior a τ=5) para todas las temperaturas. Con la matriz completa se calculan seis mejores respuestas suavizadas, τ rival=0,1,2,5,8,10 y τ propia=10. Ya no se renormaliza la masa del rival sobre cuatro candidatos. No se fuerza diversidad si las utilidades favorecen la misma acción.', '',
        '## Ajuste a objetivos retenidos', '',
        '| Datos | Modelo | KL de política ↓ | MSE valor ↓ | Regret de utilidad argmax ↓ | Acciones distintas τ1/τ8 |',
        '|---|---|---:|---:|---:|---:|']
    for split, values in fits.items():
        for name, g in values.items():
            lines.append(f"| {split} | {name} | {g['policy_kl']:.6f} | {g['value_mse']:.6f} | {g['argmax_utility_regret']:.6f} | {g['temperature_action_changes']} / {g['states']} |")
    for split, g in teachers.items():
        lines += ['', f"Objetivos {split}: distinta acción óptima entre τ1/τ8 en {g['different_teacher_argmax_tau1_tau8']}/{g['states']} estados; variación total media entre distribuciones objetivo {g['mean_teacher_total_variation']:.6f}."]
    lines += ['', f"La validación retiene todas las posiciones y todos los estados de la semilla {m.get('validation_seed', 66004)}; no se usa para elegir checkpoint. Solo representa una semilla y los estados de un episodio están correlacionados. Regret significa pérdida respecto a la mejor utilidad de esta matriz con bootstrap; no equivale a probabilidad de ganar.", '',
        '## Duelos con semillas nuevas', '', '| Variante | Rival | Victorias / derrotas / empates |', '|---|---|---|']
    for g in groups:
        lines.append(f"| {g['variant']} | {g['opponent']} | {g['wins']} / {g['losses']} / {g['draws']} |")
    lines += ['', 'Totales (victorias / derrotas / empates): ' + '; '.join(
        name + ': ' + ' / '.join(str(sum(g[k] for g in groups if g['variant'] == name)) for k in ['wins', 'losses', 'draws'])
        for name in ['parent-fixed', 'parent-oracle', 'candidate-fixed', 'candidate-oracle']) + '.']
    lines += ['', '## Comparación emparejada de candidata frente a anterior', '']
    for mode, g in paired.items():
        lines.append(f"{mode}: mejor en {g['better']}, peor en {g['worse']}, igual en {g['equal']} duelos; diferencia media de puntuación {g['mean_score_delta']:+.4f} (victoria 1, empate 0.5, derrota 0).")
    old, new = fits['validation']['initial-response'], fits['validation']['candidate-frozen']
    lines += ['', '## Conclusión de esta corrida', '',
        f"La KL en validación cambió de {old['policy_kl']:.6f} a {new['policy_kl']:.6f}. El MSE de valor cambió de {old['value_mse']:.6f} a {new['value_mse']:.6f}: mejorar el ajuste de política no implica mejorar el valor ni el juego.", '',
        f"Los objetivos completos cambiaron de acción argmax entre τ=1 y τ=8 en {sum(g['different_teacher_argmax_tau1_tau8'] for g in teachers.values())}/{len(roots)} estados revisados. No se debe forzar diversidad sin diferencias de utilidad. Este diagnóstico mide la señal de adaptación presente en el objetivo, no la capacidad total de la arquitectura.", '',
        'La candidata no se promueve automáticamente: un mejor ajuste no basta para acreditar fuerza. Antes de ampliar capacidad, conviene contrastar diversidad de estados/rivales y calidad del horizonte/crítico; esos factores no quedan identificados causalmente por este ensayo.']
    lines += ['', '## Límites e interpretación', '',
        'Esta prueba cambia conjuntamente cobertura de acciones, construcción de objetivos en el mismo estado, crítico congelado y entrenamiento por destilación. No aísla cuál de esos cambios causa las diferencias. Una mejora de ajuste al crítico no demuestra que el crítico ordene correctamente acciones a largo plazo.', '',
        'La candidata se conserva por separado, sin promoción automática ni reemplazo del rival del juego. Oracle recibe información privilegiada solo para diagnóstico. El objetivo primario es candidate-oracle frente a parent-oracle, manteniendo el rival proxy y las semillas. No se selecciona el modelo por los duelos finales. Los porcentajes de corridas anteriores no son directamente comparables.', '',
        f"Fallos de replay: {m['gate_failures']}; presupuestos agotados: {m['budget_fallbacks']}. Los episodios rechazados no aportan matrices. El presupuesto activo por matriz es 16 s y la ejecución cede control entre pares; el horizonte permanece en 0.4 s. No se comparan latencias de entrenamiento con el antiguo presupuesto de 2 s.", '',
        'Los estados de validación contienen objetivos para todas las temperaturas, pero sus trayectorias se generaron contra τ=8. El conjunto de evaluación usa cuatro semillas nuevas con ambas posiciones; es una muestra exploratoria. Los próximos experimentos deben reservar nuevas semillas.']
    if 'collection_seed_base' in m:
        lines += ['', '## Corrección de truncamiento', '', 'Se omiten raíces cuyo horizonte alcanzaría el límite temporal del duelo. La primera corrida incluía ocho matrices del tick 240 que se convertían enteramente en cero al terminar por tiempo; se conserva como diagnóstico. Esta repetición usa semillas nuevas y vuelve a partir de la respuesta anterior a ambas corridas, sin seleccionar por resultados finales.']
    else:
        lines += ['', '## Limitación detectada después de ejecutar', '', 'Las ocho matrices del tick 240 son enteramente cero porque el horizonte cruza el límite de cinco segundos. Sus objetivos uniformes introducen una señal artificial de empate. No usar esta corrida como evidencia de que corregir los objetivos sea suficiente. La continuación v2 excluye esas raíces y utiliza semillas nuevas.']
    (output / 'RESULTADOS.md').write_text('\n'.join(lines) + '\n')
    return analysis


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(collect(args.source, args.output), indent=2))
