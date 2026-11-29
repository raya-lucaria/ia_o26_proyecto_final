"""Report only a completed, model-verified Unity MiniZero matrix."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import random
import statistics


def outcome_score(record):
    return 1.0 if record['winner'] == 0 else 0.0 if record['winner'] > 0 else .5


def paired_delta(network, search):
    def keyed(records):
        return {(r['seed'], r['seat_offset']): outcome_score(r) for r in records}
    first, second = keyed(network), keyed(search)
    if first.keys() != second.keys():
        raise ValueError('The ablations have different seeds/seats.')
    pairs = defaultdict(list)
    for key in first:
        pairs[key[0]].append(second[key] - first[key])
    if any(len(pair) != 2 for pair in pairs.values()):
        raise ValueError('Expected two seats per seed.')
    means = [statistics.mean(pair) for pair in pairs.values()]
    rng = random.Random(41)
    bootstrap = sorted(statistics.mean(rng.choices(means, k=len(means))) for _ in range(5000))
    return dict(delta_score=statistics.mean(means), paired_bootstrap_95=[bootstrap[125], bootstrap[4875]])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory', type=Path)
    args = cli.parse_args()
    matrix = json.loads((args.directory / 'matrix.json').read_text())
    if matrix['domain'] not in {'unity-physx-v1', 'unity-editor-physx-v1'} or len(matrix['summary']) != 12:
        raise ValueError('Need a complete twelve-cell Unity matrix.')
    rounds = {}
    domain = matrix['domain']
    rows = ['# MiniZero v1: medición en la física real de Unity', '',
            f'Ámbito: `{domain}`. Pesos congelados; 1v1; ventilador 0; 30 s por ronda; dos asientos por semilla.',
            'G = victorias, P = derrotas, E = doble eliminación, T = límite de tiempo.', '',
            '| Método | Rival | G / P / E / T | Victorias | Selección media / p95 (ms) |',
            '|---|---|---:|---:|---:|']
    for summary in matrix['summary']:
        mode, rival = summary['roles']
        directory = args.directory / f'{mode}-vs-{rival}'
        rounds[mode, rival] = json.loads((directory / 'rounds.json').read_text())
        latencies = []
        for path in directory.glob('round-*.jsonl'):
            with path.open() as stream:
                for line in stream:
                    event = json.loads(line)
                    if event['type'] == 'minizero_decision' and event['slot'] == 0:
                        latencies.append(event['milliseconds'])
        if not latencies and (directory / 'telemetry.json').is_file():
            latencies = json.loads((directory / 'telemetry.json').read_text())['selection_latency_ms']
        if not latencies and (directory / 'summary.json').is_file():
            raw = Path(matrix.get('raw_events_directory', ''))
            if not raw.is_absolute():
                raw = Path(__file__).resolve().parents[2] / raw
            for path in (raw / directory.name).glob('round-*.jsonl'):
                for line in path.read_text().splitlines():
                    event = json.loads(line)
                    if event['type'] == 'minizero_decision' and event['slot'] == 0:
                        latencies.append(event['milliseconds'])
        if not latencies or summary['minizero_model_hashes'] != [matrix['model_sha256']]:
            raise ValueError('Missing telemetry or mismatched weights.')
        latencies.sort()
        mean = statistics.mean(latencies)
        p95 = latencies[min(len(latencies) - 1, int(.95 * len(latencies)))]
        summary['selection_mean_ms'] = mean
        summary['selection_p95_ms'] = p95
        rows.append(f"| {mode} | {rival} | {summary['wins']} / {summary['losses']} / {summary['draws']} / {summary['timeouts']} | {summary['win_rate']:.1%} | {f'{mean:.3f}' if mean >= .0005 else '<0.001'} / {f'{p95:.3f}' if p95 >= .0005 else '<0.001'} |")
    rows += ['', '## Efecto de la búsqueda sobre la misma red', '',
             'Diferencia del score (G=1, E/T=0,5, P=0): búsqueda menos red sola. Bootstrap de 5000 remuestreos de semillas completas, conservando ambos asientos.', '',
             '| Rival | Diferencia de score | Intervalo pareado exploratorio del 95 % |',
             '|---|---:|---:|']
    comparisons = {}
    for rival in ('passive', 'random', 'chase', 'edge'):
        difference = paired_delta(rounds['minizero-policy', rival], rounds['minizero', rival])
        comparisons[rival] = difference
        lo, hi = difference['paired_bootstrap_95']
        rows.append(f"| {rival} | {difference['delta_score']:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
    rows += ['', '## Qué acciones tomó', '',
             '| Método | Decisiones quieto | Decisiones totales | Quieto | Impactos de ataques propios |',
             '|---|---:|---:|---:|---:|']
    action_stats = {}
    for mode in ('minizero-random', 'minizero-policy', 'minizero'):
        idle = total = hits = 0
        for rival in ('passive', 'random', 'chase', 'edge'):
            data = json.loads((args.directory / f'{mode}-vs-{rival}' / 'telemetry.json').read_text())
            idle += data['action_counts'].get('0', 0)
            total += sum(data['action_counts'].values())
            hits += data['own_attack_hits']
        action_stats[mode] = dict(idle_rate=idle/total, hits=hits)
        rows.append(f"| {mode} | {idle} | {total} | {idle/total:.1%} | {hits} |")
    if all(action_stats[mode]['idle_rate'] > .9 for mode in ('minizero-policy', 'minizero')):
        rows += ['', 'La red eligió casi siempre quedarse quieta. Ganar contra el bot aleatorio no demuestra una estrategia ofensiva: ese rival se expulsa con frecuencia.']
    if all(action_stats[mode]['hits'] == 0 for mode in ('minizero-policy', 'minizero')):
        rows += ['La red y la búsqueda registraron cero impactos de ataques propios; pueden existir contactos o agarres acreditados como expulsiones.']
    totals = {mode: sum(cell['wins'] for cell in matrix['summary'] if cell['roles'][0] == mode)
              for mode in ('minizero-random', 'minizero-policy', 'minizero')}
    rounds_per_method = 4 * matrix['rounds_per_cell']
    rows += [f"En {rounds_per_method} rondas por método, las macros aleatorias ganaron {totals['minizero-random']}, la red sola {totals['minizero-policy']} y la búsqueda {totals['minizero']}. No se ajustaron los pesos después de observar este conjunto.", '',
             'La selección cronometra búsqueda/red/elección de macro. Excluye captura de observaciones, física y escritura del registro. No equivale a FPS ni a latencia total del juego.',
             'El muestreo inicial es pequeño: 20 semillas por rival. No se atribuye superioridad general a partir de este piloto.',
             'Las caídas propias, máximos de latencia, decisiones >200 ms y los hashes están en los JSON por celda y matrix.json.',
             'Estos resultados pertenecen a PhysX; los resultados del modelo simplificado se conservan en otra carpeta.', '']
    (args.directory / 'RESULTADOS.md').write_text('\n'.join(rows))
    (args.directory / 'analysis.json').write_text(json.dumps(dict(domain=domain, comparisons=comparisons, measured_cells=matrix['summary']), indent=2) + '\n')
    print(args.directory / 'RESULTADOS.md')


if __name__ == '__main__':
    main()
