import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('expanded_report',ROOT/'training/minizero/collect_expanded.py')
report=importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def pair(seed=76001,seat=0,profile=1,tick=100):
    result=[]
    for mode in ['hold','replan']:
        root=dict(seed=seed,seat=seat,tick=tick,horizon_ticks=60,interaction_flags=1,
                  split='train',collection_profile=profile,continuation_mode=mode,
                  continuation_samples=1 if mode=='hold' else 4,target_temperatures=[0,10],
                  features=[0.]*24,opponent_features=[0.]*24,payoffs=[0.]*(256 if mode=='hold' else 512),
                  payoff_samples=[] if mode=='hold' else [0.]*2048,
                  proxy_policies=[1/16]*32,target_policies=[1/16]*32,target_values=[0.,0.])
        result.append(root)
    return result


class ExpandedReportTest(unittest.TestCase):
    def test_all_profiles_have_both_training_temperatures_and_seats(self):
        rounds=report.plan.collection_schedule()
        self.assertEqual(len(rounds),24)
        train=[r for r in rounds if r['phase']=='training']
        for profile in range(1,5):
            selected=[r for r in train if r['profile']==profile]
            self.assertEqual({(r['true_temperature'],r['seat']) for r in selected},{(0,0),(0,1),(10,0),(10,1)})

    def test_fresh_validation_and_duels_are_separated_by_environment_seed(self):
        rounds=report.plan.collection_schedule()
        train={r['seed'] for r in rounds if r['phase']=='training'}
        validation={r['seed'] for r in rounds if r['phase']=='validation'}
        evaluation=report.plan.evaluation_schedule()
        self.assertTrue(train.isdisjoint(validation))
        self.assertTrue((train|validation).isdisjoint({r['seed'] for r in evaluation}))
        self.assertEqual(len(evaluation),352)
        self.assertEqual(sum(r['variant']=='previous-adaptive' for r in evaluation),48)
        self.assertFalse(any(r['variant'].endswith('oracle') and r['true_temperature']==-1 for r in evaluation))

    def test_new_roots_require_complete_paired_controls_and_four_raw_continuations(self):
        roots=pair()
        result=report.validate_pairs(roots,report.plan.collection_schedule(),[0.]*705)
        self.assertEqual(len(result),1)
        with self.assertRaisesRegex(ValueError,'Missing or duplicate'):
            report.validate_pairs(roots[:1],report.plan.collection_schedule(),[0.]*705)
        roots[1]['payoff_samples'][0]=.2
        with self.assertRaisesRegex(ValueError,'mean differs'):
            report.validate_pairs(roots,report.plan.collection_schedule(),[0.]*705)

    def test_profiles_and_state_budgets_are_verified_against_fixed_schedule(self):
        roots=pair(profile=4)
        with self.assertRaisesRegex(ValueError,'provenance'):
            report.validate_pairs(roots,report.plan.collection_schedule(),[0.]*705)
        roots=pair(tick=100)+pair(tick=200)+pair(tick=300)
        with self.assertRaisesRegex(ValueError,'state budget'):
            report.validate_pairs(roots,report.plan.collection_schedule(),[0.]*705)

    def test_late_root_or_unpaired_pose_is_rejected(self):
        roots=pair(tick=440)
        with self.assertRaisesRegex(ValueError,'timeout'):
            report.validate_pairs(roots,report.plan.collection_schedule(),[0.]*705)
        roots=pair()
        roots[1]['features'][0]=.01
        with self.assertRaisesRegex(ValueError,'physical root'):
            report.validate_pairs(roots,report.plan.collection_schedule(),[0.]*705)

    def test_coverage_counts_overlapping_physical_states(self):
        roots=[pair()[1],pair(seed=76002,profile=2)[1]]
        roots[0]['interaction_flags']=1|4|8
        roots[1]['interaction_flags']=2|8
        c=report.coverage(roots)
        self.assertEqual(c['states'],2)
        self.assertEqual(c['overlapping_flags'],dict(near=1,edge=1,grip=1,recovery=2))

    @unittest.skipUnless((ROOT/'training/minizero/albatross-expanded-training-v1/run.json').exists(),'Waiting for expanded measured run')
    def test_measured_expansion_preserves_frozen_banks_and_recipe(self):
        m,records,old,new,validation,weights=report.validate(ROOT/'training/minizero/albatross-expanded-training-v1')
        self.assertGreater(len(old)+len(new),len(old))
        self.assertEqual(m['optimizer_updates'],8192)
        self.assertNotEqual(weights['candidate-frozen.txt'],weights['initial-response.txt'])
        self.assertGreaterEqual(len(validation),6)
        self.assertEqual(len(records),376)


if __name__=='__main__':
    unittest.main()
