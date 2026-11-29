import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('contact_study', ROOT / 'training/minizero/collect_contact_study.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def switching_root(seed=70001, horizon=20, split='train', scale=1):
    payoff = [0.] * 256
    for b in range(16):
        payoff[b] = scale if b == 0 else -scale
        payoff[16 + b] = -payoff[b]
    return dict(seed=seed, seat=0, tick=100, split=split, horizon_ticks=horizon,
                payoffs=payoff, proxy_policies=[1 / 16] * 80 + [.95] + [.05 / 15] * 15)


class ContactStudyTest(unittest.TestCase):
    def test_signal_gate_needs_two_independent_training_seeds(self):
        a = switching_root()
        self.assertEqual(report.choose_horizon([a, dict(a, tick=200)])[0], 0)
        self.assertEqual(report.choose_horizon([a, switching_root(70002)])[0], 20)

    def test_validation_cannot_select_a_horizon(self):
        a = switching_root()
        validation = switching_root(70005, split='validation')
        self.assertEqual(report.choose_horizon([a, validation])[0], 0)

    def test_tiny_argmax_switch_is_not_meaningful_signal(self):
        roots = [switching_root(70001, scale=.0001), switching_root(70002, scale=.0001)]
        selected, signals = report.choose_horizon(roots)
        self.assertEqual(signals[20]['changed_actions'], 2)
        self.assertEqual(signals[20]['robust_states'], 0)
        self.assertEqual(selected, 0)

    def test_horizon_selection_prefers_more_robust_states_and_shorter_ties(self):
        roots = [switching_root(70001, h) for h in [20, 60]] + [switching_root(70002, h) for h in [20, 60]]
        self.assertEqual(report.choose_horizon(roots)[0], 20)
        self.assertEqual(report.choose_horizon(roots + [switching_root(70003, 60)])[0], 60)

    def test_measured_audit_keeps_paired_states_and_respects_no_signal_gate(self):
        folder = ROOT / 'training/minizero/albatross-contact-horizons-v1'
        m, rounds, roots, models, signals = report.validate(folder)
        self.assertEqual(m['status'], 'measured-no-signal')
        self.assertEqual((len(roots), len(rounds)), (44, 12))
        self.assertEqual((m['optimizer_updates'], m['evaluated']), (0, 0))
        self.assertFalse((folder / 'candidate-frozen.txt').exists())
        self.assertEqual(sum(r['metrics']['oracle_evaluations'] for r in rounds), 22 * 256)
        for h in [20, 60]:
            self.assertEqual(signals[h]['robust_states'], 1)
            self.assertEqual(signals[h]['robust_seeds'], 1)
        parent = ROOT / m['parent_directory']
        self.assertEqual((folder / 'initial-response.txt').read_bytes(), (parent / 'response-frozen.txt').read_bytes())
        self.assertEqual((folder / 'proxy-frozen.txt').read_bytes(), (parent / 'proxy-frozen.txt').read_bytes())


if __name__ == '__main__':
    unittest.main()
