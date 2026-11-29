"""Validate focused Monte Carlo allocation, fresh target validation and frozen evaluation."""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import random
import shutil


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


replan = module('focused_replan', 'collect_replanning.py')
response = module('focused_response', 'collect_response_study.py')
prep = module('focused_prep', 'prepare_focused.py')
base = replan.base


def merged_payoffs(root):
    actions = set(root['focus_actions'])
    if len(actions) != len(root['focus_actions']) or not 1 <= len(actions) <= 6 or min(actions) < 0 or max(actions) >= 16:
        raise ValueError('Invalid focused action allocation')
    if len(root['base_payoffs']) != 512 or len(root['payoff_samples']) != 2048:
        raise ValueError('Missing cached or new payoffs')
    if any(not math.isfinite(v) or abs(v) > 1.00001 for v in root['base_payoffs'] + root['payoff_samples']):
        raise ValueError('Invalid focused utility')
    out = []
    for i, old in enumerate(root['base_payoffs']):
        a = i % 256 // 16
        new = [root['payoff_samples'][r * 512 + i] for r in range(4)]
        if a in actions:
            out.append((4 * old + sum(new)) / 8)
        else:
            if any(v != 0 for v in new):
                raise ValueError('Unallocated action has fabricated samples')
            out.append(old)
    return out


def validate_focused_root(root, reference, proxy_weights):
    if root['continuation_mode'] != 'focused' or root['continuation_samples'] != 4 or root['baseline_sample_count'] != 4:
        raise ValueError('Focused sampling contract mismatch')
    if root['focus_actions'] != prep.choose_actions(reference):
        raise ValueError('Actions were not selected from the declared preliminary ranking')
    if max(abs(a - b) for a, b in zip(root['base_payoffs'], reference['payoffs'])) > .000001:
        raise ValueError('Cached reference changed')
    drift = max(abs(a - b) for a, b in zip(root['features'] + root['opponent_features'], reference['features'] + reference['opponent_features']))
    if drift > .0001 or root['cached_feature_error'] > .0001:
        raise ValueError('Cached state does not align with live state')
    mean = merged_payoffs(root)
    if len(root['payoffs']) != 512 or max(abs(a - b) for a, b in zip(mean, root['payoffs'])) > .00001:
        raise ValueError('Focused mean must weight four cached and four new draws')
    # Validate the complete 16x16 teacher after independently checking the mixed counts.
    view = dict(root, continuation_mode='replan', continuation_samples=1)
    replan.validate_targets(view, proxy_weights)


def expected_schedule():
    variants = ['v3', 'parent-fixed', 'parent-adaptive', 'parent-oracle', 'candidate-fixed', 'candidate-adaptive', 'candidate-oracle']
    result = []
    for rival, tau in [('proxy-tau0', 0), ('proxy-tau10', 10), ('frozen-v3', -1)]:
        for variant in variants:
            if tau == -1 and variant.endswith('oracle'):
                continue
            for seed in range(75001, 75009):
                for seat in [0, 1]:
                    result.append(dict(index=len(result), variant=variant, opponent=rival, true_temperature=tau, seed=seed, seat=seat))
    return result


def validate(source):
    m = json.loads((source / 'run.json').read_text())
    if not m['complete'] or m['status'] != 'measured':
        raise ValueError('Focused training is not measured')
    if (m['refined'], m['validated'], m['optimizer_updates'], m['evaluated']) != (12, 4, 8192, 304):
        raise ValueError('Incomplete training or final schedule')
    weights = {}
    for name, key in [('source-frozen.txt', 'source_sha256'), ('proxy-frozen.txt', 'proxy_sha256'),
                      ('initial-response.txt', 'parent_response_sha256'), ('candidate-frozen.txt', 'candidate_sha256'),
                      ('focus-plan.json', 'plan_sha256'), ('evaluation-plan.json', 'schedule_sha256')]:
        data = (source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != m[key]:
            raise ValueError('Artifact checksum mismatch: ' + name)
        if name in ['proxy-frozen.txt', 'initial-response.txt', 'candidate-frozen.txt']:
            lines = data.decode().splitlines()
            if lines[:2] != ['GangFightAlbatross-v1', '25 16 16'] or len(lines[3:]) != 705 or int(lines[2].split()[1]) != 24:
                raise ValueError('Network schema or played episode counter changed')
            weights[name] = list(map(float, lines[3:]))
            if any(not math.isfinite(v) for v in weights[name]):
                raise ValueError('Non-finite learned weight')
    plan = json.loads((source / 'focus-plan.json').read_text())['roots']
    references = {(r['seed'], r['seat'], r['tick']): r for r in plan}
    cached = base.rows(Path(__file__).with_name('albatross-replanning-replicated-v1') / 'roots.jsonl')
    cached = {(r['seed'], r['seat'], r['tick']): r for r in cached if r['continuation_mode'] == 'replan'}
    if set(references) != set(cached):
        raise ValueError('Focus plan is not the previous exploratory cohort')
    for key, r in references.items():
        for field in ['features', 'opponent_features', 'payoffs', 'proxy_policies']:
            if r[field] != cached[key][field]:
                raise ValueError('Focus plan changed cached estimates')
        if r['focus_actions'] != prep.choose_actions(cached[key]):
            raise ValueError('Incorrect allocation plan')
    train = base.rows(source / 'refined-roots.jsonl')
    fresh = base.rows(source / 'validation-roots.jsonl')
    if len(train) != m['train_roots'] or sum(r['continuation_mode'] == 'replan' for r in fresh) != m['validation_roots']:
        raise ValueError('Missing accepted training or validation data')
    if len(train) < 16 or m['validation_roots'] < 3:
        raise ValueError('Insufficient coverage')
    seen = set()
    for r in train:
        key = r['seed'], r['seat'], r['tick']
        if key in seen or key not in references or r['split'] != 'train':
            raise ValueError('Invalid training state provenance')
        seen.add(key)
        validate_focused_root(r, references[key], weights['proxy-frozen.txt'])
    fresh_states = defaultdict(list)
    for r in fresh:
        if r['seed'] not in [74001, 74002] or r['split'] != 'validation' or r['tick'] < 100 or r['tick'] + 60 >= 500:
            raise ValueError('Validation leaked old states or timeout cuts')
        replan.validate_targets(r, weights['proxy-frozen.txt'])
        fresh_states[r['seed'], r['seat'], r['tick']].append(r)
    for pair in fresh_states.values():
        if len(pair) != 2 or {r['continuation_mode'] for r in pair} != {'hold', 'replan'} or pair[0]['features'] != pair[1]['features']:
            raise ValueError('Fresh validation lacks paired controls')
    records = base.rows(source / 'rounds.jsonl')
    if len(records) != 320:
        raise ValueError('Missing refinement, validation or evaluation rounds')
    for i, r in enumerate(records[:12]):
        v = r['metrics']
        if (r['phase'], r['index'], v['seed'], v['seat']) != ('refinement', i, 72001 + i // 2, i % 2):
            raise ValueError('Refinement schedule mismatch')
        accepted = [x for x in train if (x['seed'], x['seat']) == (v['seed'], v['seat'])]
        if v['gate_failures'] == 0 and v['budget_fallbacks'] == 0:
            rows = sum(len(x['focus_actions']) for x in accepted)
            if v['oracle_evaluations'] != rows * 16 * 8 or v['continuation_prefix_checks'] != rows * 16 * 7:
                raise ValueError('Focused simulation budget mismatch')
        elif accepted:
            raise ValueError('Rejected episode contributed training targets')
    for i, r in enumerate(records[12:16]):
        v = r['metrics']
        if (r['phase'], r['index'], v['seed'], v['seat']) != ('validation', i, 74001 + i // 2, i % 2):
            raise ValueError('Validation schedule mismatch')
        n = sum((seed, seat) == (v['seed'], v['seat']) for seed, seat, tick in fresh_states)
        if n > 1:
            raise ValueError('Validation state budget exceeded')
        if v['gate_failures'] == 0 and v['budget_fallbacks'] == 0:
            if v['oracle_evaluations'] != n * 2304 or v['continuation_prefix_checks'] != n * 2048:
                raise ValueError('Fresh validation sample count mismatch')
        elif n:
            raise ValueError('Rejected validation episode exported roots')
    schedule = expected_schedule()
    if json.loads((source / 'evaluation-plan.json').read_text())['rounds'] != schedule:
        raise ValueError('Final schedule differs from preregistered plan')
    for r, expected in zip(records[16:], schedule):
        v = r['metrics']
        actual = dict(index=r['index'], variant=r['variant'], opponent=r['opponent'], true_temperature=r['true_temperature'], seed=v['seed'], seat=v['seat'])
        if r['phase'] != 'evaluation' or actual != expected:
            raise ValueError('Missing paired evaluation round')
        if v['oracle_evaluations'] or v['albatross_examples']:
            raise ValueError('Evaluation searched or trained')
        if r['variant'].endswith('oracle') and v['final_temperature'] != r['true_temperature']:
            raise ValueError('Oracle diagnostic used wrong temperature')
    return m, records, train, fresh, weights


def fit_metrics_two(roots, weights, parent_weights):
    ce = kl = mse = regret = anchor_kl = 0
    different = outside = 0
    for r in roots:
        actions = []
        for t, tau in enumerate([0, 10]):
            p = base.predict_policy(weights, r['features'], tau)
            q = r['target_policies'][t * 16:(t + 1) * 16]
            ce -= sum(y * math.log(max(x, 1e-12)) for x, y in zip(p, q))
            kl += sum(y * math.log(max(y, 1e-12) / max(x, 1e-12)) for x, y in zip(p, q))
            mse += (response.predict_value(weights, r['features'], tau) - r['target_values'][t]) ** 2
            u = replan.utilities(r, t)
            action = max(range(16), key=p.__getitem__)
            actions.append(action)
            regret += max(u) - u[action]
            if r.get('focus_actions'):
                outside += max(range(16), key=q.__getitem__) not in r['focus_actions']
        different += actions[0] != actions[1]
        old = base.predict_policy(parent_weights, r['features'], 5)
        new = base.predict_policy(weights, r['features'], 5)
        anchor_kl += sum(q * math.log(max(q, 1e-12) / max(p, 1e-12)) for p, q in zip(new, old))
    n = len(roots) * 2
    return dict(states=len(roots), examples=n, policy_cross_entropy=ce / n, policy_kl=kl / n,
                value_mse=mse / n, argmax_utility_regret=regret / n, temperature_action_changes=different,
                mean_parent_tau5_kl=anchor_kl / len(roots), teacher_greedy_outside_allocated_rows=outside)


def paired_comparison(records, left, right, bootstrap_samples=10000):
    lookup = {(r['variant'], r['opponent'], r['metrics']['seed'], r['metrics']['seat']): r for r in records if r['phase'] == 'evaluation'}
    score = lambda r: 1 if r['metrics']['winner'] == 0 else .5 if r['metrics']['winner'] == -1 else 0
    clusters = defaultdict(list)
    differences = []
    for (variant, rival, seed, seat), r in lookup.items():
        if variant != left or (right, rival, seed, seat) not in lookup:
            continue
        d = score(r) - score(lookup[right, rival, seed, seat])
        differences.append(d)
        clusters[seed].append(d)
    cluster_means = [sum(values) / len(values) for seed, values in sorted(clusters.items())]
    if not cluster_means:
        raise ValueError('No matched evaluation groups')
    rng = random.Random(95)
    draws = sorted(sum(rng.choice(cluster_means) for _ in cluster_means) / len(cluster_means) for _ in range(bootstrap_samples))
    return dict(left=left, right=right, rounds=len(differences), environment_seeds=len(cluster_means),
                better=sum(d > 0 for d in differences), worse=sum(d < 0 for d in differences), equal=sum(d == 0 for d in differences),
                mean_score_delta=sum(differences) / len(differences),
                exploratory_seed_bootstrap_95=[draws[int(.025 * bootstrap_samples)], draws[int(.975 * bootstrap_samples)]])


def collect(source, output):
    m, records, train, fresh, weights = validate(source)
    validation = [r for r in fresh if r['continuation_mode'] == 'replan']
    fits = {split: {name: fit_metrics_two(data, weights[name], weights['initial-response.txt'])
                   for name in ['initial-response.txt', 'candidate-frozen.txt']}
            for split, data in [('train', train), ('fresh-validation', validation)]}
    groups = base.summarize(records)
    totals = []
    for variant in ['v3', 'parent-fixed', 'parent-adaptive', 'parent-oracle', 'candidate-fixed', 'candidate-adaptive', 'candidate-oracle']:
        selected = [g for g in groups if g['variant'] == variant]
        item = dict(variant=variant, **{k: sum(g[k] for g in selected) for k in ['rounds', 'wins', 'losses', 'draws']})
        item['mean_score'] = (item['wins'] + .5 * item['draws']) / item['rounds']
        totals.append(item)
    comparisons = [paired_comparison(records, left, right) for left, right in [
        ('candidate-adaptive', 'parent-adaptive'), ('candidate-adaptive', 'v3'),
        ('candidate-fixed', 'parent-fixed'), ('candidate-oracle', 'parent-oracle'),
        ('candidate-adaptive', 'candidate-fixed')]]
    allocation = dict(training_states=len(train), focused_rows=sum(len(r['focus_actions']) for r in train),
        total_own_rows=16 * len(train), refined_row_samples=8, other_row_samples=4,
        greedy_targets_outside_focus=fits['train']['candidate-frozen.txt']['teacher_greedy_outside_allocated_rows'])
    collection = [r['metrics'] for r in records if r['phase'] in ['refinement', 'validation']]
    simulation = dict(physical_rollouts=sum(v['oracle_evaluations'] for v in collection),
                      common_prefix_checks=sum(v['continuation_prefix_checks'] for v in collection),
                      max_cached_feature_error=max(r['cached_feature_error'] for r in train),
                      new_refinement_rollouts=allocation['focused_rows'] * 16 * 8,
                      full_uniform_refinement_rollouts=len(train) * 16 * 16 * 8)
    analysis = dict(fit=fits, allocation=allocation, simulation=simulation, evaluation=groups, totals=totals, paired=comparisons)
    output.mkdir(parents=True, exist_ok=True)
    for name in ['run.json', 'rounds.jsonl', 'refined-roots.jsonl', 'validation-roots.jsonl', 'source-frozen.txt',
                 'proxy-frozen.txt', 'initial-response.txt', 'candidate-frozen.txt', 'focus-plan.json', 'evaluation-plan.json', 'protocol.json']:
        shutil.copy2(source / name, output / name)
    (output / 'analysis.json').write_text(json.dumps(analysis, indent=2) + '\n')
    lines = ['# Albatross: refinamiento focalizado, entrenamiento y evaluación nueva', '',
        f"Unity {m['unity_version']}, {m['processor']}. Duración: {m['wall_seconds']:.1f} s. Refinamiento aceptado: {m['accepted_refinement']}/12 episodios, {len(train)} estados. Validación nueva: {m['accepted_validation']}/4 episodios, {len(validation)} estados. Actualizaciones: 8,192. Duelos finales: 304.", '',
        f"Se ejecutaron {simulation['physical_rollouts']:,} ramas físicas nuevas y {simulation['common_prefix_checks']:,} comprobaciones del prefijo común. El refinamiento usó {simulation['new_refinement_rollouts']:,} ramas frente a {simulation['full_uniform_refinement_rollouts']:,} que requeriría reforzar uniformemente todas las filas. Error máximo de características frente al caché: {simulation['max_cached_feature_error']:.8f}.", '',
        '## Objetivos y entrenamiento', '',
        'Se selecciona la unión de las tres mejores acciones por temperatura (0/10) según las utilidades promediadas de la exploración anterior. Solo esas filas reciben cuatro continuaciones nuevas, réplicas 4–7. Se promedian con las cuatro previas: ocho muestras en filas reforzadas y cuatro en el resto. Las 16 acciones permanecen en el objetivo softmax. La asignación es adaptativa y reutiliza observaciones para decidir qué muestrear; no produce estimadores con límites de confianza formales.', '',
        f"Se reforzaron {allocation['focused_rows']}/{allocation['total_own_rows']} filas propias. El argmax objetivo quedó fuera de la asignación en {allocation['greedy_targets_outside_focus']}/{2 * len(train)} objetivos; esas filas conservan la precisión menor de cuatro muestras.", '',
        'Toda la cohorte anterior, incluida la parte antes retenida, se utiliza ahora como entrenamiento. La validación usa semillas nuevas 74001–74002 y ambas posiciones, como máximo un estado de interacción por episodio y matrices completas con cuatro continuaciones por temperatura. No se seleccionan checkpoints por la validación ni por victorias finales.', '',
        'La candidata comienza desde la respuesta anterior, mantiene 705 parámetros y recibe 8,192 actualizaciones a tasa 0.003. Una de cada cuatro actualizaciones imita política y valor de la respuesta anterior a τ=5 en un estado de entrenamiento; las demás aprenden los objetivos de búsqueda a τ=0 o τ=10. Este anclaje intenta conservar conducta, no garantiza ausencia de regresión. Los 24 episodios heredados del archivo de pesos no se incrementan por actualizaciones offline.', '',
        '| Datos | Modelo | KL política ↓ | MSE valor ↓ | Regret argmax ↓ | KL respecto a anterior a τ5 ↓ | Cambia acción τ0/τ10 |',
        '|---|---|---:|---:|---:|---:|---:|']
    for split, values in fits.items():
        for name, g in values.items():
            lines.append(f"| {split} | {name} | {g['policy_kl']:.6f} | {g['value_mse']:.6f} | {g['argmax_utility_regret']:.6f} | {g['mean_parent_tau5_kl']:.6f} | {g['temperature_action_changes']} / {g['states']} |")
    lines += ['', 'La KL y el regret anteriores comparan contra utilidades aproximadas de la búsqueda, no contra probabilidades reales de victoria. La validación tiene solo dos semillas y cuatro estados como máximo. Las filas reforzadas y las no reforzadas tienen distinta precisión de Monte Carlo.', '',
        '## Evaluación con ocho semillas nuevas', '',
        'Semillas 75001–75008, ambas posiciones, límite de 20 s. No hay búsqueda ni entrenamiento durante estos duelos. Se comparan las mismas condiciones iniciales y rivales entre variantes. El proxy y el estimador de temperatura no se entrenaron en esta etapa.', '',
        '| Variante | Duelos | Victorias | Derrotas | Empates | Puntuación media |', '|---|---:|---:|---:|---:|---:|']
    for g in totals:
        lines.append(f"| {g['variant']} | {g['rounds']} | {g['wins']} | {g['losses']} | {g['draws']} | {g['mean_score']:.4f} |")
    lines += ['', 'Las variantes oracle solo juegan contra proxy τ0/τ10 porque frozen-v3 no tiene temperatura verdadera definida. Sus 32 duelos no son el mismo conjunto que los 48 de las demás variantes. Oracle usa información privilegiada y es exclusivamente diagnóstico.', '',
        '| Variante | Rival | V / D / E |', '|---|---|---|']
    for g in groups:
        lines.append(f"| {g['variant']} | {g['opponent']} | {g['wins']} / {g['losses']} / {g['draws']} |")
    lines += ['', '## Diferencias emparejadas', '',
        'Puntuación por duelo: victoria 1, empate 0.5 y derrota 0. Los intervalos son bootstrap percentil exploratorio con 10,000 remuestreos de las ocho semillas como grupos, conservando dentro de cada grupo posiciones y rivales. Con tan pocos grupos no demuestran superioridad general.', '',
        '| Comparación | Duelos comunes | Mejor / peor / igual | Diferencia de puntuación | Intervalo exploratorio 95% |',
        '|---|---:|---|---:|---|']
    for g in comparisons:
        lo, hi = g['exploratory_seed_bootstrap_95']
        lines.append(f"| {g['left']} vs {g['right']} | {g['rounds']} | {g['better']} / {g['worse']} / {g['equal']} | {g['mean_score_delta']:+.4f} | [{lo:+.4f}, {hi:+.4f}] |")
    main = comparisons[0]
    old_fit, new_fit = fits['fresh-validation']['initial-response.txt'], fits['fresh-validation']['candidate-frozen.txt']
    lines += ['', '## Lectura del resultado', '',
        f"En los cuatro estados nuevos, la KL de política pasa de {old_fit['policy_kl']:.6f} a {new_fit['policy_kl']:.6f}, el MSE del valor de {old_fit['value_mse']:.6f} a {new_fit['value_mse']:.6f} y el regret argmax de {old_fit['argmax_utility_regret']:.6f} a {new_fit['argmax_utility_regret']:.6f}. Estos indicadores se deben valorar por separado.", '',
        f"En los 48 duelos comunes, la candidata adaptativa mejora el resultado en {main['better']}, empeora en {main['worse']} e iguala en {main['equal']} frente a la anterior adaptativa. La diferencia media es {main['mean_score_delta']:+.4f}.", '',
        'Se conserva el modelo anterior como referencia. Mejorar el ajuste a objetivos de búsqueda no basta para justificar sustituirlo: importan las regresiones por rival y la incertidumbre de esta muestra pequeña. Una nueva intervención debe ampliar los estados y volver a reservar semillas diferentes.', '']
    lines += ['', '## Procedencia y límites', '',
        f"Fallos de replay/prefijo: {m['gate_failures']}; presupuestos agotados: {m['budget_fallbacks']}. Los episodios con fallos no aportan objetivos. Se comprueba alineación de las 24 características al reutilizar estimaciones, pero eso no garantiza identidad de toda la pose ni elimina las diferencias numéricas de PhysX.", '',
        'El refinamiento incorpora datos cacheados de otra ejecución: se conserva el plan, su hash, las estimaciones iniciales y las muestras nuevas. Se guardan todos los pesos y el calendario de evaluación. La candidata se mantiene separada y no se promueve automáticamente.', '',
        'Este ensayo cambia conjuntamente asignación de muestras, mezcla de datos, anclaje, tasa y número de actualizaciones. No permite atribuir causalmente una diferencia a un único componente. El crítico y el modelo de rival siguen siendo aproximados; una temperatura mayor no garantiza mayor habilidad real.']
    (output / 'RESULTADOS.md').write_text('\n'.join(lines) + '\n')
    return analysis


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.source, args.output), indent=2))
