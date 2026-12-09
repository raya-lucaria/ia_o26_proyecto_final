import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('collect_v2', ROOT / 'training/minizero/collect_v2.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class MiniZeroV2Test(unittest.TestCase):
    def test_summary_counts_timeouts_as_draws_and_weights_idle_by_decisions(self):
        common = dict(variant='candidate', opponent='test')
        rows = [dict(**common, metrics=dict(winner=-1, timeout=True, hits=2, idle=1, decisions=2, final_distance=1)),
                dict(**common, metrics=dict(winner=0, timeout=False, hits=0, idle=0, decisions=8, final_distance=3))]
        result = report.summarize(rows)[0]
        self.assertEqual((result['wins'], result['draws'], result['timeouts']), (1, 1, 1))
        self.assertEqual(result['idle_percent'], 10)
        self.assertEqual(result['rounds_with_hits'], 1)
        self.assertEqual(result['mean_final_distance'], 2)

    def test_archived_evaluation_is_held_out_and_frozen(self):
        import hashlib
        archive = ROOT / 'training/minizero/physx-v2-seed42'
        manifest = json.loads((archive / 'run.json').read_text())
        train = report.rows(archive / 'training.jsonl')
        evaluation = report.rows(archive / 'evaluation.jsonl')
        self.assertTrue(manifest['complete'])
        self.assertEqual((len(train), len(evaluation)), (512, 120))
        self.assertFalse({r['metrics']['seed'] for r in train} & {r['metrics']['seed'] for r in evaluation})
        for version, resource in [('v1', 'Seed41'), ('v2', 'V2Seed42')]:
            frozen = (archive / f'{version}-frozen.txt').read_bytes()
            self.assertEqual(hashlib.sha256(frozen).hexdigest(), manifest[f'{version}_sha256'])
            self.assertEqual(frozen, (ROOT / f'Assets/GangFight/Resources/Policies/MiniZero/{resource}.txt').read_bytes())


if __name__ == '__main__':
    unittest.main()
