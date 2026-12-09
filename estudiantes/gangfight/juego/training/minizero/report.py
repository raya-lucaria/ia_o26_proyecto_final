"""Summarize measured surrogate rounds, paired by seed; never labels them Unity results."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import random
import statistics


def paired_interval(records, repetitions=2000):
    clusters = defaultdict(list)
    for record in records:
        clusters[record['seed']].append((float(record['outcome']) + 1) / 2)
    if any(len(pair) != 2 for pair in clusters.values()):
        raise ValueError('Every evaluation seed must have exactly two seats.')
    means = [statistics.mean(pair) for pair in clusters.values()]
    rng = random.Random(1234)
    boot = sorted(statistics.mean(rng.choices(means, k=len(means))) for _ in range(repetitions))
    return [boot[int(.025 * repetitions)], boot[int(.975 * repetitions)]]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory', type=Path)
    args = cli.parse_args()
    directory = args.directory
    grouped = defaultdict(list)
    with (directory / 'rounds.csv').open() as stream:
        for row in csv.DictReader(stream):
            if row['domain'] != 'surrogate-v1':
                raise ValueError('This report only accepts surrogate-v1 observations.')
            grouped[row['mode'], row['opponent']].append(row)
    summary = []
    for (mode, rival), rows in grouped.items():
        wins = sum(float(r['outcome']) > 0 for r in rows)
        losses = sum(float(r['outcome']) < 0 for r in rows)
        decisions = sum(int(r['decisions']) for r in rows)
        summary.append(dict(mode=mode, opponent=rival, rounds=len(rows), wins=wins, losses=losses,
                            draws_or_timeouts=len(rows)-wins-losses, win_rate=wins/len(rows),
                            score=(wins + .5*(len(rows)-wins-losses))/len(rows),
                            paired_seed_bootstrap_score_95=paired_interval(rows),
                            mean_decision_ms=sum(float(r['total_ms']) for r in rows)/decisions,
                            max_decision_ms=max(float(r['max_ms']) for r in rows)))
    root = Path(__file__).resolve().parents[2]
    sources = sorted((root / 'Assets/GangFight/Runtime/MiniZero').glob('*.cs'))
    payload = dict(domain='surrogate-v1', unity_results=False,
                   model_sha256=hashlib.sha256((directory / 'frozen-model.txt').read_bytes()).hexdigest(),
                   source_sha256={str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                   settings=(directory / 'settings.txt').read_text(), summary=summary)
    (directory / 'summary.json').write_text(json.dumps(payload, indent=2) + '\n')
    lines = ['# Medición inicial: modelo simplificado', '',
             'Estos resultados corresponden únicamente a `surrogate-v1`. No son victorias medidas en Unity.', '',
             '| Método | Rival simplificado | G / P / E-tiempo | Decisión media (ms) |',
             '|---|---|---:|---:|']
    for r in summary:
        lines.append(f"| {r['mode']} | {r['opponent']} | {r['wins']} / {r['losses']} / {r['draws_or_timeouts']} | {r['mean_decision_ms']:.4f} |")
    lines += ['', 'Los rivales chase y edge de este modelo son aproximaciones; no son los bots de Unity.',
              'Pesos congelados y hashes de fuentes en summary.json. Intervalos del score por bootstrap de semillas pareadas; son exploratorios con 20 pares por celda.',
              'E-tiempo agrupa doble caída y límite de 30 segundos. No se cuenta como victoria.',
              'La latencia se midió con Mono en CPU y no representa el costo del Editor ni de PhysX.', '']
    (directory / 'RESULTADOS.md').write_text('\n'.join(lines))
    print(directory / 'RESULTADOS.md')


if __name__ == '__main__':
    main()
