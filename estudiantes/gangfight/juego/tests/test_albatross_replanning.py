import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('replanning_report', ROOT / 'training/minizero/collect_replanning.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def example(mode='replan'):
    root = dict(seed=72001, seat=0, tick=100, split='train', horizon_ticks=60, continuation_mode=mode,
                target_temperatures=[0, 10], features=[0.] * 24, opponent_features=[0.] * 24,
                payoffs=[0.] * (256 if mode == 'hold' else 512), proxy_policies=[1 / 16] * 32,
                target_policies=[], target_values=[])
    if mode == 'replan':
        root['payoffs'][:16] = [1.] * 16
        root['payoffs'][256 + 16:256 + 32] = [1.] * 16
    for t in range(2):
        p = report.policy(root, t)
        root['target_policies'] += p
        root['target_values'].append(sum(x * y for x, y in zip(p, report.utilities(root, t))))
    return root


class ReplanningReportTest(unittest.TestCase):
    def test_conditional_continuation_matrices_are_not_shared_between_temperatures(self):
        root = example()
        report.validate_targets(root, [0.] * 705)
        low, high = report.policy(root, 0), report.policy(root, 1)
        self.assertEqual(max(range(16), key=low.__getitem__), 0)
        self.assertEqual(max(range(16), key=high.__getitem__), 1)
        root['target_policies'][16:] = low
        with self.assertRaisesRegex(ValueError, 'wrong temperature-specific'):
            report.validate_targets(root, [0.] * 705)

    def test_held_control_reuses_matrix_and_can_have_no_switch(self):
        root = example('hold')
        report.validate_targets(root, [0.] * 705)
        self.assertEqual(report.policy(root, 0), report.policy(root, 1))
        self.assertEqual(report.signal([root])['changed_actions'], 0)

    def test_incomplete_payoff_coverage_is_rejected(self):
        root = example()
        root['payoffs'] = root['payoffs'][:-1]
        with self.assertRaises(ValueError):
            report.validate_targets(root, [0.] * 705)

    def test_measured_replanning_has_controlled_prefixes_and_frozen_models(self):
        folder = ROOT / 'training/minizero/albatross-replanning-v1'
        m, records, roots, grouped = report.validate(folder)
        self.assertEqual((len(records), len(grouped), len(roots)), (12, 21, 42))
        self.assertEqual((m['optimizer_updates'], m['evaluated']), (0, 0))
        self.assertEqual(sum(r['metrics']['oracle_evaluations'] for r in records), 21 * 768)
        self.assertEqual(sum(r['metrics']['continuation_prefix_checks'] for r in records), 21 * 512)
        parent = ROOT / m['parent_directory']
        self.assertEqual((folder / 'initial-response.txt').read_bytes(), (parent / 'response-frozen.txt').read_bytes())
        self.assertEqual((folder / 'proxy-frozen.txt').read_bytes(), (parent / 'proxy-frozen.txt').read_bytes())
        self.assertFalse((folder / 'candidate-frozen.txt').exists())
        train = [r for r in roots if r['continuation_mode'] == 'replan' and r['split'] == 'train']
        validation = [r for r in roots if r['continuation_mode'] == 'replan' and r['split'] == 'validation']
        self.assertEqual(report.signal(train)['changed_actions'], 8)
        self.assertEqual(report.signal(validation)['changed_actions'], 3)


if __name__ == '__main__':
    unittest.main()
