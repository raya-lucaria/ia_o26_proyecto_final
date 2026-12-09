import copy
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('selection_report',ROOT/'training/minizero/collect_selection.py')
report=importlib.util.module_from_spec(spec);spec.loader.exec_module(report)


def validation_rows(winner=-1):
    return [dict(r,phase='validation',metrics=dict(winner=winner)) for r in report.plan.validation_schedule()]


class ValidationSelectionTest(unittest.TestCase):
    def test_selection_maximizes_validation_points_not_latest_training_step(self):
        rows=validation_rows()
        for row in rows:
            if row['checkpoint_updates']==1024:row['metrics']['winner']=0
        chosen=report.choose_checkpoint(rows)
        self.assertEqual(chosen['selected_updates'],1024)
        self.assertEqual(next(c for c in chosen['candidates'] if c['updates']==1024)['points'],96)

    def test_initial_parent_can_win_and_ties_prefer_fewer_updates(self):
        rows=validation_rows()
        self.assertEqual(report.choose_checkpoint(rows)['selected_updates'],0)
        for row in rows:
            if row['checkpoint_updates'] in [2048,4096]:row['metrics']['winner']=0
        self.assertEqual(report.choose_checkpoint(rows)['selected_updates'],2048)

    def test_selection_rejects_test_train_or_incomplete_validation_rows(self):
        rows=validation_rows();rows[0]['phase']='test'
        with self.assertRaisesRegex(ValueError,'validation rows only'):report.choose_checkpoint(rows)
        rows[0]['phase']='training'
        with self.assertRaisesRegex(ValueError,'validation rows only'):report.choose_checkpoint(rows)
        with self.assertRaisesRegex(ValueError,'48 validation'):report.choose_checkpoint(validation_rows()[:-1])

    def test_seal_requires_exact_model_validation_log_and_zero_test_rounds(self):
        choice=dict(selected_sha256='model',validation_sha256='validation')
        seal=dict(selection_sha256='selection',selected_sha256='model',validation_sha256='validation',test_rounds_before_start=0)
        report.verify_seal(choice,seal,'selection','model','validation')
        bad=copy.deepcopy(seal);bad['test_rounds_before_start']=1
        with self.assertRaisesRegex(ValueError,'sealed selection'):report.verify_seal(choice,bad,'selection','model','validation')
        with self.assertRaisesRegex(ValueError,'frozen model'):report.verify_seal(choice,seal,'selection','other-model','validation')
        with self.assertRaisesRegex(ValueError,'frozen model'):report.verify_seal(choice,seal,'selection','model','other-validation')

    def test_reserved_schedules_are_disjoint_and_balanced(self):
        validation=report.plan.validation_schedule();test=report.plan.test_schedule()
        self.assertEqual(len(validation),336);self.assertEqual(len(test),288)
        self.assertTrue({r['seed'] for r in validation}.isdisjoint({r['seed'] for r in test}))
        for step in report.plan.CHECKPOINTS:
            conditions={(r['opponent'],r['seed'],r['seat']) for r in validation if r['checkpoint_updates']==step}
            self.assertEqual(len(conditions),48)
        for variant in ['selected','parent','v3']:
            self.assertEqual(sum(r['variant']==variant for r in test),96)

    @unittest.skipUnless((ROOT/'training/minizero/albatross-validation-selection-v1/run.json').exists(),'Waiting for measured selection and test')
    def test_archived_choice_is_recomputed_from_validation_and_frozen_before_test(self):
        m,validation,test,chosen,weights=report.validate(ROOT/'training/minizero/albatross-validation-selection-v1')
        self.assertEqual(m['selected_updates'],report.choose_checkpoint(validation)['selected_updates'])
        self.assertEqual(len(test),288)
        self.assertEqual(len(weights),7)


if __name__=='__main__':unittest.main()
