"""Prepare a fixed allocation plan from the previously averaged root matrices."""
import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location('focus_prep_base', Path(__file__).with_name('collect_replication.py'))
replication = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(replication)


def choose_actions(root):
    selected = set()
    for t in [0, 1]:
        u = replication.base.utilities(dict(root, continuation_mode='replan'), t)
        selected.update(sorted(range(16), key=lambda a: (-u[a], a))[:3])
    return sorted(selected)


def prepare():
    source = Path(__file__).with_name('albatross-replanning-replicated-v1')
    manifest, records, roots, grouped = replication.validate(source)
    selected = []
    for r in roots:
        if r['continuation_mode'] != 'replan':
            continue
        keep = {k: r[k] for k in ['seed', 'seat', 'tick', 'horizon_ticks', 'features', 'opponent_features', 'payoffs', 'proxy_policies']}
        keep.update(focus_actions=choose_actions(r), baseline_sample_count=4, split='train')
        selected.append(keep)
    Path(__file__).with_name('albatross-focus-plan.json').write_text(json.dumps(dict(roots=selected), separators=(',', ':')) + '\n')
    variants = ['v3', 'parent-fixed', 'parent-adaptive', 'parent-oracle', 'candidate-fixed', 'candidate-adaptive', 'candidate-oracle']
    evaluation = []
    for opponent, tau in [('proxy-tau0', 0), ('proxy-tau10', 10), ('frozen-v3', -1)]:
        for variant in variants:
            if tau == -1 and variant.endswith('oracle'):
                continue
            for seed in range(75001, 75009):
                for seat in [0, 1]:
                    evaluation.append(dict(index=len(evaluation), variant=variant, opponent=opponent, true_temperature=tau, seed=seed, seat=seat))
    Path(__file__).with_name('albatross-focused-evaluation.json').write_text(json.dumps(dict(rounds=evaluation), separators=(',', ':')) + '\n')
    protocol = dict(experiment='focused continuation refinement then anchored response distillation',
        warm_start='training/minizero/albatross-continuation-v2', cached_roots=str(source),
        refinement=dict(seeds=list(range(72001, 72007)), episodes=12, root_keys='exact cached seed/seat/tick',
            actions='union of top3 own actions per tau on averaged preliminary utility; at most6',
            baseline_samples=4, new_replica_ids=[4, 5, 6, 7], samples_refined_rows=8, samples_other_rows=4,
            all_16_actions_retained=True, budget_active_ms=180000, cohort_use='all old cohort now training; earlier labels are not validation'),
        fresh_validation=dict(seeds=[74001, 74002], episodes=4, seats=[0, 1], max_states_per_episode=1,
            continuation_samples=4, full_action_pairs=256, used_for_model_selection=False),
        training=dict(updates=8192, learning_rate=.003, sampler_seed=91, anchor_every=4,
            anchor='parent response policy and value at tau5 on each training state',
            other_updates='uniform training root then tau0 or tau10 search targets', architecture_changed=False,
            played_episode_counter='unchanged at24; offline updates counted separately', checkpoint_selection='fixed final update count'),
        evaluation=dict(rounds=len(evaluation), seeds=list(range(75001, 75009)), seats=[0, 1], variants=variants,
            opponents=['proxy-tau0', 'proxy-tau10', 'frozen-v3'], oracle_only_on_known_proxy=True,
            primary='candidate-adaptive versus parent-adaptive and v3 on all48 matched rounds',
            timeout_seconds=20, training=False, search=False, automatic_promotion=False),
        limits=['adaptive allocation reuses samples for allocation and targets; estimates are not unbiased confidence bounds',
            'mixed precision: selected rows8 samples, other rows4; report if target greedy leaves allocation',
            'cached physics estimates can differ numerically despite matching features',
            'two seeds and at most4 physical states for fresh target validation',
            'proxy/rival model and MLE remain frozen; oracle is privileged diagnostic information'])
    Path(__file__).with_name('albatross-focused-protocol.json').write_text(json.dumps(protocol, indent=2) + '\n')
    print('focus states:', len(selected), 'focused own rows:', sum(len(r['focus_actions']) for r in selected), 'evaluation rounds:', len(evaluation))


if __name__ == '__main__':
    prepare()
