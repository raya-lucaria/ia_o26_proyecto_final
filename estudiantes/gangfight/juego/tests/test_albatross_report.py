import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('albatross_report', ROOT / 'training/minizero/collect_albatross.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class AlbatrossReportTest(unittest.TestCase):
    def test_oracle_diagnostic_is_frozen_and_uses_true_temperature(self):
        archive = ROOT / 'training/minizero/albatross-oracle-v1'
        parent = ROOT / 'training/minizero/albatross-continuation-v2'
        m, records = report.validate_oracle(archive)
        self.assertEqual(len(records), 96)
        self.assertEqual(m['target_rows'], 0)
        self.assertEqual(m['initial_proxy_games'], 24)
        self.assertEqual(m['initial_response_games'], 24)
        for role in ['proxy', 'response']:
            self.assertEqual((archive / f'{role}-frozen.txt').read_bytes(), (parent / f'{role}-frozen.txt').read_bytes())
        oracle = [r for r in records if r['variant'] == 'oracle']
        self.assertEqual(len(oracle), 32)
        self.assertTrue(all(r['metrics']['temperature_absolute_error'] == 0 for r in oracle))
        self.assertEqual(sum(r['metrics']['winner'] == 0 for r in oracle), 18)
        self.assertEqual(sum(r['metrics']['conditioned_action_disagreements'] for r in oracle), 7)

    def test_oracle_temperature_corruption_is_rejected(self):
        import json
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'archive'
            shutil.copytree(ROOT / 'training/minizero/albatross-oracle-v1', p)
            records = report.rows(p / 'rounds.jsonl')
            records[64]['metrics']['final_temperature'] = 5
            (p / 'rounds.jsonl').write_text('\n'.join(json.dumps(r) for r in records) + '\n')
            with self.assertRaisesRegex(ValueError, 'true temperature'):
                report.validate_oracle(p)

    def test_incomplete_run_cannot_publish_a_measured_archive(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            (source / 'run.json').write_text(json.dumps(dict(complete=False, status='running')))
            with self.assertRaisesRegex(ValueError, 'not completed'):
                report.validate(source)

    def test_continuation_reserves_new_seeds_and_keeps_stages_balanced(self):
        import json
        p = json.loads((ROOT / 'training/minizero/albatross-continuation-protocol.json').read_text())
        previous = json.loads((ROOT / 'training/minizero/albatross-protocol.json').read_text())
        training = set()
        for stage in ['proxy', 'response']:
            config = p[stage]
            self.assertEqual(config['episodes'], 16)
            self.assertEqual([config['temperatures'].count(tau) for tau in [0, 2, 5, 10]], [4] * 4)
            current = set(range(config['seed_base'], config['seed_base'] + config['episodes']))
            self.assertFalse(training & current)
            training |= current
        final = set(p['evaluation']['seeds'])
        self.assertFalse(final & training)
        self.assertFalse(final & set(previous['evaluation']['seeds']))
        self.assertEqual(p['evaluation']['rounds'], len(final) * 2 * 3 * 3)

    def test_exported_network_temperature_feature_and_head_offsets(self):
        import math
        weights = [0.] * 705
        weights[24] = 1  # hidden[0] receives tau / 10
        weights[416] = 2  # action 0 receives hidden[0]
        weights[688 + 1] = .5  # action 1 bias
        p = report.predict_policy(weights, [0.] * 24, 0)
        q = report.predict_policy(weights, [0.] * 24, 10)
        self.assertAlmostEqual(p[1] / p[0], math.exp(.5))
        self.assertAlmostEqual(q[0] / q[2], math.exp(2 * math.tanh(1)))
        self.assertEqual(max(range(16), key=p.__getitem__), 1)
        self.assertEqual(max(range(16), key=q.__getitem__), 0)
        self.assertAlmostEqual(sum(q), 1)

    def test_continuous_utilities_allowed_but_invalid_targets_rejected(self):
        good = dict(features=[0.] * 24, policy=[1 / 16] * 16, result=.375, temperature=2., slot=0)
        report.validate_targets([good], 'response')
        for bad in [dict(good, result=float('nan')), dict(good, temperature=11),
                    dict(good, policy=[0.] * 16), dict(good, slot=1), dict(good, result=2)]:
            with self.assertRaises(ValueError):
                report.validate_targets([bad], 'response')
        report.validate_targets([dict(good, slot=1)], 'proxy')

    def test_predictive_nll_weights_actions_not_rounds(self):
        base = dict(winner=-1, decisions=2, temperature_sum=10, final_temperature=5,
                    own_falls=0, hits=0, selection_ms=4)
        records = [dict(phase='evaluation', variant='adaptive', opponent='proxy-tau1',
                        metrics=dict(base, observed_actions=n, opponent_nll=total))
                   for n, total in [(1, 1), (9, 27)]]
        g = report.summarize(records)[0]
        self.assertEqual(g['nll'], 2.8)
        self.assertEqual((g['wins'], g['losses'], g['draws']), (0, 0, 2))
        self.assertEqual(g['mean_temperature'], 5)

    def test_measured_archive_preserves_models_and_pairs(self):
        import hashlib
        archive = ROOT / 'training/minizero/albatross-pilot-v1'
        manifest, records = report.validate(archive)
        self.assertEqual((manifest['proxy_accepted'], manifest['response_accepted'], manifest['evaluated']), (8, 8, 36))
        self.assertEqual(manifest['target_rows'], 1117)
        resource = ROOT / 'Assets/GangFight/Resources/Policies/MiniZero/V3Selected.txt'
        self.assertEqual(hashlib.sha256(resource.read_bytes()).hexdigest(), manifest['source_sha256'])
        regression = records[0]['metrics']
        self.assertEqual((regression['seed'], regression['seat'], regression['oracle_evaluations'], regression['gate_failures']),
                         (270004, 1, 640, 0))
        self.assertEqual(regression['rival_grabs'], 4)
        self.assertTrue(any(s['result'] not in [-1, 0, 1] for s in report.rows(archive / 'proxy-targets.jsonl')))
        summary = report.summarize(records)
        self.assertEqual(sum(g['wins'] for g in summary if g['variant'] == 'adaptive'), 5)
        self.assertEqual(sum(g['wins'] for g in summary if g['variant'] == 'fixed'), 5)

    def test_continued_archive_has_actual_weight_updates_and_parent_provenance(self):
        import json
        archive = ROOT / 'training/minizero/albatross-continuation-v2'
        parent = ROOT / 'training/minizero/albatross-pilot-v1'
        m, records = report.validate(archive)
        self.assertEqual((m['proxy_attempts'], m['response_attempts'], m['evaluated']), (16, 16, 72))
        self.assertEqual(m['proxy_replay_imported'], 718)
        for role in ['proxy', 'response']:
            initial = (archive / f'initial-{role}.txt').read_bytes()
            self.assertEqual(initial, (parent / f'{role}-frozen.txt').read_bytes())
            final = (archive / f'{role}-frozen.txt').read_bytes()
            self.assertNotEqual(initial.splitlines()[3:], final.splitlines()[3:])
            self.assertEqual(int(final.decode().splitlines()[2].split()[1]), 8 + m[role + '_accepted'])
        observed = {r['metrics']['seed'] for r in records if r['phase'] == 'evaluation'}
        self.assertEqual(observed, {63001, 63002, 63003, 63004})
        d = json.loads((archive / 'conditioning.json').read_text())
        self.assertEqual(set(d['models']), {'initial-proxy', 'initial-response', 'proxy-frozen', 'response-frozen'})
        self.assertTrue(all(0 <= g['mean_total_variation_tau1_tau8'] <= 1 for g in d['models'].values()))


if __name__ == '__main__':
    unittest.main()
