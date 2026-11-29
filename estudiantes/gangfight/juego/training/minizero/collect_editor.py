"""Verify and collect a completed Play-mode Editor/PhysX run into a reportable matrix."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('evaluate', ROOT / 'training/evaluation/evaluate.py')
evaluation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluation)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory', type=Path)
    cli.add_argument('--archive', type=Path, help='Optional new directory with small, commit-ready summaries; raw events stay in results/.')
    args = cli.parse_args()
    metadata = json.loads((args.directory / 'editor-run.json').read_text())
    if not metadata['complete'] or metadata['completed_rounds'] != 480:
        raise ValueError('Editor measurement has not completed all 480 rounds.')
    model = ROOT / 'Assets/GangFight/Resources/Policies/MiniZero/Seed41.txt'
    if metadata['model_sha256'] != hashlib.sha256(model.read_bytes()).hexdigest():
        raise ValueError('Editor weights do not match the frozen model on disk.')
    cells = []
    for mode in ('minizero-random', 'minizero-policy', 'minizero'):
        for rival in ('passive', 'random', 'chase', 'edge'):
            directory = args.directory / f'{mode}-vs-{rival}'
            records = []
            latencies = []
            actions = Counter()
            own_hits = 0
            for number in range(40):
                events = evaluation.read_events(directory / f'round-{number:04d}.jsonl')
                record = evaluation.summarize_round(events, 9001 + number // 2, number % 2)
                for event in events:
                    if event['type'] == 'minizero_decision' and event['slot'] == 0:
                        latencies.append(event['milliseconds'])
                        actions[str(event['action'])] += 1
                    if event.get('slot') == 0 and event['type'].endswith('_hit'):
                        own_hits += 1
                if not record['minizero_decisions'] or record['minizero_model_hashes'] != [metadata['model_sha256']]:
                    raise ValueError('Missing decisions or changed model hash.')
                budgets = {e['simulations'] for e in events if e['type'] == 'minizero_decision'}
                if budgets != {32 if mode == 'minizero' else 0 if mode == 'minizero-policy' else -1}:
                    raise ValueError('Wrong search budget/ablation.')
                records.append(record)
            summary = dict(roles=[mode, rival], rounds=40, wins=sum(r['winner'] == 0 for r in records),
                           losses=sum(r['winner'] > 0 for r in records), draws=sum(r['outcome'] == 'draw' for r in records),
                           timeouts=sum(r['outcome'] == 'timeout' for r in records),
                           mean_seconds=sum(r['seconds'] for r in records)/40,
                           self_ejections=sum(r['learner_self_ejection'] for r in records),
                           minizero_decisions=sum(r['minizero_decisions'] for r in records),
                           minizero_total_ms=sum(r['minizero_total_ms'] for r in records),
                           minizero_max_ms=max(r['minizero_max_ms'] for r in records),
                           minizero_budget_overruns=sum(r['minizero_budget_overruns'] for r in records),
                           minizero_model_hashes=[metadata['model_sha256']])
            summary['win_rate'] = summary['wins']/40
            (directory / 'rounds.json').write_text(json.dumps(records, indent=2) + '\n')
            (directory / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
            (directory / 'telemetry.json').write_text(json.dumps(dict(selection_latency_ms=latencies,
                action_counts=dict(actions), own_attack_hits=own_hits), indent=2) + '\n')
            cells.append(summary)
    sources = [*sorted((ROOT / 'Assets/GangFight/Runtime').rglob('*.cs')),
               ROOT / 'Assets/GangFight/Editor/MiniZeroEditorBenchmark.cs', ROOT / 'ProjectSettings/DynamicsManager.asset']
    payload = dict(domain='unity-editor-physx-v1', execution='Editor Play mode, native PhysX collision callbacks, unrendered temporary arena',
                   model_sha256=metadata['model_sha256'], editor=metadata,
                   local_source_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                   raw_events_directory=str(args.directory), rounds_per_cell=40, evaluation_seed=9001,
                   simulations=32, physics_hz=50, controls_hz=25, macro_hz=5, summary=cells)
    (args.directory / 'matrix.json').write_text(json.dumps(payload, indent=2) + '\n')
    if args.archive:
        args.archive.mkdir(parents=True, exist_ok=False)
        for name in ('editor-run.json', 'matrix.json'):
            shutil.copy2(args.directory / name, args.archive / name)
        shutil.copy2(model, args.archive / 'frozen-model.txt')
        for mode, rival in (r['roles'] for r in cells):
            source = args.directory / f'{mode}-vs-{rival}'
            target = args.archive / source.name
            target.mkdir()
            for name in ('rounds.json', 'summary.json', 'telemetry.json'):
                shutil.copy2(source / name, target / name)
    print('MINIZERO_EDITOR_MATRIX_VERIFIED')


if __name__ == '__main__':
    main()
