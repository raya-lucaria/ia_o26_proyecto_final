"""Fix new environment cohorts and evaluation before collecting expanded response data."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIANTS = ['v3', 'parent-fixed', 'parent-adaptive', 'parent-oracle', 'previous-adaptive',
            'candidate-fixed', 'candidate-adaptive', 'candidate-oracle']


def collection_schedule():
    result = []
    for phase, start, seeds in [('training', 76001, 8), ('validation', 77001, 4)]:
        for k in range(seeds):
            for seat in [0, 1]:
                result.append(dict(phase=phase, index=2*k+seat, seed=start+k, seat=seat,
                    profile=k%4+1, true_temperature=(0 if k<4 else 10) if phase=='training' else (0 if k%2==0 else 10),
                    max_states=2 if phase=='training' else 1))
    return result


def evaluation_schedule():
    result = []
    for rival, tau in [('proxy-tau0', 0), ('proxy-tau10', 10), ('frozen-v3', -1)]:
        for variant in VARIANTS:
            if tau == -1 and variant.endswith('oracle'):
                continue
            for seed in range(78001, 78009):
                for seat in [0, 1]:
                    result.append(dict(index=len(result), variant=variant, opponent=rival,
                                       true_temperature=tau, seed=seed, seat=seat))
    return result


def prepare():
    protocol = dict(experiment='expanded interaction data with unchanged response training recipe',
        parent='albatross-continuation-v2', old_roots='albatross-focused-training-v1/refined-roots.jsonl',
        rejected_previous_candidate='albatross-focused-training-v1/candidate-frozen.txt',
        collection=dict(training_episodes=16, validation_episodes=8, profiles={
            1:'strike/jump', 2:'grab/carry', 3:'retreat/recover/return to center', 4:'frozen MiniZero v3 policy'},
            training_seeds=list(range(76001,76009)), validation_seeds=list(range(77001,77005)),
            max_training_states=32,max_validation_states=8,minimum_new_training_states=16,minimum_validation_states=6,
            minimum_training_profiles=3, continuation_samples=4, action_pairs=256, temperatures=[0,10],
            root_horizon_ticks=60, first_macro_ticks=10, timeout_seconds=10,
            controls='paired held-macro and replanning matrices', rejected_episode='discard all roots if any gate or budget failure'),
        training=dict(updates=8192,learning_rate=.003,sampler_seed=91,anchor_every=4,
            anchor='parent response policy and value at tau5', temperatures=[0,10],
            sampler='equal probability old/new bank, then uniform state; independent of anchor index',
            old_bank_states=21, architecture='unchanged 25->16->17,705 parameters',
            played_episode_counter='24 unchanged; offline SGD counted separately',
            checkpoint='fixed final update count; no tuning on held-out roots or duels'),
        evaluation=dict(rounds=len(evaluation_schedule()),seeds=list(range(78001,78009)),seats=[0,1],
            variants=VARIANTS, opponents=['proxy-tau0','proxy-tau10','frozen-v3'],timeout_seconds=20,
            primary=['candidate-adaptive vs parent-adaptive','candidate-adaptive vs v3'],
            previous_candidate='frozen rejected candidate from focused run, diagnostic only',
            oracle='privileged diagnostic; excluded for unknown-temperature v3',search=False,training=False,
            bootstrap='10000 percentile resamples by environment seed,Random95,exploratory with only8 clusters',
            automatic_promotion=False),
        limits=['new states are on scripted or v3 trajectories, labels still use frozen parent/proxy continuations',
                'old bank has mixed Monte Carlo precision8/4; new bank uniform4',
                'new data and equal bank weighting jointly change training distribution',
                'root features do not describe full articulated pose; replay tolerances remain unchanged',
                'four validation seeds and at most8 states remain small',
                'critic is approximate; policy imitation need not improve combat performance'])
    for name, data in [('albatross-expanded-collection.json',dict(rounds=collection_schedule())),
                       ('albatross-expanded-evaluation.json',dict(rounds=evaluation_schedule())),
                       ('albatross-expanded-protocol.json',protocol)]:
        (HERE/name).write_text(json.dumps(data,indent=2)+'\n')
    print('Collection episodes:',len(collection_schedule()),'evaluation duels:',len(evaluation_schedule()))


if __name__=='__main__':
    prepare()
