"""Predeclare checkpoint selection by validation and an independent one-pass test."""
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
CHECKPOINTS=[0,512,1024,2048,4096,6144,8192]


def validation_schedule():
    result=[]
    for rival,tau in [('proxy-tau0',0),('proxy-tau10',10),('frozen-v3',-1)]:
        for seed in range(79001,79009):
            for seat in [0,1]:
                for updates in CHECKPOINTS:
                    result.append(dict(index=len(result),variant='checkpoint-'+str(updates),checkpoint_updates=updates,
                        opponent=rival,true_temperature=tau,seed=seed,seat=seat))
    return result


def test_schedule():
    result=[]
    for rival,tau in [('proxy-tau0',0),('proxy-tau10',10),('frozen-v3',-1)]:
        for seed in range(80001,80017):
            for seat in [0,1]:
                for variant in ['selected','parent','v3']:
                    result.append(dict(index=len(result),variant=variant,checkpoint_updates=-1,
                        opponent=rival,true_temperature=tau,seed=seed,seat=seat))
    return result


def prepare():
    protocol=dict(experiment='checkpoint selection on gameplay validation, then one-pass independent test',
        data='albatross-expanded-training-v1',train=dict(old_states=21,new_states=28,
            seeds='old72001..72006;new76001..76008',bank_sampler='0.5 old/new then uniform state',
            updates=8192,checkpoints=CHECKPOINTS,learning_rate=.003,sampler_seed=91,anchor_every=4,
            anchor='parent policy and value at tau5',other_targets='search tau0/tau10',
            architecture='25->16->17;705 parameters',played_game_counter='unchanged24'),
        validation=dict(role='checkpoint selection only; no gradients',seeds=list(range(79001,79009)),
            rounds=len(validation_schedule()),conditions_per_checkpoint=48,inference='adaptive for all checkpoints',
            metric='highest total integer points: win2/draw1/loss0; equivalent mean score win1/draw0.5/loss0',
            tie_break='smallest checkpoint update count',initial_checkpoint_competes=True,
            checkpoints_fixed_before_training=True,root_validation770xx='previously inspected development diagnostic; not selection criterion here'),
        test=dict(role='one pass after selected weights and validation log are sealed',seeds=list(range(80001,80017)),
            rounds=len(test_schedule()),conditions_per_variant=96,variants=['selected','parent','v3'],
            used_for_selection=False,used_for_gradients=False,reselection_after_test=False,
            selection_seal='selection.json and selected-response.txt saved before first test; test-start.json records both hashes',
            bootstrap='10000 percentile resamples by16 environment seeds, Random95,exploratory',
            automatic_game_promotion=False),
        shared=dict(opponents=['proxy-tau0','proxy-tau10','frozen-v3'],seats=[0,1],timeout_seconds=20,
            search=False,weights_frozen_during_duels=True),
        limits=['validation winner can overfit8 seeds and7 checkpoints; validation score is optimistic',
            'test includes16 seeds, only3 frozen opponent types, one SGD seed; no universal strength claim',
            'training labels and value critic remain approximate',
            'after reporting this test, any further tuning needs a new independent final test',
            'previous780xx/750xx duels are development evidence, never this final test'])
    for filename,data in [('albatross-selection-validation.json',dict(rounds=validation_schedule())),
                           ('albatross-selection-test.json',dict(rounds=test_schedule())),
                           ('albatross-selection-protocol.json',protocol)]:
        (HERE/filename).write_text(json.dumps(data,indent=2)+'\n')
    print('Checkpoints:',CHECKPOINTS,'validation:',len(validation_schedule()),'test:',len(test_schedule()))


if __name__=='__main__':prepare()
