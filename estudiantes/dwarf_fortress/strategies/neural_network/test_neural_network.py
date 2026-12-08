from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from dwarf_sim import make_config
from dwarf_sim.portable import PortableSimulator, ReadOnlyDFHack, validate_action

from strategies.neural_network.config import ACTION_NAMES
from strategies.neural_network.features import (
    FEATURE_NAMES,
    NormalizationStats,
    action_mask,
    extract_features,
    fit_normalization,
    save_normalization,
)
from strategies.neural_network.model import ValueMLP, observed_action_mse
from strategies.neural_network.policy import (
    NeuralNetworkPolicy,
    OrderControlledNeuralNetworkPolicy,
    _observable_pending_orders,
)


REAL_FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "simulator" / "examples" / "recorded_real_excerpt.json"
)


def portable_observation(*, inventory=True, supported=True):
    return {
        "schema_version": 1,
        "time": {"year": 250, "year_tick": 1200},
        "population": {"current_citizen_ids": [1, 2, 3, 4, 5, 6, 7]},
        "inventory": {"by_type": ({
            "PLANT": {"total_units": 8, "unflagged_units": 8},
            "WOOD": {"total_units": 3, "unflagged_units": 3},
        } if inventory else None)},
        "storage": {
            "drink_units_total": 9,
            "barrels_total": 2,
            "empty_unflagged_barrels": 1,
        },
        "supported_actions": ({
            "WAIT": True, "BREW": True, "MAKE_BARREL": True,
        } if supported else None),
    }


def write_frozen_model(directory: Path, best_action: int = 0):
    model = ValueMLP()
    with torch.no_grad():
        for parameter in model.parameters():
            parameter.zero_()
        model.network[-1].bias[best_action] = 2.0
    model_path = directory / "model.pt"
    normalization_path = directory / "normalization.json"
    torch.save(model.state_dict(), model_path)
    stats = NormalizationStats(
        FEATURE_NAMES,
        np.zeros(len(FEATURE_NAMES), dtype=np.float32),
        np.ones(len(FEATURE_NAMES), dtype=np.float32),
        1,
    )
    save_normalization(normalization_path, stats)
    return model_path, normalization_path


class FeatureTests(unittest.TestCase):
    def test_unknown_inventory_has_explicit_missing_indicators(self):
        vector = extract_features(portable_observation(inventory=False), 3)
        index = {name: position for position, name in enumerate(FEATURE_NAMES)}
        self.assertEqual(vector[index["plant_units_unflagged"]], 0)
        self.assertEqual(vector[index["plant_units_unflagged_missing"]], 1)
        self.assertEqual(vector[index["wood_units_unflagged_missing"]], 1)

    def test_mask_uses_adapter_capabilities_not_inventory_rules(self):
        self.assertEqual(action_mask(portable_observation()).tolist(), [True] * 5)
        unknown = action_mask(portable_observation(inventory=False))
        self.assertEqual(unknown.tolist(), [True] * 5)
        missing_support = action_mask(portable_observation(supported=False))
        self.assertEqual(missing_support.tolist(), [True, False, False, False, False])

    def test_normalization_round_trip_and_constant_scale(self):
        matrix = np.asarray([
            np.zeros(len(FEATURE_NAMES)),
            np.ones(len(FEATURE_NAMES)) * 2,
        ], dtype=np.float32)
        matrix[:, 0] = 7
        stats = fit_normalization(matrix)
        self.assertEqual(stats.fitted_examples, 2)
        self.assertEqual(stats.scale[0], 1)
        np.testing.assert_allclose(stats.transform(matrix).mean(axis=0), 0, atol=1e-6)


class ModelTests(unittest.TestCase):
    def test_architecture_is_64_32_5(self):
        linear = [layer for layer in ValueMLP().network if isinstance(layer, torch.nn.Linear)]
        self.assertEqual(
            [(layer.in_features, layer.out_features) for layer in linear],
            [(len(FEATURE_NAMES), 64), (64, 32), (32, len(ACTION_NAMES))],
        )

    def test_loss_uses_only_observed_action_output(self):
        predictions = torch.tensor([[1.0, 50.0, 60.0, 70.0, 80.0],
                                    [90.0, 2.0, 60.0, 70.0, 80.0]])
        actions = torch.tensor([0, 1])
        targets = torch.tensor([0.0, 0.0])
        self.assertAlmostEqual(float(observed_action_mse(predictions, actions, targets)), 2.5)
        predictions[:, 4] = -9999
        self.assertAlmostEqual(float(observed_action_mse(predictions, actions, targets)), 2.5)


class PolicyTests(unittest.TestCase):
    def test_model_load_and_masked_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            model_path, normalization_path = write_frozen_model(Path(directory), 2)
            policy = NeuralNetworkPolicy(model_path, normalization_path)
            observation = portable_observation()
            policy.reset(observation, {"decision_days": 1})
            action = policy.act(observation)
            self.assertEqual(action, {"type": "BREW", "quantity": 2})
            unknown = portable_observation(inventory=False)
            policy.reset(unknown, {"decision_days": 1})
            self.assertEqual(policy.act(unknown), {"type": "BREW", "quantity": 2})

    def test_portable_simulator_integration(self):
        with tempfile.TemporaryDirectory() as directory:
            model_path, normalization_path = write_frozen_model(Path(directory), 0)
            config = make_config("scarce_drinks", years=0.05, seed=1009)
            environment = PortableSimulator(config)
            observation, _ = environment.reset(seed=1009)
            policy = NeuralNetworkPolicy(model_path, normalization_path)
            policy.reset(observation, config.as_dict())
            action = policy.act(observation)
            self.assertEqual(
                validate_action(action, observation["supported_actions"]), action
            )
            next_observation, reward, terminated, truncated, info = environment.step(action)
            policy.observe_transition(
                observation, action, reward, next_observation,
                terminated, truncated, info,
            )
            self.assertEqual(next_observation["schema_version"], 1)
            self.assertGreaterEqual(reward, 0)


class OrderControlTests(unittest.TestCase):
    def _policy(self, values):
        class IdentityNormalization:
            @staticmethod
            def transform(features):
                return features

        class FixedModel:
            def __call__(self, tensor):
                return torch.tensor([values], dtype=torch.float32)

        policy = OrderControlledNeuralNetworkPolicy.__new__(
            OrderControlledNeuralNetworkPolicy
        )
        policy.model = FixedModel()
        policy.normalization = IdentityNormalization()
        policy.max_pending_per_kind = 2
        policy.max_pending_total = 4
        policy.estimate_ttl_decisions = 14
        observation = portable_observation()
        policy.reset(observation, {"decision_days": 1})
        return policy, observation

    def test_reads_observable_pending_orders(self):
        observation = portable_observation()
        observation["production"] = {
            "queued_orders": {"BREW": 2, "MAKE_BARREL": 1}
        }
        self.assertEqual(
            _observable_pending_orders(observation),
            {"BREW": 2, "MAKE_BARREL": 1},
        )

    def test_reads_raw_dfhack_orders_using_amount_left(self):
        observation = portable_observation()
        observation["production"] = {"queued_orders": [
            {
                "job": "CustomReaction",
                "reaction": "BREW_DRINK_FROM_PLANT",
                "amount_left": 2,
                "amount_total": 7,
            },
            {
                "job": "CustomReaction",
                "reaction": "BREW_DRINK_FROM_PLANT",
                "amount_left": 1,
                "amount_total": 3,
            },
            {"job": "MakeBarrel", "amount_left": 3, "amount_total": 9},
            {"job": "MakeBarrel", "amount_left": 0, "amount_total": 2},
            {"job": "MakeGoblet", "amount_left": 40, "amount_total": 40},
            {
                "job": "CustomReaction",
                "reaction": "MAKE_CHARCOAL",
                "amount_left": 50,
                "amount_total": 50,
            },
        ]}
        self.assertEqual(
            _observable_pending_orders(observation),
            {"BREW": 3, "MAKE_BARREL": 3},
        )

    def test_distinguishes_empty_unknown_and_unrelated_queues(self):
        observation = portable_observation()
        observation["production"] = {"queued_orders": []}
        self.assertEqual(
            _observable_pending_orders(observation),
            {"BREW": 0, "MAKE_BARREL": 0},
        )
        observation["production"]["queued_orders"] = None
        self.assertIsNone(_observable_pending_orders(observation))
        observation["production"]["queued_orders"] = [
            {"job": "MakeGoblet", "amount_left": 12, "amount_total": 12}
        ]
        self.assertEqual(
            _observable_pending_orders(observation),
            {"BREW": 0, "MAKE_BARREL": 0},
        )

    def test_real_fixture_has_known_empty_dfhack_queue(self):
        observation = ReadOnlyDFHack(snapshot_path=REAL_FIXTURE).observe()
        self.assertEqual(
            _observable_pending_orders(observation),
            {"BREW": 0, "MAKE_BARREL": 0},
        )

    def test_estimated_pending_postpones_duplicate_network_argmax(self):
        policy, observation = self._policy([1.0, 4.0, 5.0, 2.0, 3.0])
        first = policy.act(observation)
        self.assertEqual(first, {"type": "BREW", "quantity": 2})
        policy.observe_transition(
            observation, first, 0, observation, False, False,
            {"action_results": [{"accepted": True, "orders_created": 2}]},
        )
        second = policy.act(observation)
        self.assertEqual(policy.last_uncontrolled_action, "BREW_2")
        self.assertEqual(second, {"type": "WAIT"})
        self.assertEqual(policy.last_operational_mask["MAKE_BARREL_2"], False)


if __name__ == "__main__":
    unittest.main()
