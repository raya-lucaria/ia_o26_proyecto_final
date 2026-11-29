import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('focused_report', ROOT / 'training/minizero/collect_focused.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def reference():
    values = [[.1 if a in ([0, 1, 2] if t == 0 else [2, 3, 4]) else 0. for a in range(16)] for t in range(2)]
    return dict(features=[0.] * 24, opponent_features=[0.] * 24,
                payoffs=[values[t][a] for t in range(2) for a in range(16) for b in range(16)],
                proxy_policies=[1 / 16] * 32)


def focused():
    ref = reference()
    r = dict(ref, continuation_mode='focused', continuation_samples=4, baseline_sample_count=4,
             focus_actions=report.prep.choose_actions(ref), base_payoffs=ref['payoffs'][:],
             cached_feature_error=0., target_temperatures=[0, 10])
    r['payoff_samples'] = [.3 if i % 256 // 16 in r['focus_actions'] else 0. for i in range(2048)]
    r['payoffs'] = report.merged_payoffs(r)
    r['target_policies'] = []
    r['target_values'] = []
    for t in range(2):
        p = report.replan.policy(r, t)
        r['target_policies'] += p
        r['target_values'].append(sum(a * b for a, b in zip(p, report.replan.utilities(r, t))))
    return ref, r


class FocusedReportTest(unittest.TestCase):
    def test_top_three_union_keeps_both_temperatures_and_deterministic_ties(self):
        self.assertEqual(report.prep.choose_actions(reference()), [0, 1, 2, 3, 4])
        r = reference()
        r['payoffs'] = [0.] * 512
        self.assertEqual(report.prep.choose_actions(r), [0, 1, 2])

    def test_mixed_precision_keeps_unallocated_actions_and_full_teacher(self):
        ref, r = focused()
        report.validate_focused_root(r, ref, [0.] * 705)
        self.assertAlmostEqual(r['payoffs'][0], .2)
        self.assertEqual(r['payoffs'][15 * 16], 0.)
        self.assertEqual(len(r['target_policies']), 32)
        self.assertTrue(all(p > 0 for p in r['target_policies']))

    def test_unallocated_rows_cannot_pretend_to_have_new_samples(self):
        _, r = focused()
        r['payoff_samples'][15 * 16] = .1
        with self.assertRaisesRegex(ValueError, 'fabricated'):
            report.merged_payoffs(r)

    def test_changed_mean_or_cached_state_is_rejected(self):
        ref, r = focused()
        r['payoffs'][0] += .01
        with self.assertRaisesRegex(ValueError, 'mean must weight'):
            report.validate_focused_root(r, ref, [0.] * 705)
        _, r = focused()
        r['features'][0] = .01
        with self.assertRaisesRegex(ValueError, 'does not align'):
            report.validate_focused_root(r, ref, [0.] * 705)

    def test_teacher_corruption_or_posthoc_allocation_is_rejected(self):
        ref, r = focused()
        r['target_policies'][0] += .01
        with self.assertRaisesRegex(ValueError, 'probability distribution'):
            report.validate_focused_root(r, ref, [0.] * 705)
        _, r = focused()
        r['focus_actions'] = [0, 1, 2]
        with self.assertRaisesRegex(ValueError, 'preliminary ranking'):
            report.validate_focused_root(r, ref, [0.] * 705)

    def test_new_schedule_separates_fresh_validation_and_unknown_rival_oracle(self):
        schedule = report.expected_schedule()
        self.assertEqual(len(schedule), 304)
        self.assertEqual({r['seed'] for r in schedule}, set(range(75001, 75009)))
        self.assertFalse(any(r['variant'].endswith('oracle') and r['opponent'] == 'frozen-v3' for r in schedule))
        self.assertEqual(sum(r['variant'] == 'candidate-adaptive' for r in schedule), 48)

    @unittest.skipUnless((ROOT / 'training/minizero/albatross-focused-training-v1/run.json').exists(), 'Waiting for the frozen measured run')
    def test_measured_archive_preserves_references_and_complete_schedule(self):
        folder = ROOT / 'training/minizero/albatross-focused-training-v1'
        m, records, train, fresh, weights = report.validate(folder)
        self.assertEqual(m['optimizer_updates'], 8192)
        self.assertNotEqual(weights['candidate-frozen.txt'], weights['initial-response.txt'])
        self.assertEqual(len(train), 21)
        self.assertEqual({r['seed'] for r in fresh}, {74001, 74002})
        self.assertTrue({r['seed'] for r in fresh}.isdisjoint({r['seed'] for r in train}))
        self.assertEqual(sum(r['phase'] == 'evaluation' for r in records), 304)

    def test_comparison_pairs_conditions_and_resamples_environment_seeds(self):
        records = []
        for seed in [1, 2]:
            for seat in [0, 1]:
                for variant, winner in [('candidate', 0), ('parent', 1)]:
                    records.append(dict(phase='evaluation', variant=variant, opponent='proxy',
                                        metrics=dict(seed=seed, seat=seat, winner=winner)))
        result = report.paired_comparison(records, 'candidate', 'parent', 1000)
        self.assertEqual(result['rounds'], 4)
        self.assertEqual(result['environment_seeds'], 2)
        self.assertEqual(result['mean_score_delta'], 1)
        self.assertEqual(result['exploratory_seed_bootstrap_95'], [1, 1])


if __name__ == '__main__':
    unittest.main()
