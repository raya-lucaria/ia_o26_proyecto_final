import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('response_study', ROOT / 'training/minizero/collect_response_study.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def flat_root():
    return dict(seed=66001, seat=0, tick=0, split='train', features=[0.] * 24, opponent_features=[0.] * 24,
                payoffs=[0.] * 256, proxy_policies=[1 / 16] * 96, target_policies=[1 / 16] * 96, target_values=[0.] * 6)


class ResponseStudyTest(unittest.TestCase):
    def test_full_teacher_changes_only_when_opponent_changes_utilities(self):
        root = flat_root()
        for b in range(16):
            root['payoffs'][b] = 1 if b == 0 else -1
            root['payoffs'][16 + b] = -root['payoffs'][b]
        root['proxy_policies'][16:32] = [.95] + [.05 / 15] * 15
        low, high = report.teacher(root, 0), report.teacher(root, 1)
        self.assertEqual(max(range(16), key=low.__getitem__), 1)
        self.assertEqual(max(range(16), key=high.__getitem__), 0)
        unchanged = flat_root()
        self.assertEqual(report.teacher(unchanged, 0), report.teacher(unchanged, 1))

    def test_teacher_rejects_missing_actions_wrong_targets_and_split_leaks(self):
        root = flat_root()
        report.validate_roots([root], [0.] * 705)
        for bad in [dict(root, payoffs=[0.] * 255), dict(root, target_values=[.25] * 6), dict(root, seed=66004)]:
            with self.assertRaises(ValueError):
                report.validate_roots([bad], [0.] * 705)

    def test_exact_uniform_fit_has_no_regret_or_temperature_diversity(self):
        metrics = report.fit_metrics([flat_root()], [0.] * 705)
        self.assertAlmostEqual(metrics['policy_kl'], 0)
        self.assertAlmostEqual(metrics['argmax_utility_regret'], 0)
        self.assertAlmostEqual(metrics['value_mse'], 0)
        self.assertEqual(metrics['temperature_action_changes'], 0)

    def test_value_head_in_export_has_correct_offset(self):
        import math
        w = [0.] * 705
        w[704] = .5
        self.assertAlmostEqual(report.predict_value(w, [0.] * 24, 5), math.tanh(.5))

    def test_measured_study_preserves_references_and_validation(self):
        folder = ROOT / 'training/minizero/albatross-response-study-v1'
        m, rounds, roots, models = report.validate(folder)
        self.assertEqual((m['collected'], m['optimizer_updates'], m['evaluated']), (8, 4096, 64))
        parent = ROOT / m['parent_directory']
        self.assertEqual((folder / 'proxy-frozen.txt').read_bytes(), (parent / 'proxy-frozen.txt').read_bytes())
        self.assertEqual((folder / 'initial-response.txt').read_bytes(), (parent / 'response-frozen.txt').read_bytes())
        self.assertNotEqual(models['initial-response'], models['candidate-frozen'])
        self.assertFalse({r['seed'] for r in roots if r['split'] == 'train'} &
                         {r['seed'] for r in roots if r['split'] == 'validation'})
        self.assertEqual(sum(r['metrics']['oracle_evaluations'] for r in rounds[:8]), 256 * len(roots))
        final_seeds = {r['metrics']['seed'] for r in rounds[8:]}
        self.assertFalse(final_seeds & {r['seed'] for r in roots})

    def test_timeout_polluted_roots_are_preserved_as_regression_evidence(self):
        folder = ROOT / 'training/minizero/albatross-response-study-v1'
        roots = report.base.rows(folder / 'roots.jsonl')
        truncated = [r for r in roots if r['tick'] == 240]
        self.assertEqual(len(truncated), 8)
        self.assertTrue(all(all(x == 0 for x in r['payoffs']) for r in truncated))
        late = dict(flat_root(), seed=68001, tick=240)
        with self.assertRaises(ValueError):
            report.validate_roots([late], [0.] * 705, 68001, 68004, (0, 80, 160))

    def test_corrected_study_has_no_late_roots_or_reused_evaluation_seeds(self):
        folder = ROOT / 'training/minizero/albatross-response-study-v2'
        m, rounds, roots, models = report.validate(folder)
        self.assertEqual(m['collection_seed_base'], 68001)
        self.assertEqual(m['validation_seed'], 68004)
        self.assertTrue(all(r['tick'] + 20 < 250 for r in roots))
        self.assertEqual((m['train_roots'], m['validation_roots']), (18, 6))
        self.assertTrue(all(any(x != 0 for x in r['payoffs']) for r in roots))
        self.assertEqual({r['metrics']['seed'] for r in rounds[8:]}, {69001, 69002, 69003, 69004})
        self.assertNotEqual(models['initial-response'], models['candidate-frozen'])


if __name__ == '__main__':
    unittest.main()
