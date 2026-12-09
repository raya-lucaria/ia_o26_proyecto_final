import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('replication_report', ROOT / 'training/minizero/collect_replication.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def root_from_utilities(values=None):
    values = values or [[[0.] * 16 for t in range(2)] for r in range(4)]
    raw = [values[r][t][a] for r in range(4) for t in range(2) for a in range(16) for b in range(16)]
    root = dict(seed=72001, seat=0, tick=100, split='train', continuation_mode='replan', continuation_samples=4,
                target_temperatures=[0, 10], features=[0.] * 24, opponent_features=[0.] * 24,
                payoff_samples=raw, payoffs=[sum(raw[r * 512 + i] for r in range(4)) / 4 for i in range(512)],
                proxy_policies=[1 / 16] * 32, target_policies=[], target_values=[])
    for t in range(2):
        p = report.base.policy(root, t)
        root['target_policies'] += p
        root['target_values'].append(sum(x * y for x, y in zip(p, report.base.utilities(root, t))))
    return root


class ReplicationReportTest(unittest.TestCase):
    def test_average_payoffs_before_computing_response_not_average_policies(self):
        v = [[[0.] * 16 for t in range(2)] for r in range(4)]
        for r in range(4):
            v[r][0][0] = 1 if r == 0 else -1
            v[r][0][1] = -v[r][0][0]
        root = root_from_utilities(v)
        report.base.validate_targets(root, [0.] * 705)
        p = report.base.policy(root, 0)
        average_policy = sum(report.base.policy(report.sample_view(root, [r]), 0)[1] for r in range(4)) / 4
        self.assertGreater(p[1], .9)
        self.assertLess(average_policy, .8)

    def test_new_samples_can_reverse_an_apparent_single_sample_switch(self):
        v = [[[0.] * 16 for t in range(2)] for r in range(4)]
        for r in range(4):
            v[r][0][0 if r == 0 else 1] = .8
            v[r][1][1 if r == 0 else 0] = .8
        result = report.confirmation([root_from_utilities(v)], [0], [1, 2, 3])
        self.assertEqual(result['selected_robust_switches'], 1)
        self.assertEqual(result['utility_confirmed_switches'], 0)
        self.assertLess(result['details'][0]['checking_margin'], 0)

    def test_utility_confirmation_is_distinct_from_exact_argmax_replication(self):
        v = [[[0.] * 16 for t in range(2)] for r in range(4)]
        v[0][0][0] = v[0][1][1] = 1
        for r in [1, 2, 3]:
            v[r][0][2] = v[r][1][3] = 1
            v[r][0][0] = v[r][1][1] = .8
        result = report.confirmation([root_from_utilities(v)], [0], [1, 2, 3])
        self.assertEqual(result['utility_confirmed_switches'], 1)
        self.assertEqual(result['exact_pair_agreements'], 0)

    def test_confirmation_cannot_reuse_selected_samples(self):
        with self.assertRaises(ValueError):
            report.confirmation([root_from_utilities()], [0, 1], [1, 2])

    def test_positive_average_does_not_hide_disagreeing_replicas(self):
        v = [[[0.] * 16 for t in range(2)] for r in range(4)]
        v[0][0][0] = v[0][1][1] = .8
        v[1][0][0] = v[1][1][1] = 1
        for r in [2, 3]:
            v[r][0][1] = v[r][1][0] = .2
        result = report.confirmation([root_from_utilities(v)], [0], [1, 2, 3])
        self.assertEqual(result['utility_confirmed_switches'], 1)
        self.assertEqual(result['all_checking_samples_support_switches'], 0)

    def test_raw_samples_must_reproduce_exported_mean(self):
        root = root_from_utilities()
        root['payoffs'][0] = .1
        with self.assertRaisesRegex(ValueError, 'mean differs'):
            report.base.validate_targets(root, [0.] * 705)

    def test_identical_samples_have_zero_monte_carlo_spread(self):
        noise = report.noise_summary([root_from_utilities()])
        self.assertEqual(noise['mean_cell_mc_sd'], 0)
        self.assertEqual(noise['mean_cell_mc_se'], 0)
        self.assertEqual(noise['mean_single_sample_argmax_agreement_with_mean'], 1)

    def test_measured_replication_preserves_raw_samples_counts_and_frozen_models(self):
        folder = ROOT / 'training/minizero/albatross-replanning-replicated-v1'
        m, records, roots, grouped = report.validate(folder)
        self.assertEqual(m['continuation_samples'], 4)
        self.assertEqual((m['optimizer_updates'], m['evaluated']), (0, 0))
        self.assertEqual(len(records), 12)
        self.assertEqual(sum(r['metrics']['oracle_evaluations'] for r in records), len(grouped) * 9 * 256)
        self.assertEqual(sum(r['metrics']['continuation_prefix_checks'] for r in records), len(grouped) * 8 * 256)
        for r in roots:
            if r['continuation_mode'] == 'replan':
                self.assertEqual(len(r['payoff_samples']), 4 * 512)
                for i, mean in enumerate(r['payoffs']):
                    self.assertAlmostEqual(mean, sum(r['payoff_samples'][rep * 512 + i] for rep in range(4)) / 4, places=5)
        parent = ROOT / m['parent_directory']
        self.assertEqual((folder / 'initial-response.txt').read_bytes(), (parent / 'response-frozen.txt').read_bytes())
        self.assertEqual((folder / 'proxy-frozen.txt').read_bytes(), (parent / 'proxy-frozen.txt').read_bytes())
        self.assertFalse((folder / 'candidate-frozen.txt').exists())


if __name__ == '__main__':
    unittest.main()
