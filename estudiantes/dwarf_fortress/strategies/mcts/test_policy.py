import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "simulator"))
from dwarf_sim.config import make_config
from dwarf_sim.portable import PortableSimulator
from policy import ACTIONS, Node, PureMCTSPolicy, action_mask, clone_for_search, select_uct
import random


class SearchTests(unittest.TestCase):
    def test_action_order_and_mask(self):
        env = PortableSimulator(make_config("scarce_food", years=0.1))
        obs, _ = env.reset(seed=10)
        self.assertEqual(len(ACTIONS), 5)
        self.assertTrue(action_mask(obs)[0])

    def test_uct_visits_and_no_sign_flip(self):
        node = Node(visits=2, counts=[1, 1, 0, 0, 0], totals=[1.0, 2.0, 0, 0, 0])
        self.assertEqual(select_uct(node, [True, True, False, False, False], 0, random.Random(1)), 1)

    def test_search_does_not_mutate_environment(self):
        env = PortableSimulator(make_config("scarce_food", years=0.1,
                                           record_events=False, record_daily=False,
                                           record_transitions=False, record_actions=False))
        obs, _ = env.reset(seed=7)
        before = env.sim.snapshot()
        policy = PureMCTSPolicy(env.sim, simulations=5, depth=5, seed=3)
        policy.act(obs)
        self.assertEqual(before, env.sim.snapshot())
        self.assertEqual(sum(policy.last_counts), 5)
        self.assertGreaterEqual(policy.search_transitions, 5)

    def test_repeat_and_independent_rollout_rng(self):
        env = PortableSimulator(make_config("scarce_drinks", years=0.1))
        obs, _ = env.reset(seed=8)
        a = PureMCTSPolicy(env.sim, simulations=5, depth=5, seed=19)
        b = PureMCTSPolicy(env.sim, simulations=5, depth=5, seed=19)
        self.assertEqual(a.act(obs), b.act(obs))
        self.assertEqual(a.last_counts, b.last_counts)
        self.assertNotEqual(clone_for_search(env.sim, 1).rng.getstate(),
                            clone_for_search(env.sim, 2).rng.getstate())


if __name__ == "__main__":
    unittest.main()
