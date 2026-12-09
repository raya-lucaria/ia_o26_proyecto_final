"""Validate and archive the small Albatross-inspired PhysX experiment."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import shutil


def rows(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]


def validate_targets(samples, phase):
    for s in samples:
        if len(s['features']) != 24 or len(s['policy']) != 16:
            raise ValueError('Wrong observation or policy dimensions')
        if any(not math.isfinite(x) or abs(x) > 1.00001 for x in s['features']):
            raise ValueError('Invalid observation')
        if not math.isfinite(s['result']) or abs(s['result']) > 1.00001:
            raise ValueError('Invalid root utility target')
        if not math.isfinite(s['temperature']) or not 0 <= s['temperature'] <= 10:
            raise ValueError('Invalid inverse temperature')
        if s['slot'] not in ([0, 1] if phase == 'proxy' else [0]):
            raise ValueError('Wrong learner slot')
        if any(not math.isfinite(x) or x < 0 for x in s['policy']) or abs(sum(s['policy']) - 1) > .0001:
            raise ValueError('Invalid policy distribution')


def summarize(records):
    groups = defaultdict(list)
    for r in records:
        if r['phase'] == 'evaluation':
            groups[r['variant'], r['opponent']].append(r['metrics'])
    result = []
    for (variant, opponent), values in sorted(groups.items()):
        decisions = sum(v['decisions'] for v in values)
        observed = sum(v['observed_actions'] for v in values)
        result.append(dict(variant=variant, opponent=opponent, rounds=len(values),
            wins=sum(v['winner'] == 0 for v in values), losses=sum(v['winner'] == 1 for v in values),
            draws=sum(v['winner'] == -1 for v in values), observed_actions=observed,
            nll=sum(v['opponent_nll'] for v in values) / max(1, observed),
            mean_temperature=sum(v['temperature_sum'] for v in values) / max(1, decisions),
            final_temperatures=[v['final_temperature'] for v in values],
            own_falls=sum(v['own_falls'] for v in values), hits=sum(v['hits'] for v in values),
            selection_ms=sum(v['selection_ms'] for v in values) / max(1, decisions)))
    return result


def predict_policy(weights, observation, temperature):
    """Read the exported 25->16->17 tanh model without a Unity dependency."""
    if len(weights) != 705 or len(observation) != 24:
        raise ValueError('Wrong network dimensions')
    features = observation + [temperature / 10]
    hidden = [math.tanh(sum(weights[h * 25 + f] * x for f, x in enumerate(features)) + weights[400 + h]) for h in range(16)]
    logits = [sum(weights[416 + a * 16 + h] * x for h, x in enumerate(hidden)) + weights[688 + a] for a in range(16)]
    normalizer = max(logits)
    exp = [math.exp(x - normalizer) for x in logits]
    return [x / sum(exp) for x in exp]


def conditioning_diagnostic(source):
    samples = rows(source / 'proxy-targets.jsonl') + rows(source / 'response-targets.jsonl')
    if not samples:
        raise ValueError('No states for diagnostic')
    observations = [samples[i * len(samples) // min(128, len(samples))]['features'] for i in range(min(128, len(samples)))]
    result = {'scope': 'post-training sensitivity on up to 128 training states; not held-out calibration or playing strength', 'states': len(observations), 'models': {}}
    for name in ['proxy-frozen', 'response-frozen', 'initial-proxy', 'initial-response']:
        path = source / (name + '.txt')
        if not path.exists():
            continue
        weights = list(map(float, path.read_text().splitlines()[3:]))
        pairs = [(predict_policy(weights, s, 1), predict_policy(weights, s, 8)) for s in observations]
        tv = [sum(abs(a - b) for a, b in zip(p, q)) / 2 for p, q in pairs]
        result['models'][name] = dict(mean_total_variation_tau1_tau8=sum(tv) / len(tv),
            max_total_variation_tau1_tau8=max(tv),
            different_argmax=sum(max(range(16), key=p.__getitem__) != max(range(16), key=q.__getitem__) for p, q in pairs),
            observations=len(pairs))
    return result


def validate(source):
    m = json.loads((source / 'run.json').read_text())
    if not m['complete'] or m['status'] != 'measured':
        raise ValueError('Pilot has not completed its measured evaluation')
    records = rows(source / 'rounds.jsonl')
    if len(records) != 1 + m['proxy_attempts'] + m['response_attempts'] + m['evaluated']:
        raise ValueError('Round count mismatch')
    for name, key in [('source', 'source_sha256'), ('proxy', 'proxy_sha256'), ('response', 'response_sha256')]:
        data = (source / f'{name}-frozen.txt').read_bytes()
        if hashlib.sha256(data).hexdigest() != m[key]:
            raise ValueError('Frozen weights changed: ' + name)
        if name != 'source':
            lines = data.decode().splitlines()
            if lines[:2] != ['GangFightAlbatross-v1', '25 16 16'] or len(lines[3:]) != 705:
                raise ValueError('Network format mismatch')
            if any(not math.isfinite(float(x)) for x in lines[3:]):
                raise ValueError('Non-finite network weights')
            if int(lines[2].split()[1]) != m[name + '_accepted'] + m.get('initial_' + name + '_games', 0):
                raise ValueError('Training counter mismatch')
    if m.get('parent_directory'):
        for phase in ['proxy', 'response']:
            initial = (source / f'initial-{phase}.txt').read_bytes()
            if hashlib.sha256(initial).hexdigest() != m['parent_' + phase + '_sha256']:
                raise ValueError('Initial model differs from parent')
            if int(initial.decode().splitlines()[2].split()[1]) != m['initial_' + phase + '_games']:
                raise ValueError('Initial training counter differs from parent')
        imported = rows(source / 'initial-proxy-targets.jsonl')
        validate_targets(imported, 'proxy')
        if len(imported) != m['proxy_replay_imported']:
            raise ValueError('Imported proxy replay count mismatch')
    total = 0
    for phase in ['proxy', 'response']:
        trials = [r for r in records if r['phase'] == phase]
        if len(trials) != m[phase + '_attempts'] or len(trials) != m[phase + '_episodes']:
            raise ValueError('Incomplete training phase')
        for i, r in enumerate(trials):
            if (r['index'], r['true_temperature'], r['metrics']['seed'], r['metrics']['seat']) != (
                    i, [0, 2, 5, 10][i // 2 % 4], m.get(phase + '_seed_base', 310001 if phase == 'proxy' else 410001) + i, i % 2):
                raise ValueError('Training schedule mismatch')
        samples = rows(source / f'{phase}-targets.jsonl')
        validate_targets(samples, phase)
        accepted = [r for r in records if r['phase'] == phase and all(
            r['metrics'][k] == 0 for k in ['gate_failures', 'budget_fallbacks', 'solver_failures'])]
        if len(accepted) != m[phase + '_accepted']:
            raise ValueError('Accepted episodes mismatch')
        counts = [sum(r['true_temperature'] == tau for r in accepted) for tau in [0, 2, 5, 10]]
        if counts != m[phase + '_temperature_counts'] or min(counts) < 1:
            raise ValueError('Insufficient accepted temperature coverage')
        offset = 0
        for r in accepted:
            count = r['metrics']['decisions'] * (2 if phase == 'proxy' else 1)
            batch = samples[offset:offset + count]
            if len(batch) != count or any(s['temperature'] != r['true_temperature'] for s in batch):
                raise ValueError('Targets do not match accepted episode')
            offset += count
        if offset != len(samples):
            raise ValueError('Unaccounted targets')
        total += len(samples)
    if total != m['target_rows']:
        raise ValueError('Target count mismatch')
    final = [r for r in records if r['phase'] == 'evaluation']
    seeds = m.get('evaluation_seeds', 2)
    cell = seeds * 2
    if len(final) != 9 * cell or m['evaluated'] != m['evaluation_rounds'] or m['evaluated'] != len(final):
        raise ValueError('Incomplete paired evaluation')
    for i, r in enumerate(final):
        expected = (i, ['v3', 'fixed', 'adaptive'][i // (3 * cell)],
                    ['proxy-tau1', 'proxy-tau8', 'frozen-v3'][i % (3 * cell) // cell], m.get('evaluation_seed_base', 61001) + i % cell // 2, i % 2)
        if (r['index'], r['variant'], r['opponent'], r['metrics']['seed'], r['metrics']['seat']) != expected:
            raise ValueError('Paired evaluation schedule mismatch')
    return m, records


def collect(source, output):
    m, records = validate(source)
    output.mkdir(parents=True, exist_ok=True)
    for p in source.iterdir():
        if p.name in ['run.json', 'rounds.jsonl', 'proxy-targets.jsonl', 'response-targets.jsonl', 'initial-proxy-targets.jsonl'] or p.suffix == '.txt':
            shutil.copy2(p, output / p.name)
    protocol = 'albatross-continuation-protocol.json' if m.get('parent_directory') else 'albatross-protocol.json'
    shutil.copy2(Path(__file__).with_name(protocol), output / 'protocol.json')
    summary = summarize(records)
    (output / 'analysis.json').write_text(json.dumps(summary, indent=2) + '\n')
    diagnostic = conditioning_diagnostic(source)
    (output / 'conditioning.json').write_text(json.dumps(diagnostic, indent=2) + '\n')
    totals = {}
    for variant in ['v3', 'fixed', 'adaptive']:
        values = [g for g in summary if g['variant'] == variant]
        totals[variant] = {k: sum(g[k] for g in values) for k in ['wins', 'losses', 'draws']}
    lines = ['# Albatross adaptado: ' + ('continuación medida' if m.get('parent_directory') else 'primer piloto medido'), '',
        f"Unity {m['unity_version']}, {m['processor']}. Duración: {m['wall_seconds']:.1f} s. Perfil físico: `{m['physics_profile']}`.", '',
        f"Proxy: {m['proxy_accepted']}/{m['proxy_attempts']} episodios nuevos aceptados. Respuesta: {m['response_accepted']}/{m['response_attempts']}. Objetivos nuevos guardados: {m['target_rows']}. Evaluación congelada: {m['evaluated']} duelos.", '',
        '| Variante | Rival | Victorias / derrotas / empates | NLL por acción ↓ | Temperatura media | ms/decisión |',
        '|---|---|---|---:|---:|---:|']
    for g in summary:
        lines.append(f"| {g['variant']} | {g['opponent']} | {g['wins']} / {g['losses']} / {g['draws']} | {g['nll']:.4f} | {g['mean_temperature']:.2f} | {g['selection_ms']:.3f} |")
    lines += ['', '## Interpretación', '',
        'Totales (victorias / derrotas / empates): ' + '; '.join(
            f"{v}: {g['wins']} / {g['losses']} / {g['draws']}" for v, g in totals.items()) + '.', '',
        f"Comparar adaptive con fixed aísla el estimador: ambos usan la misma red de respuesta y no hacen búsqueda durante la evaluación. v3 es una referencia adicional. {m.get('evaluation_seeds', 2)} semillas y dos posiciones por rival siguen siendo una muestra pequeña; no permiten afirmar superioridad ni seleccionar un campeón.", '',
        'La temperatura es inversa: 0 produce una política uniforme; valores mayores favorecen acciones de mayor utilidad. NLL evalúa predicciones hechas antes de incorporar la acción observada. Los rivales proxy pertenecen al mismo modelo usado para inferir temperatura; frozen-v3 comprueba una familia diferente y no tiene temperatura verdadera conocida.', '',
        'En v3 la temperatura 5 y su NLL son diagnósticos del proxy; v3 no utiliza esa temperatura para decidir. La variante fija también registra acciones, pero conserva τ=5 durante todo el duelo.', '',
        f"Fallos de reconstrucción: {m['gate_failures']}; fallos del solucionador: {m['solver_failures']}. Máximo tramo de trabajo del Editor: {m['max_slice_ms']:.2f} ms. El caso de regresión anterior se volvió a ejecutar bajo el nuevo perfil físico; su éxito no garantiza reconstrucción para todos los agarres.", '',
        'Los objetivos de valor son utilidades esperadas de búsqueda corta, continuas y con bootstrap del crítico; no son resultados terminales observados. Se conservan las ponderaciones originales v3. Estas redes experimentales no se instalan como oponente del juego.', '',
        'Consulte `protocol.json`, `rounds.jsonl` y `analysis.json` para el diseño y las métricas completas; `docs/Albatross_adaptado.md` explica las diferencias con el artículo.']
    lines += ['', '## Diagnóstico del estimador', '']
    for g in summary:
        if g['variant'] == 'adaptive' and g['opponent'] != 'frozen-v3':
            tau = 1 if g['opponent'] == 'proxy-tau1' else 8
            mae = sum(abs(t - tau) for t in g['final_temperatures']) / g['rounds']
            lines.append(f"{g['opponent']}: temperaturas finales {g['final_temperatures']}; error absoluto medio final {mae:.2f}.")
    if totals['adaptive'] == totals['fixed']:
        lines += ['', 'La adaptación y la temperatura fija obtuvieron el mismo balance global; esta corrida no demuestra un beneficio incremental del estimador.']
    else:
        lines += ['', 'Los balances globales difieren; la muestra es exploratoria y no demuestra superioridad estadística.']
    if m.get('parent_directory'):
        lines += ['', '## Continuidad y comparación', '',
            f"Se continuaron {m['initial_proxy_games']} episodios previos del proxy y {m['initial_response_games']} de la respuesta. Se importaron {m['proxy_replay_imported']} objetivos anteriores del proxy. No se reutilizaron objetivos de respuesta antiguos: correspondían al proxy anterior.", '',
            'El piloto anterior obtuvo v3 3/6/3 y respuesta fija/adaptativa 5/4/3, pero usó otras semillas y otro proxy. No comparar directamente sus porcentajes con estos para atribuir mejoras al entrenamiento. El control contemporáneo v3 y la comparación fija/adaptativa comparten rivales y semillas dentro de esta corrida.', '',
            'No se añadieron capas ni se escogieron checkpoints por victorias finales. Cada etapa publica su último checkpoint físicamente válido. Los pesos originales y el archivo del piloto previo se conservan.']
    lines += ['', '## Sensibilidad a la temperatura', '',
        'Diagnóstico posterior en hasta 128 estados de entrenamiento; no es validación independiente ni demuestra calibración. Se compara la política en el mismo estado con τ=1 y τ=8. La variación total mide cuánto cambia la distribución (0: idéntica; 1: soportes separados).', '',
        '| Modelo | Variación total media | Estados con distinta acción argmax |', '|---|---:|---:|']
    for name, g in diagnostic['models'].items():
        lines.append(f"| {name} | {g['mean_total_variation_tau1_tau8']:.6f} | {g['different_argmax']} / {g['observations']} |")
    (output / 'RESULTADOS.md').write_text('\n'.join(lines) + '\n')
    return summary


def validate_oracle(source):
    m = json.loads((source / 'run.json').read_text())
    if not m['complete'] or m['status'] != 'measured' or not m.get('evaluation_only'):
        raise ValueError('Diagnostic is not a complete frozen evaluation')
    if any(m[k] != 0 for k in ['proxy_attempts', 'response_attempts', 'proxy_accepted', 'response_accepted', 'target_rows']):
        raise ValueError('Diagnostic must not train')
    for role in ['proxy', 'response']:
        data = (source / f'{role}-frozen.txt').read_bytes()
        if data != (source / f'initial-{role}.txt').read_bytes():
            raise ValueError('Diagnostic changed weights')
        digest = hashlib.sha256(data).hexdigest()
        if digest != m[role + '_sha256'] or digest != m['parent_' + role + '_sha256']:
            raise ValueError('Diagnostic provenance mismatch')
        lines = data.decode().splitlines()
        if lines[:2] != ['GangFightAlbatross-v1', '25 16 16'] or len(lines[3:]) != 705:
            raise ValueError('Wrong model format')
        if int(lines[2].split()[1]) != m['initial_' + role + '_games']:
            raise ValueError('Diagnostic changed training counter')
        if any(not math.isfinite(float(x)) for x in lines[3:]):
            raise ValueError('Non-finite weights')
    if hashlib.sha256((source / 'source-frozen.txt').read_bytes()).hexdigest() != m['source_sha256']:
        raise ValueError('Wrong v3 source')
    records = rows(source / 'rounds.jsonl')
    if len(records) != 96 or m['evaluated'] != 96 or m['evaluation_rounds'] != 96:
        raise ValueError('Incomplete diagnostic pairing')
    for i, r in enumerate(records):
        v = r['metrics']
        expected = ('evaluation', i, ['fixed', 'adaptive', 'oracle'][i // 32],
                    ['proxy-tau1', 'proxy-tau8'][i % 32 // 16], 1 if i % 32 < 16 else 8, 65001 + i % 16 // 2, i % 2)
        if (r['phase'], r['index'], r['variant'], r['opponent'], r['true_temperature'], v['seed'], v['seat']) != expected:
            raise ValueError('Diagnostic schedule mismatch')
        if any(v[k] != 0 for k in ['albatross_examples', 'oracle_evaluations', 'gate_failures', 'budget_fallbacks', 'solver_failures']):
            raise ValueError('Unexpected training, search, or fallback')
        if not 0 <= v['conditioned_action_disagreements'] <= v['decisions']:
            raise ValueError('Wrong action comparison count')
        if r['variant'] == 'oracle' and (v['final_temperature'] != r['true_temperature'] or v['temperature_absolute_error'] != 0 or
                abs(v['temperature_sum'] - v['decisions'] * r['true_temperature']) > .001):
            raise ValueError('Oracle did not use true temperature')
        if r['variant'] == 'fixed' and (v['final_temperature'] != 5 or v['conditioned_action_disagreements'] != 0):
            raise ValueError('Fixed variant changed its temperature')
    return m, records


def collect_oracle(source, output):
    m, records = validate_oracle(source)
    summary = summarize(records)
    for g in summary:
        values = [r['metrics'] for r in records if (r['variant'], r['opponent']) == (g['variant'], g['opponent'])]
        g['decisions'] = sum(v['decisions'] for v in values)
        g['temperature_mae_per_decision'] = sum(v['temperature_absolute_error'] for v in values) / g['decisions']
        g['action_disagreements_with_fixed'] = sum(v['conditioned_action_disagreements'] for v in values)
    by_pair = {(r['variant'], r['opponent'], r['metrics']['seed'], r['metrics']['seat']): r for r in records}
    score = lambda r: 1 if r['metrics']['winner'] == 0 else .5 if r['metrics']['winner'] == -1 else 0
    comparisons = {}
    for variant in ['adaptive', 'oracle']:
        differences = [score(r) - score(by_pair['fixed', r['opponent'], r['metrics']['seed'], r['metrics']['seat']])
                       for r in records if r['variant'] == variant]
        comparisons[variant] = dict(better=sum(d > 0 for d in differences), worse=sum(d < 0 for d in differences),
            equal=sum(d == 0 for d in differences), mean_score_delta=sum(differences) / len(differences))
    output.mkdir(parents=True, exist_ok=True)
    for name in ['run.json', 'rounds.jsonl', 'source-frozen.txt', 'initial-proxy.txt', 'initial-response.txt', 'proxy-frozen.txt', 'response-frozen.txt']:
        shutil.copy2(source / name, output / name)
    shutil.copy2(Path(__file__).with_name('albatross-oracle-protocol.json'), output / 'protocol.json')
    (output / 'analysis.json').write_text(json.dumps(dict(groups=summary, paired_vs_fixed=comparisons), indent=2) + '\n')
    lines = ['# Diagnóstico de Albatross con temperatura verdadera', '',
        f"96 duelos de 20 segundos como máximo, ocho semillas nuevas y ambas posiciones. Unity {m['unity_version']}, {m['processor']}; duración de reloj {m['wall_seconds']:.1f} s.", '',
        'Se reutilizan sin actualizar los pesos de la continuación v2: 24 episodios previos por red. No se entrena ni se hace búsqueda; todos los actores eligen argmax. Fija usa τ=5, adaptativa estima a partir de acciones completadas y oracle recibe la temperatura verdadera del proxy.', '',
        '| Variante | Rival | Victorias / derrotas / empates | Error medio τ | Acciones distintas de fija / decisiones | NLL por acción |',
        '|---|---|---|---:|---:|---:|']
    for g in summary:
        lines.append(f"| {g['variant']} | {g['opponent']} | {g['wins']} / {g['losses']} / {g['draws']} | {g['temperature_mae_per_decision']:.3f} | {g['action_disagreements_with_fixed']} / {g['decisions']} | {g['nll']:.4f} |")
    lines += ['', 'Totales (victorias / derrotas / empates): ' + '; '.join(
        f"{variant}: " + ' / '.join(str(sum(g[k] for g in summary if g['variant'] == variant)) for k in ['wins', 'losses', 'draws'])
        for variant in ['fixed', 'adaptive', 'oracle']) + '.']
    lines += ['', '## Comparación emparejada frente a fija', '',
        'Cada par comparte rival, semilla y posición. Puntuación: victoria 1, empate 0.5, derrota 0. Los estados pueden divergir al elegir otras acciones; la NLL se mide en las trayectorias de cada variante.', '']
    for variant, g in comparisons.items():
        lines.append(f"{variant}: mejor en {g['better']}, peor en {g['worse']}, igual en {g['equal']} duelos; diferencia media de puntuación {g['mean_score_delta']:+.4f}.")
    oracle_decisions = sum(g['decisions'] for g in summary if g['variant'] == 'oracle')
    oracle_changes = sum(g['action_disagreements_with_fixed'] for g in summary if g['variant'] == 'oracle')
    lines += ['', f"Con temperatura verdadera, la acción argmax difiere de la respuesta fija en {oracle_changes}/{oracle_decisions} estados visitados ({100 * oracle_changes / oracle_decisions:.2f}%). Una sensibilidad de acciones tan pequeña limita la utilidad práctica de corregir solamente el estimador en este protocolo."]
    lines += ['', '## Alcance', '',
        'La temperatura verdadera es información privilegiada de diagnóstico. Oracle no es un oponente desplegable ni una cota superior garantizada: una respuesta aprendida imperfecta puede rendir peor incluso con información correcta. Los rivales frozen-v3 se excluyen porque no tienen temperatura verdadera definida.', '',
        'Si oracle no muestra ventaja frente a fija, este ensayo no respalda atribuir el problema solo al estimador. Deben revisarse la sensibilidad de la respuesta y los objetivos de entrenamiento. Un resultado positivo tampoco demostraría por sí solo que el estimador sea la única limitación.', '',
        'Los desacuerdos de acciones se calculan comparando las políticas en el mismo estado visitado por cada variante; no son la fracción de acciones distintas entre trayectorias alineadas. Ocho semillas siguen siendo pocas para conclusiones fuertes.', '',
        'Las sumas de comprobación verifican que proxy, respuesta y contadores de entrenamiento permanecieron idénticos a sus archivos iniciales. No hubo búsqueda, así que los contadores de reconstrucción en cero no constituyen una nueva prueba de fidelidad del replay. El perfil físico se mantiene igual al de la continuación anterior.', '',
        'Los resultados previos usaron otras semillas: comparar únicamente variantes de esta corrida. El protocolo se conserva en `protocol.json`, las rondas en `rounds.jsonl` y las métricas agregadas en `analysis.json`.']
    (output / 'RESULTADOS.md').write_text('\n'.join(lines) + '\n')
    return summary, comparisons


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--oracle', action='store_true', help='Validate and archive the frozen true-temperature diagnostic')
    a = p.parse_args()
    print(json.dumps((collect_oracle if a.oracle else collect)(a.source, a.output), indent=2))
