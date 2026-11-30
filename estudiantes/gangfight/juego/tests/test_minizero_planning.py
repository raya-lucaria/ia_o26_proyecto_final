import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('planning_report', ROOT / 'training/minizero/collect_planning.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class PlanningReportTest(unittest.TestCase):
    def test_invalid_search_targets_are_rejected(self):
        good = dict(features=[0.] * 24, policy=[1 / 16] * 16, result=0)
        report.validate_targets([good])
        for bad in [dict(good, policy=[0.] * 16), dict(good, result=.5),
                    dict(good, features=[float('nan')] * 24), dict(good, policy=[float('nan')] * 16)]:
            with self.assertRaises(ValueError):
                report.validate_targets([bad])

    def test_timing_is_weighted_by_decisions_and_draws_remain(self):
        base = dict(gate_failures=0, budget_fallbacks=0, oracle_evaluations=0,
                    max_selection_ms=4, replay_max_position_error=0)
        records = [dict(phase='benchmark', model='v3', mode='policy', opponent='edge',
                        metrics=dict(base, winner=winner, decisions=decisions, selection_ms=total))
                   for winner, decisions, total in [(-1, 2, 4), (0, 8, 36)]]
        g = report.summarize(records)[0]
        self.assertEqual((g['wins'], g['losses'], g['draws']), (1, 0, 1))
        self.assertEqual(g['selection_ms_per_decision'], 4)

    def test_cooperative_archive_keeps_rejected_episode_out_of_training(self):
        import hashlib
        import json
        archive = ROOT / 'training/minizero/planning-cooperative-evaluated'
        m = json.loads((archive / 'run.json').read_text())
        self.assertTrue(m['complete'])
        self.assertEqual((m['benchmark_completed'], m['selfplay_completed'], m['final_completed']), (36, 4, 24))
        self.assertEqual((m['training_accepted'], m['training_rejected'], m['candidate_checkpoint']), (3, 1, 3))
        records = report.rows(archive / 'rounds.jsonl')
        accepted = [r for r in records if r['phase'] == 'selfplay' and r['metrics']['gate_failures'] == 0]
        rejected = [r for r in records if r['phase'] == 'selfplay' and r['metrics']['gate_failures'] > 0]
        self.assertEqual([r['index'] for r in accepted], [0, 1, 2])
        self.assertEqual([r['index'] for r in rejected], [3])
        targets = report.rows(archive / 'search-targets.jsonl')
        self.assertEqual(len(targets), 240)
        self.assertEqual(len(targets), 2 * sum(r['metrics']['decisions'] for r in accepted))
        report.validate_targets(targets)
        source, candidate = [(archive / name).read_bytes() for name in ['source-frozen.txt', 'candidate-frozen.txt']]
        self.assertEqual(hashlib.sha256(source).hexdigest(), m['source_sha256'])
        self.assertEqual(hashlib.sha256(candidate).hexdigest(), m['candidate_sha256'])
        self.assertEqual(candidate, (archive / 'checkpoint-03.txt').read_bytes())
        self.assertNotEqual(source.splitlines()[3:], candidate.splitlines()[3:])
        resource = ROOT / 'Assets/GangFight/Resources/Policies/MiniZero/V3Selected.txt'
        self.assertEqual(resource.read_bytes(), source)
        for row in accepted:
            self.assertLessEqual(row['metrics']['max_loaded_scenes'], 4)
            self.assertLessEqual(row['metrics']['max_accepted_position_error'], .02)


if __name__ == '__main__':
    unittest.main()
