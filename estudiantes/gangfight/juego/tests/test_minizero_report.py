import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / 'training/minizero/report_unity.py'
spec = importlib.util.spec_from_file_location('zero_report', path)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class MiniZeroReportTest(unittest.TestCase):
    def test_score_keeps_timeout_and_draw_in_denominator(self):
        self.assertEqual(report.outcome_score(dict(winner=-1, outcome='timeout')), .5)
        self.assertEqual(report.outcome_score(dict(winner=-1, outcome='draw')), .5)
        self.assertEqual(report.outcome_score(dict(winner=0)), 1)
        self.assertEqual(report.outcome_score(dict(winner=1)), 0)

    def test_pairing_and_direction_of_improvement(self):
        before = [dict(seed=1, seat_offset=s, winner=1) for s in (0, 1)]
        after = [dict(seed=1, seat_offset=s, winner=0) for s in (0, 1)]
        delta = report.paired_delta(before, after)
        self.assertEqual(delta['delta_score'], 1)
        self.assertEqual(delta['paired_bootstrap_95'], [1, 1])
        with self.assertRaises(ValueError):
            report.paired_delta(before, after[:1])


if __name__ == '__main__':
    unittest.main()
