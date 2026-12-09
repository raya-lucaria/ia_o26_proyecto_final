"""Check repeated continuations and confirmation on separate Monte Carlo draws."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import shutil
import statistics

_spec = importlib.util.spec_from_file_location('replication_base', Path(__file__).with_name('collect_replanning.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)


def sample_view(root, indices):
    if not indices or any(i < 0 or i >= root['continuation_samples'] for i in indices):
        raise ValueError('Invalid continuation sample selection')
    result = dict(root)
    raw = root['payoff_samples']
    result['payoffs'] = [sum(raw[r * 512 + i] for r in indices) / len(indices) for i in range(512)]
    return result


def argmax_pair(root):
    return tuple(max(range(16), key=base.policy(root, t).__getitem__) for t in range(2))


def cross_regret(root, actions):
    a, b = actions
    low, high = base.utilities(root, 0), base.utilities(root, 1)
    return low[a] - low[b] + high[b] - high[a]


def confirmation(roots, select_indices, check_indices):
    if set(select_indices) & set(check_indices):
        raise ValueError('Monte Carlo selection and checking samples must be disjoint')
    details = []
    for root in roots:
        selected = sample_view(root, select_indices)
        checked = sample_view(root, check_indices)
        actions = argmax_pair(selected)
        margin = cross_regret(selected, actions)
        checking_margin = cross_regret(checked, actions)
        per_replica = [cross_regret(sample_view(root, [r]), actions) for r in check_indices]
        se = statistics.stdev(per_replica) / math.sqrt(len(per_replica)) if len(per_replica) > 1 else None
        details.append(dict(seed=root['seed'], seat=root['seat'], tick=root['tick'], selected_actions=actions,
            selection_switch=actions[0] != actions[1], selection_margin=margin, checking_margin=checking_margin,
            checking_margin_mc_se=se, selection_robust=actions[0] != actions[1] and margin >= .005,
            utility_confirmed=actions[0] != actions[1] and margin >= .005 and checking_margin >= .005,
            checking_sample_margins=per_replica,
            all_checking_samples_support=actions[0] != actions[1] and margin >= .005 and all(x >= .005 for x in per_replica),
            exact_action_pair_agreement=actions == argmax_pair(checked)))
    return dict(states=len(roots), selected_switches=sum(d['selection_switch'] for d in details),
        selected_robust_switches=sum(d['selection_robust'] for d in details),
        utility_confirmed_switches=sum(d['utility_confirmed'] for d in details),
        all_checking_samples_support_switches=sum(d['all_checking_samples_support'] for d in details),
        exact_pair_agreements=sum(d['exact_action_pair_agreement'] for d in details), details=details)


def noise_summary(roots):
    sd = []
    agreements = []
    for root in roots:
        n = root['continuation_samples']
        raw = root['payoff_samples']
        sd.extend(statistics.stdev([raw[r * 512 + i] for r in range(n)]) for i in range(512))
        mean_actions = argmax_pair(root)
        for t in range(2):
            agreements.append(sum(argmax_pair(sample_view(root, [r]))[t] == mean_actions[t] for r in range(n)) / n)
    return dict(mean_cell_mc_sd=statistics.mean(sd) if sd else None,
                mean_cell_mc_se=statistics.mean(sd) / 2 if sd else None,
                mean_single_sample_argmax_agreement_with_mean=statistics.mean(agreements) if agreements else None)


def validate(source):
    m, records, roots, grouped = base.validate(source)
    if m.get('continuation_samples') != 4:
        raise ValueError('This replication protocol requires four samples')
    for root in roots:
        expected = 1 if root['continuation_mode'] == 'hold' else 4
        if root.get('continuation_samples') != expected:
            raise ValueError('Root continuation count differs from protocol')
    return m, records, roots, grouped


def collect(source, output, pilot):
    m, records, roots, grouped = validate(source)
    pilot_manifest, pilot_records, pilot_roots, pilot_grouped = base.validate(pilot)
    if any(m[k] != pilot_manifest[k] for k in ['source_sha256', 'proxy_sha256', 'parent_response_sha256']):
        raise ValueError('Replication changed frozen models relative to pilot')
    pilot_index = {(r['seed'], r['seat'], r['tick'], r['continuation_mode']): r for r in pilot_roots}
    alignment = []
    old_confirmation = []
    for root in roots:
        key = root['seed'], root['seat'], root['tick'], root['continuation_mode']
        if key not in pilot_index:
            continue
        old = pilot_index[key]
        drift = max(abs(a - b) for a, b in zip(root['features'] + root['opponent_features'], old['features'] + old['opponent_features']))
        first = root['payoffs'] if root['continuation_mode'] == 'hold' else root['payoff_samples'][:512]
        differences = [abs(a - b) for a, b in zip(first, old['payoffs'])]
        alignment.append(dict(seed=root['seed'], seat=root['seat'], tick=root['tick'], mode=root['continuation_mode'],
                              max_feature_drift=drift, max_payoff_drift=max(differences), mean_payoff_drift=statistics.mean(differences)))
        if root['continuation_mode'] == 'replan' and drift <= .0001:
            actions = argmax_pair(old)
            independent = sample_view(root, [1, 2, 3])
            old_confirmation.append(dict(seed=root['seed'], seat=root['seat'], tick=root['tick'], split=root['split'],
                original_actions=actions, original_switch=actions[0] != actions[1], original_margin=cross_regret(old, actions),
                new_sample_margin=cross_regret(independent, actions),
                utility_confirmed=actions[0] != actions[1] and cross_regret(old, actions) >= .005 and cross_regret(independent, actions) >= .005,
                new_sample_margins=[cross_regret(sample_view(root, [r]), actions) for r in [1, 2, 3]],
                each_new_sample_supports=actions[0] != actions[1] and cross_regret(old, actions) >= .005 and
                    all(cross_regret(sample_view(root, [r]), actions) >= .005 for r in [1, 2, 3]),
                exact_action_pair_agreement=actions == argmax_pair(independent)))
    summary = {}
    for split in ['train', 'validation']:
        subset = [r for r in roots if r['split'] == split and r['continuation_mode'] == 'replan']
        held = [r for r in roots if r['split'] == split and r['continuation_mode'] == 'hold']
        old_cases = [r for r in old_confirmation if r['split'] == split]
        summary[split] = dict(states=len(subset), hold=base.signal(held),
            rerun_sample0=base.signal([sample_view(r, [0]) for r in subset]),
            new_samples1_to3=base.signal([sample_view(r, [1, 2, 3]) for r in subset]),
            mean4=base.signal(subset), single_to_new3=confirmation(subset, [0], [1, 2, 3]),
            bank_a_to_b=confirmation(subset, [0, 1], [2, 3]), noise=noise_summary(subset),
            pilot_matched_states=len(old_cases), pilot_original_switches=sum(r['original_switch'] for r in old_cases),
            pilot_utility_confirmed_switches=sum(r['utility_confirmed'] for r in old_cases),
            pilot_each_new_sample_supports=sum(r['each_new_sample_supports'] for r in old_cases))
    analysis = dict(summary=summary, alignment=alignment, original_pilot_confirmation=old_confirmation,
                    cohort_keys_equal=set(grouped) == set(pilot_grouped),
                    max_feature_drift=max((r['max_feature_drift'] for r in alignment), default=None),
                    max_sample0_payoff_drift=max((r['max_payoff_drift'] for r in alignment if r['mode'] == 'replan'), default=None),
                    note='Reused state cohort, not fresh model validation; four samples give limited Monte Carlo precision. Utility confirmation is not necessarily exact argmax replication.')
    output.mkdir(parents=True, exist_ok=True)
    for name in ['run.json', 'roots.jsonl', 'rounds.jsonl', 'source-frozen.txt', 'proxy-frozen.txt', 'initial-response.txt']:
        shutil.copy2(source / name, output / name)
    shutil.copy2(Path(__file__).with_name('albatross-replication-protocol.json'), output / 'protocol.json')
    (output / 'analysis.json').write_text(json.dumps(analysis, indent=2) + '\n')
    lines = ['# Repetición de continuaciones Albatross', '',
        f"Cuatro continuaciones por temperatura y combinación inicial, sobre la cohorte del piloto. {m['accepted_episodes']}/12 episodios aceptados, {len(grouped)} estados físicos. Duración: {m['wall_seconds']:.1f} s. Sin entrenamiento ni promoción de modelos.", '',
        f"Ramas físicas: {sum(r['metrics']['oracle_evaluations'] for r in records)}. Comprobaciones del prefijo: {sum(r['metrics']['continuation_prefix_checks'] for r in records)}. La macro inicial común dura 0.2 s y el horizonte 1.2 s; después se consulta de nuevo a las políticas congeladas cada 0.2 s.", '',
        'Las temperaturas 0/10 comparten la misma semilla por combinación y réplica; cada réplica añade 104729 a la semilla anterior. Se guardan las cuatro matrices muestreadas por temperatura. Primero se promedian utilidades y después se calcula la respuesta softmax: no se promedian las políticas objetivo.', '',
        '## Qué persiste al repetir', '',
        '| Cohorte | Estados | Macro fija: cambia acción | Muestra 0 repetida | Media de 4 | Margen confirmado en media 1–3 | Respaldado por cada muestra 1–3 | Banco A: cambios robustos | Confirmados en banco B |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for split, g in summary.items():
        lines.append(f"| {split} | {g['states']} | {g['hold']['changed_actions']} | {g['rerun_sample0']['changed_actions']} | {g['mean4']['changed_actions']} | {g['single_to_new3']['utility_confirmed_switches']} / {g['single_to_new3']['selected_robust_switches']} | {g['single_to_new3']['all_checking_samples_support_switches']} | {g['bank_a_to_b']['selected_robust_switches']} | {g['bank_a_to_b']['utility_confirmed_switches']} |")
    lines += ['', 'Se eligen dos acciones en la muestra 0 o en el banco A (muestras 0–1). Se evalúa la misma pareja en muestras que no participaron en elegirla: 1–3 o banco B (2–3). Se confirma utilidad si cambia la acción y el margen cruzado alcanza 0.005 tanto en selección como en comprobación. La confirmación de utilidad no exige que la pareja siga siendo el argmax exacto.', '',
              '## Alineación con el piloto', '',
              f"Mismas claves de estados: {analysis['cohort_keys_equal']}. Máximo cambio en características: {analysis['max_feature_drift']}. Máxima diferencia de utilidad entre la muestra 0 repetida y el piloto: {analysis['max_sample0_payoff_drift']}.", '']
    for split, g in summary.items():
        lines.append(f"{split}: se alinearon {g['pilot_matched_states']} estados; de {g['pilot_original_switches']} cambios de acción originales, {g['pilot_utility_confirmed_switches']} conservan margen de utilidad ≥0.005 en la media de las tres muestras nuevas y {g['pilot_each_new_sample_supports']} reciben ese respaldo en cada muestra nueva por separado.")
    lines += ['', '## Variabilidad de Monte Carlo', '']
    for split, g in summary.items():
        noise = g['noise']
        lines.append(f"{split}: desviación estándar media por celda {noise['mean_cell_mc_sd']}; error estándar medio de la media de cuatro {noise['mean_cell_mc_se']}; coincidencia media de argmax individual con argmax promedio {noise['mean_single_sample_argmax_agreement_with_mean']}.")
    retained = summary['validation']
    lines += ['', '## Interpretación de la repetición', '',
        f"En los {retained['states']} estados de la cohorte originalmente retenida, el promedio de cuatro conserva cambios de mejor acción en {retained['mean4']['changed_actions']} casos. De los {retained['pilot_original_switches']} cambios del piloto, {retained['pilot_utility_confirmed_switches']} mantienen ventaja en la media de las tres muestras nuevas y {retained['pilot_each_new_sample_supports']} en cada muestra nueva por separado.", '',
        f"La selección con el banco A produjo {retained['bank_a_to_b']['selected_robust_switches']} cambios con margen; {retained['bank_a_to_b']['utility_confirmed_switches']} conservaron ese margen en el banco B. El recuento de cambios de argmax por sí solo no mide estabilidad.", '',
        'Hay señal parcial de adaptación y variabilidad importante. La pasada de una muestra no bastaba para justificar un entrenamiento automático. Esta repetición conserva evidencia útil y una estimación de ruido; no acredita mejora de victorias ni elimina la necesidad de más precisión y de datos de validación nuevos antes de seleccionar una política.']
    lines += ['', 'Estos resúmenes son descriptivos y no corrigen la selección entre 16 acciones. Cuatro muestras siguen siendo pocas; no constituyen una prueba estadística de superioridad.', '',
        '## Alcance', '',
        'Se repiten los mismos estados para estudiar ruido; la cohorte anteriormente retenida ya fue inspeccionada y no es una nueva evaluación de generalización. Las muestras 1–3 y el banco B sí aportan nuevas semillas de continuación para comprobar decisiones seleccionadas sin ellas. Los cambios físicos numéricos entre corridas se muestran en la alineación.', '',
        'No se entrenó otra red, no se midieron victorias finales y no se sustituyó el rival jugable. La comparación modifica la continuación de ambos agentes y sigue usando un crítico aproximado. Los pesos, el control de replay y la separación original de cohortes se conservan. Antes de seleccionar una nueva política se necesitan validación y evaluación con semillas de entorno nuevas.', '',
        f"Fallos de reconstrucción/prefijo: {m['gate_failures']}; presupuestos agotados: {m['budget_fallbacks']}. El presupuesto activo por estado es 360 segundos y el Editor cede control después de cada rama. Las muestras individuales y los detalles por estado están en `roots.jsonl` y `analysis.json`."]
    (output / 'RESULTADOS.md').write_text('\n'.join(lines) + '\n')
    return analysis


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--pilot', type=Path, default=Path('training/minizero/albatross-replanning-v1'))
    args = p.parse_args()
    print(json.dumps(collect(args.source, args.output, args.pilot), indent=2))
