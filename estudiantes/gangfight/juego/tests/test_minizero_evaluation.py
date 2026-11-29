import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / 'training/evaluation/evaluate.py'
spec = importlib.util.spec_from_file_location('zero_evaluation', path)
evaluate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluate)


class MiniZeroEvaluationTest(unittest.TestCase):
    def test_measures_only_evaluated_player_and_identifies_frozen_weights(self):
        def decision(slot, milliseconds):
            return dict(type='minizero_decision', slot=slot, milliseconds=milliseconds,
                        model_sha256='frozen', elapsed_ticks=0)
        events = [dict(type='layout', order=[0, 1]), decision(0, 1.5), decision(0, 201), decision(1, 999),
                  dict(type='winner', slot=0, elapsed_ticks=100)]
        record = evaluate.summarize_round(events, 9001, 0)
        self.assertEqual(record['minizero_decisions'], 2)
        self.assertEqual(record['minizero_total_ms'], 202.5)
        self.assertEqual(record['minizero_max_ms'], 201)
        self.assertEqual(record['minizero_budget_overruns'], 1)
        self.assertEqual(record['minizero_model_hashes'], ['frozen'])

    def test_old_logs_remain_readable(self):
        result = evaluate.summarize_round([dict(type='timeout', slot=-1, elapsed_ticks=1500)], 1, 0)
        self.assertEqual(result['minizero_decisions'], 0)
        self.assertEqual(result['minizero_model_hashes'], [])


if __name__ == '__main__':
    unittest.main()
