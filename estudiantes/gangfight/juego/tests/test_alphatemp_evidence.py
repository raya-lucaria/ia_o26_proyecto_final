import importlib.util
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('alphatemp_audit',ROOT/'training/minizero/alphatemp-v1/audit.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class AlphaTempEvidenceTests(unittest.TestCase):
    def test_published_evidence_and_validation_selection(self):
        result=module.audit(ROOT)
        self.assertEqual(result['selected_game'],32)
        self.assertEqual(result['training_examples'],5293)
        self.assertEqual(result['test_cases'],96)
    def test_only_alphatemp_in_family_selector(self):
        text=(ROOT/'Assets/GangFight/Runtime/MatchDirector.cs').read_text()
        block=text.split('MiniZeroRivals =',1)[1].split('};',1)[0]
        self.assertIn('"AlphaTemp"',block)
        self.assertEqual(block.count('SessionMiniZeroRole,'),1)
