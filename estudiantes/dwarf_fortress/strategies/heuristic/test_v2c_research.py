import json
from pathlib import Path
import shutil
import unittest
import uuid

from dwarf_sim import SurvivalSimulator, make_config

from strategies.heuristic.extended_policy import ExtendedHeuristicParameters
from strategies.heuristic.policy import HeuristicParameters
from strategies.heuristic.v2c_policy import HeuristicV2C, V2CHydrationParameters
from strategies.heuristic.v2c_research import (
    ABLATIONS,
    AblatedHeuristicV2C,
    _phase_plan,
    audit_optimization,
    evaluate_trajectory,
    execute_research,
    load_protocol,
)


HERE = Path(__file__).resolve().parent
PROTOCOL_PATH = HERE / "V2C_RESEARCH_PROTOCOL.json"
OPTIMIZATION = HERE / "results" / "v2c_optimization_nightly"


def parameters():
    return {
        "base": HeuristicParameters().as_dict(),
        "extended": ExtendedHeuristicParameters().as_dict(),
        "hydration": V2CHydrationParameters().as_dict(),
    }


class IntegrityAndProtocolTests(unittest.TestCase):
    def test_authoritative_optimization_integrity_and_original_position(self):
        audit = audit_optimization(OPTIMIZATION, load_protocol(PROTOCOL_PATH))
        self.assertEqual(audit["checkpoint_episode_count"], 3200)
        self.assertEqual(audit["complete_configurations"], 200)
        self.assertEqual(audit["logical_parameter_duplicates"], 0)
        self.assertEqual(audit["all_horizon_configurations"], 108)
        self.assertEqual(audit["original_rank"], 68)
        self.assertEqual(audit["original_summary"]["food_unmet_total"], 222)

    def test_frozen_seed_sets_are_disjoint_and_difficulties_are_real(self):
        protocol = load_protocol(PROTOCOL_PATH)
        self.assertEqual(protocol["experiments"]["D"]["difficulties"], [
            "hard", "brutal"
        ])
        self.assertEqual(protocol["reserved_final_test"]["seeds"], list(
            range(4901, 4911)
        ))

    def test_physical_and_logical_experiment_counts(self):
        protocol = load_protocol(PROTOCOL_PATH)
        checkpoint = {
            "selections": {
                "A_top_three": [
                    "cfg_3ebbb61fe303", "cfg_9b50db72171a",
                    "cfg_41046c8b9cc6",
                ],
                "B_best": "cfg_3ebbb61fe303",
            }
        }
        manifest = {}
        plans = {
            phase: _phase_plan(phase, protocol, checkpoint, manifest, False)
            for phase in ("A", "B", "C", "D")
        }
        self.assertEqual({phase: len(rows) for phase, rows in plans.items()}, {
            "A": 240, "B": 120, "C": 200, "D": 240,
        })
        self.assertEqual(sum(len(row["horizons"]) for row in plans["B"]), 360)


class AblationTests(unittest.TestCase):
    def setUp(self):
        self.config = make_config(
            "combined_scarcity", years=0.5, seed=77, decision_days=1,
            difficulty="normal", enemies="off", randomized_start=False,
            record_events=False, record_daily=False, record_transitions=False,
        )
        simulator = SurvivalSimulator(self.config)
        self.observation, _ = simulator.reset(seed=77)
        self.base = HeuristicParameters()
        self.extended = ExtendedHeuristicParameters()
        self.hydration = V2CHydrationParameters()

    def test_each_ablation_changes_only_its_weighted_score_term(self):
        full_policy = HeuristicV2C(self.base, self.extended, self.hydration)
        full_policy.reset(self.observation, self.config.as_dict())
        full = full_policy.score_actions(self.observation)
        self.assertTrue(any(action != "WAIT" for action in full))
        signs = {
            "urgency": self.base.urgency_weight,
            "future_benefit": self.base.future_benefit_weight,
            "resource_cost": -self.base.resource_cost_weight,
            "overproduction": -self.base.overproduction_weight,
        }
        for component in ABLATIONS:
            policy = AblatedHeuristicV2C(
                self.base, self.extended, self.hydration,
                ablated_component=component,
            )
            policy.reset(self.observation, self.config.as_dict())
            ablated = policy.score_actions(self.observation)
            self.assertEqual(set(full), set(ablated))
            for action in full:
                left = {key: value for key, value in full[action].items()
                        if key != "score"}
                right = {key: value for key, value in ablated[action].items()
                         if key != "score"}
                self.assertEqual(left, right)
                expected = full[action]["score"]
                if action != "WAIT":
                    expected -= signs[component] * full[action][component]
                self.assertAlmostEqual(ablated[action]["score"], expected)


class PrefixAndResumeTests(unittest.TestCase):
    def test_milestones_equal_independent_short_horizon_runs(self):
        common = {
            "phase": "B",
            "policy_id": "candidate",
            "candidate_id": "candidate",
            "parameters": parameters(),
            "v1_parameters": None,
            "scenario": "combined_scarcity",
            "seed": 73,
            "difficulty": "normal",
        }
        derived = evaluate_trajectory(**common, horizons=(7, 14, 21))
        for index, horizon in enumerate((7, 14)):
            independent = evaluate_trajectory(**common, horizons=(horizon,))[0]
            for field in (
                "survival_days", "censored", "food_unmet_dwarf_days",
                "hydration_unmet_dwarf_days", "food_produced",
                "drinks_produced", "plants_harvested", "plants_brewed",
                "actions_submitted", "actions_rejected", "blocked_orders_end",
                "resources", "decisions",
            ):
                self.assertEqual(derived[index][field], independent[field], field)

    def test_checkpoint_resume_skips_completed_physical_trajectory(self):
        root = HERE / "results" / ("research_resume_test_" + uuid.uuid4().hex)
        calls = []

        def fake_evaluator(**task):
            calls.append((task["phase"], task["policy_id"], task["scenario"],
                          task["seed"], task["difficulty"], task["horizons"]))
            rows = []
            for horizon in task["horizons"]:
                episode_id = (
                    f"{task['phase']}|{task['policy_id']}|{task['scenario']}|"
                    f"{task['seed']}|{task['difficulty']}|{horizon}"
                )
                rows.append({
                    "episode_id": episode_id,
                    "phase": task["phase"],
                    "policy_id": task["policy_id"],
                    "candidate_id": task["candidate_id"],
                    "scenario": task["scenario"],
                    "seed": task["seed"],
                    "difficulty": task["difficulty"],
                    "horizon_days": horizon,
                })
            return rows

        try:
            first = execute_research(
                output=root, protocol_path=PROTOCOL_PATH,
                optimization_directory=OPTIMIZATION, resume=False, smoke=True,
                trajectory_limit=1, evaluator=fake_evaluator,
            )
            self.assertEqual(first["completed_trajectory_count"], 1)
            second = execute_research(
                output=root, protocol_path=PROTOCOL_PATH,
                optimization_directory=OPTIMIZATION, resume=True, smoke=True,
                trajectory_limit=1, evaluator=fake_evaluator,
            )
            self.assertEqual(second["completed_trajectory_count"], 2)
            self.assertEqual(len(calls), 2)
            self.assertEqual(len(set(calls)), 2)
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
