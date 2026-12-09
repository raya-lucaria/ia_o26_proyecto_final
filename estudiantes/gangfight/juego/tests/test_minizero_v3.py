import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('collect_v3', ROOT / 'training/minizero/collect_v3.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class MiniZeroV3Test(unittest.TestCase):
    def test_selection_uses_validation_score_and_earliest_checkpoint_on_ties(self):
        rows = [dict(run=run, checkpoint=cp, metrics=dict(winner=winner))
                for run in range(3) for cp in [256, 512, 768]
                for winner in ([0, -1] if cp != 768 else [1, 1])]
        checkpoints, scores, run = report.selection(rows)
        self.assertEqual(checkpoints, [256] * 3)
        self.assertEqual(scores, [.75] * 3)
        self.assertEqual(run, 0)

    def test_paired_interval_keeps_draws_and_two_seats_together(self):
        rows = [dict(run=run, metrics=dict(seed=seed, winner=winner))
                for run, winner in [(-1, -1), (0, 0)] for seed in [52001, 52002] for _ in range(8)]
        result = report.paired_score_interval(rows, 0)
        self.assertEqual(result['delta_score'], .5)
        self.assertEqual(result['bootstrap_95'], [.5, .5])
        with self.assertRaises(ValueError):
            report.paired_score_interval(rows[:-1], 0)

    def test_frozen_archive_selection_and_resources(self):
        import hashlib
        import json
        archive = ROOT / 'training/minizero/physx-v3-mixed'
        self.assertTrue(archive.exists(), 'Archive the completed run before release')
        m = json.loads((archive / 'run.json').read_text())
        self.assertTrue(m['complete'])
        self.assertEqual(report.selection(report.read_rows(archive / 'validation.jsonl')),
                         (m['selected_checkpoints'], m['validation_scores'], m['selected_run']))
        for version, resource in [('v2', 'V2Seed42'), ('v3', 'V3Selected')]:
            frozen = (archive / (version + '-frozen.txt')).read_bytes()
            self.assertEqual(hashlib.sha256(frozen).hexdigest(), m[version + '_sha256'])
            self.assertEqual(frozen, (ROOT / f'Assets/GangFight/Resources/Policies/MiniZero/{resource}.txt').read_bytes())
        rows = report.read_rows(archive / 'evaluation.jsonl')
        self.assertEqual(len(rows), 640)
        for row in rows:
            metrics = row['metrics']
            self.assertLessEqual(metrics['grip_associated_expulsions'], metrics['rival_falls'])
            self.assertLessEqual(metrics['rival_grip_seconds'], metrics['seconds'] + .01)


if __name__ == '__main__':
    unittest.main()
