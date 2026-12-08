import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT.parent / "simulator")]
from dwarf_sim.config import make_config
from dwarf_sim.portable import PortableSimulator
from mcts.policy import ACTIONS, Node, action_mask
from policy_value.policy import FEATURES, build_model
from neural_mcts.policy import NeuralGuidedMCTSPolicy, select_puct


class PUCTTests(unittest.TestCase):
    def test_selection_mask_and_positive_value(self):
        node = Node(visits=2, counts=[1, 1, 0, 0, 0], totals=[2, 6, 0, 0, 0])
        self.assertEqual(select_puct(node, [True, True, False, False, False],
                                     [0.5, 0.5, 0, 0, 0], 0), 1)
        self.assertEqual(select_puct(Node(), [True, False, False, False, False],
                                     [0.2, 0.8, 0, 0, 0], 8), 0)
        self.assertEqual(select_puct(Node(visits=1, counts=[1, 0, 0, 0, 0],
                                          totals=[80, 0, 0, 0, 0]),
                                     [True, True, False, False, False],
                                     [0.9, 0.1, 0, 0, 0], 1.5, 84), 1)

    def test_oracle_and_fallback(self):
        import torch
        with tempfile.TemporaryDirectory() as tmp:
            checkpoint = Path(tmp) / "model.pt"
            torch.save({"model": build_model(16).state_dict(), "hidden": 16,
                        "features": FEATURES, "actions": ACTIONS}, checkpoint)
            env = PortableSimulator(make_config("scarce_food", years=0.08,
                                               record_events=False, record_daily=False,
                                               record_actions=False, record_transitions=False))
            obs, _ = env.reset(seed=7)
            before = env.sim.snapshot()
            a = NeuralGuidedMCTSPolicy(checkpoint, env.sim, simulations=8, depth=4, seed=5)
            b = NeuralGuidedMCTSPolicy(checkpoint, env.sim, simulations=8, depth=4, seed=5)
            self.assertEqual(a.act(obs), b.act(obs))
            self.assertEqual(a.last_counts, b.last_counts)
            self.assertEqual(sum(a.last_counts), 8)
            self.assertTrue(all(a.last_counts[i] > 0 for i, ok in enumerate(action_mask(obs)) if ok))
            self.assertEqual(env.sim.snapshot(), before)
            self.assertTrue(a.oracle_search)
            fallback = NeuralGuidedMCTSPolicy(checkpoint)
            self.assertFalse(fallback.oracle_search)
            self.assertIn(fallback.act(obs), ACTIONS)


if __name__ == "__main__": unittest.main()
