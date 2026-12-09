import json
from pathlib import Path
import shutil
import unittest
import uuid

from dwarf_sim import SurvivalSimulator, make_config

from strategies.heuristic.final_v2c import (
    FINAL_CANDIDATE_ID,
    FINAL_PARAMETER_SHA256,
    FINAL_PARAMETERS_FILE,
    FinalHeuristicV2C,
    load_final_parameters,
    make_final_v2c,
)
from strategies.heuristic.v2c_final_evaluation import (
    build_tasks,
    execute_final_evaluation,
    load_final_protocol,
)
from strategies.heuristic.v2c_optimization import validate_parameters
from strategies.heuristic.v2c_policy import HeuristicV2C
from strategies.heuristic.v2c_research import parameter_sha256


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "V2C_FINAL_EVALUATION_PROTOCOL.json"
OPTIMIZATION_CHECKPOINT = HERE / "results" / "v2c_optimization_nightly" / "checkpoint.json"
RESEARCH_MANIFEST = HERE / "results" / "v2c_research" / "manifest.json"


class FinalPolicyTests(unittest.TestCase):
    def test_versioned_parameters_have_selected_candidate_hash(self):
        parameters = load_final_parameters()
        self.assertEqual(parameter_sha256(parameters), FINAL_PARAMETER_SHA256)
        self.assertTrue(FINAL_PARAMETER_SHA256.startswith(FINAL_CANDIDATE_ID[4:]))
        validate_parameters(parameters)

    def test_factory_matches_direct_v2c_and_is_deterministic(self):
        parameters = load_final_parameters()
        base, extended, hydration = validate_parameters(parameters)
        final_policy = make_final_v2c()
        direct_policy = HeuristicV2C(base, extended, hydration)
        config = make_config(
            "combined_scarcity", years=0.5, seed=611, decision_days=1,
            difficulty="normal", enemies="off", randomized_start=False,
            record_events=False, record_daily=False, record_transitions=False,
        )
        simulator = SurvivalSimulator(config)
        observation, _ = simulator.reset(seed=611)
        final_policy.reset(observation, config.as_dict())
        direct_policy.reset(observation, config.as_dict())
        self.assertEqual(final_policy.score_actions(observation),
                         direct_policy.score_actions(observation))
        self.assertEqual(final_policy.act(observation), direct_policy.act(observation))
        self.assertIsInstance(FinalHeuristicV2C(), HeuristicV2C)

    def test_final_policy_does_not_read_ignored_results(self):
        required = (
            FINAL_PARAMETERS_FILE,
            HERE / "final_v2c.py",
            HERE / "v2c_policy.py",
            HERE / "extended_policy.py",
            HERE / "policy.py",
        )
        for path in required:
            self.assertTrue(path.is_file(), path)
            self.assertNotIn("results", path.relative_to(HERE).parts)
        self.assertIsInstance(make_final_v2c(), FinalHeuristicV2C)

    @unittest.skipUnless(
        OPTIMIZATION_CHECKPOINT.exists() and RESEARCH_MANIFEST.exists(),
        "local original evidence is optional for integrations",
    )
    def test_versioned_parameters_equal_original_and_research_evidence(self):
        expected = load_final_parameters()
        optimization = json.loads(OPTIMIZATION_CHECKPOINT.read_text(encoding="utf-8"))
        from_optimization = optimization["configurations"][FINAL_CANDIDATE_ID][
            "parameters"
        ]
        research = json.loads(RESEARCH_MANIFEST.read_text(encoding="utf-8"))
        from_research = research["frozen_candidates"][FINAL_CANDIDATE_ID]["parameters"]
        self.assertEqual(expected, from_optimization)
        self.assertEqual(expected, from_research)


class FinalEvaluationTests(unittest.TestCase):
    def test_protocol_has_360_tasks_and_unused_reserved_seeds(self):
        protocol = load_final_protocol(PROTOCOL)
        tasks = build_tasks(protocol, smoke=False)
        self.assertEqual(len(tasks), 360)
        self.assertEqual({task["seed"] for task in tasks}, set(range(4901, 4911)))
        used = set()
        for low, high in protocol["seed_audit"]["known_executed_ranges"]:
            used.update(range(low, high + 1))
        self.assertTrue(set(range(4901, 4911)).isdisjoint(used))
        self.assertEqual(len({task["episode_id"] for task in tasks}), 360)

    def test_smoke_plan_never_uses_final_seeds(self):
        protocol = load_final_protocol(PROTOCOL)
        tasks = build_tasks(protocol, smoke=True)
        self.assertEqual(len(tasks), 3)
        self.assertEqual({task["seed"] for task in tasks}, {5501})
        self.assertTrue({task["seed"] for task in tasks}.isdisjoint(range(4901, 4911)))

    def test_checkpoint_resume_skips_completed_episodes(self):
        root = HERE / "results" / ("final_resume_test_" + uuid.uuid4().hex)
        calls = []

        def fake_evaluator(**task):
            horizon = task["horizons"][0]
            episode_id = (
                f"FINAL|{task['policy_id']}|{task['scenario']}|{task['seed']}|"
                f"{task['difficulty']}|{horizon}"
            )
            calls.append(episode_id)
            return [{"episode_id": episode_id}]

        try:
            first = execute_final_evaluation(
                output=root, protocol_path=PROTOCOL, resume=False, smoke=True,
                episode_limit=2, evaluator=fake_evaluator,
            )
            self.assertEqual(first["completed_episode_count"], 2)
            second = execute_final_evaluation(
                output=root, protocol_path=PROTOCOL, resume=True, smoke=True,
                episode_limit=1, evaluator=fake_evaluator,
            )
            self.assertEqual(second["completed_episode_count"], 3)
            self.assertEqual(len(calls), 3)
            self.assertEqual(len(set(calls)), 3)
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
