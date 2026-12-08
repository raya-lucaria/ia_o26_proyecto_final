import unittest
from pathlib import Path
import json

from dwarf_sim import make_config
from dwarf_sim.portable import (PortableSimulator, ReadOnlyDFHack,
                                PortableThresholdPolicy, validate_action)


FIXTURE = Path(__file__).resolve().parents[1] / 'examples' / 'recorded_real_excerpt.json'


class PortableTests(unittest.TestCase):
    def test_recorded_real_excerpt_has_explicit_unknowns(self):
        source = json.loads(FIXTURE.read_text(encoding='utf-8'))
        self.assertTrue(source['items_partial'])
        self.assertEqual(source['recorded_full_item_count'], 744)
        self.assertEqual(len(source['source_snapshot_sha256']), 64)
        obs = ReadOnlyDFHack(snapshot_path=FIXTURE).observe()
        self.assertEqual(obs['source'], 'real_dfhack_read_only')
        self.assertEqual(obs['time']['year'], 5)
        self.assertEqual(obs['time']['year_tick'], 16801)
        self.assertEqual(len(obs['population']['current_citizen_ids']), 7)
        self.assertIsNone(obs['population']['original_ids'])
        self.assertIsNone(obs['inventory']['by_type'])  # excerpt, not full inventory
        self.assertIn('inventory_totals', obs['unavailable'])
        self.assertEqual(obs['supported_actions'],
                         {'WAIT': True, 'BREW': False, 'MAKE_BARREL': False})
        policy = PortableThresholdPolicy()
        policy.reset(obs, {})
        self.assertEqual(policy.act(obs), {'type': 'WAIT'})

    def test_portable_threshold_runs_in_simulator(self):
        env = PortableSimulator(make_config('scarce_drinks', years=0.1, seed=42))
        obs, _ = env.reset(seed=42)
        policy = PortableThresholdPolicy()
        policy.reset(obs, {})
        action = policy.act(obs)
        self.assertEqual(action['type'], 'BREW')
        next_obs, reward, terminated, truncated, info = env.step(action)
        self.assertEqual(next_obs['schema_version'], 1)
        self.assertIn('action_results', info)
        self.assertGreaterEqual(reward, 0)
        self.assertFalse(terminated)

    def test_real_adapter_cannot_mutate_or_reset(self):
        env = ReadOnlyDFHack(snapshot_path=FIXTURE)
        with self.assertRaises(NotImplementedError):
            env.reset()
        with self.assertRaises(NotImplementedError):
            env.step({'type': 'BREW'})
        with self.assertRaises(NotImplementedError):
            env.step({'type': 'WAIT'})

    def test_action_validation(self):
        support = {'WAIT': True, 'BREW': True, 'MAKE_BARREL': False}
        self.assertEqual(validate_action({'type': 'BREW', 'quantity': 2}, support),
                         {'type': 'BREW', 'quantity': 2})
        for action in ({'type': 'BUILD_STILL'}, {'type': 'BREW', 'quantity': 0},
                       {'type': 'BREW', 'quantity': True},
                       {'type': 'WAIT', 'quantity': 2}):
            with self.assertRaises(ValueError):
                validate_action(action, support)
        with self.assertRaises(NotImplementedError):
            validate_action({'type': 'MAKE_BARREL'}, support)


if __name__ == '__main__':
    unittest.main()
