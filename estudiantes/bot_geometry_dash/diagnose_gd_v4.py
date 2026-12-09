"""Offline/local Geometry Dash diagnostics. Run from bot_geometry_dash.
No training, no changes to repo or checkpoint. Geode: sync ON, auto restart OFF.
"""
import argparse
import csv
import json
import math
import random
import sys
from pathlib import Path
from collections import Counter

# Allow running a downloaded script while cwd is the repository's bot folder.
sys.path.insert(0, str(Path.cwd()))
from gd_bridge import encode_observation, KIND_HAZARD
from gd_session import StrictSession
from gd_planner import PredictiveExpert, NoPlan

RULE_DISTANCES = (25, 28, 30, 32, 34, 35, 38, 40, 45, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100)
ADAPTIVE_DISTANCES = (28, 30, 32, 34, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100)
POLICIES = ('idle', 'hold', 'random', *(f'rule{d}' for d in RULE_DISTANCES), *(f'adaptive{d}' for d in ADAPTIVE_DISTANCES), 'model_greedy', 'model_sample', 'planner')


def hazards(state):
    return [o for o in state.get('objects', []) if len(o) == 6 and int(o[4]) == KIND_HAZARD]


def ahead(state):
    # Object x is treated as its center here; verify against telemetry.
    return sorted((o for o in hazards(state) if o[0] >= 0), key=lambda o: o[0] - o[2]/2)


def fmt(v):
    return '-' if v is None else f'{v:.3f}'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--model', type=Path)
    ap.add_argument('--policies', nargs='+', choices=POLICIES,
                    default=['rule45', 'adaptive65', 'adaptive75', 'adaptive80', 'adaptive85', 'adaptive90', 'adaptive95'])
    ap.add_argument('--episodes', type=int, default=1, help='Episodes per policy')
    ap.add_argument('--max-steps', type=int, default=12000)
    ap.add_argument('--output', type=Path, default=Path.home()/'GD-Training'/'logs'/'diagnostics_v2.csv')
    ap.add_argument('--port', type=int, default=5555)
    ap.add_argument('--min-win-x', type=float, default=None, help='Optional minimum terminal x for a credible win')
    ap.add_argument('--min-win-percent', type=float, default=99.0, help='Minimum terminal percent for a credible win')
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--half-width', type=float, default=18.5)
    ap.add_argument('--clearance', type=float, default=22.0)
    args = ap.parse_args()
    if args.episodes < 1 or args.max_steps < 1:
        ap.error('episodes and max-steps must be positive')
    rng = random.Random(args.seed)
    model = None
    if any(p.startswith('model_') for p in args.policies):
        if args.model is None or not args.model.is_file():
            ap.error('Specify an existing .pt checkpoint with --model')
        import torch
        from train_rl import ActorCritic
        torch.set_num_threads(1)
        torch.manual_seed(args.seed)
        model = ActorCritic()
        model.load_state_dict(torch.load(args.model, map_location='cpu', weights_only=True))
        model.eval()
        print('Loaded checkpoint:', args.model, flush=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fields = ['policy','episode','step','next_step','x','y','vy','speed','mode','on_ground',
              'percent','objects','hazards','hazards_ahead','nearest_dx','nearest_edge','nearest_dy',
              'nearest_w','nearest_h','nearest_subtype','nearest_world_x','action','next_prev_hold',
              'p_hold','p_hold_without_hazards','next_percent','next_dead','next_won',
              'next_x','next_y','level_length','threshold','outcome','state_json','next_state_json','planner_error']
    reference_start = None
    with args.output.open('w', newline='', encoding='utf-8') as f, StrictSession(port=args.port, timeout=10) as session:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        try:
            for policy in args.policies:
                for ep in range(1, args.episodes+1):
                    # With auto_restart OFF, explicitly restart from the last received state.
                    state = session.reset()
                    expert = PredictiveExpert(args.half_width, args.clearance)
                    if state.get('dead') or state.get('won') or state.get('step') != 0:
                        raise RuntimeError(f'Reset not confirmed: step={state.get("step")} dead={state.get("dead")} won={state.get("won")}. Check sync ON, auto restart OFF; restart GD and rerun.')
                    start = float(state['x'])
                    if reference_start is None:
                        reference_start = start
                    if abs(start-reference_start)>5:
                        raise RuntimeError(f'Inconsistent start x: {start} vs {reference_start}. Stop and inspect reset.')
                    print(f'\nSTART {policy} #{ep}: x={start:.2f}, pct={state.get("percent")}, step={state.get("step")}', flush=True)
                    c = Counter()
                    min_edge = math.inf
                    max_pct = float(state.get('percent',0))
                    prev_action = 0
                    max_mask_diff = 0.0
                    p_min, p_max = 1.0, 0.0
                    for i in range(args.max_steps):
                        hs = hazards(state)
                        forward = ahead(state)
                        nearest = forward[0] if forward else None
                        edge = nearest[0]-nearest[2]/2 if nearest else None
                        if edge is not None:
                            min_edge = min(min_edge, edge)
                        ground = bool(state.get('on_ground'))
                        c['hazard_frames'] += bool(hs)
                        c['ahead_frames'] += bool(forward)
                        c['object_frames'] += bool(state.get('objects'))
                        c['ground_frames'] += ground
                        p_hold = p_mask = None
                        threshold = None
                        planner_error = ''
                        if policy == 'planner':
                            try: action = expert.action(state)
                            except NoPlan as exc:
                                planner_error = str(exc); action = 0
                                print('NO_PLAN:', planner_error, flush=True)
                        elif policy == 'idle': action = 0
                        elif policy == 'hold': action = 1
                        elif policy == 'random': action = rng.randrange(2)
                        elif policy.startswith(('rule', 'adaptive')):
                            threshold = int(policy[4:]) if policy.startswith('rule') else 45
                            if policy.startswith('adaptive') and nearest is not None:
                                # Only intended for simple ground-level cube spikes at fixed speed.
                                gaps = [o[0]-nearest[0] for o in forward[1:] if o[0]-nearest[0] > 1 and abs(o[1]-nearest[1]) < 10]
                                if gaps and 70 <= min(gaps) <= 100:
                                    threshold = int(policy[len('adaptive'):])
                            action = int(ground and edge is not None and edge <= threshold)
                        else:
                            obs = encode_observation(state)
                            masked = list(obs)
                            for j, o in enumerate(state.get('objects', [])[:24]):
                                if int(o[4]) == KIND_HAZARD:
                                    # Zero only hazard slots, preserving positions of other objects.
                                    k = 16+11*j
                                    masked[k:k+11] = [0.0]*11
                            with torch.inference_mode():
                                logits, _ = model(torch.tensor([obs, masked], dtype=torch.float32))
                                probs = torch.softmax(logits, dim=-1)
                                p_hold = probs[0,1].item()
                                p_mask = probs[1,1].item()
                                action = int(logits[0].argmax().item()) if policy == 'model_greedy' else int(torch.multinomial(probs[0], 1).item())
                            if hs:
                                max_mask_diff = max(max_mask_diff, abs(p_hold-p_mask))
                            p_min, p_max = min(p_min,p_hold), max(p_max,p_hold)
                        c['steps'] += 1
                        c['hold'] += action
                        c['ground_hold'] += ground and action
                        c['presses'] += action == 1 and prev_action == 0
                        prev_action = action
                        nxt = session.step(action)
                        terminal = bool(nxt.get('dead') or nxt.get('won'))
                        if not terminal:
                            c['checked'] += 1
                            c['action_mismatch'] += int(bool(nxt.get('prev_hold')) != bool(action))
                            c['step_gap'] += int(nxt.get('step') != state.get('step',0)+1)
                        max_pct = max(max_pct,float(nxt.get('percent',0)))
                        credible_win = (bool(nxt.get('won')) and not bool(nxt.get('dead'))
                            and float(nxt.get('percent',0)) >= args.min_win_percent
                            and float(nxt.get('level_length',0)) > 0
                            and float(nxt.get('x',0)) >= 0.95*float(nxt.get('level_length',0))
                            and (args.min_win_x is None or float(nxt.get('x',0)) >= args.min_win_x))
                        outcome = ('NO_PLAN' if planner_error else 'WIN' if credible_win else 'INVALID_WIN' if nxt.get('won') else
                                   'DEAD' if nxt.get('dead') else 'LIMIT' if i == args.max_steps-1 else '')
                        writer.writerow(dict(policy=policy,episode=ep,step=state.get('step'),next_step=nxt.get('step'),
                            x=state.get('x'),y=state.get('y'),vy=state.get('vy'),speed=state.get('speed'),mode=state.get('mode'),
                            on_ground=ground,percent=state.get('percent'),objects=len(state.get('objects',[])),
                            hazards=len(hs),hazards_ahead=len(forward),nearest_dx=nearest[0] if nearest else None,
                            nearest_edge=edge,nearest_dy=nearest[1] if nearest else None,nearest_w=nearest[2] if nearest else None,
                            nearest_h=nearest[3] if nearest else None,nearest_subtype=nearest[5] if nearest else None,
                            nearest_world_x=float(state['x'])+nearest[0] if nearest else None,action=action,
                            next_prev_hold=nxt.get('prev_hold'),p_hold=p_hold,p_hold_without_hazards=p_mask,
                            next_percent=nxt.get('percent'),next_dead=nxt.get('dead'),next_won=nxt.get('won'),
                            next_x=nxt.get('x'),next_y=nxt.get('y'),level_length=state.get('level_length'),
                            threshold=threshold,outcome=outcome,state_json=json.dumps(state,separators=(',',':')),
                            next_state_json=json.dumps(nxt,separators=(',',':')),planner_error=planner_error))
                        state = nxt
                        if terminal or planner_error:
                            break
                    f.flush()
                    n = c['steps']
                    result = outcome
                    print(f'END {policy} #{ep}: {result} | pct={max_pct:.2f}% | steps={n} | '
                          f'x={float(state.get("x",0)):.2f} | hold={100*c["hold"]/n:.1f}% | presses={c["presses"]} | '
                          f'object_frames={c["object_frames"]} | hazard_frames={c["hazard_frames"]} | ahead_frames={c["ahead_frames"]} | '
                          f'min_edge={fmt(min_edge if math.isfinite(min_edge) else None)} | '
                          f'action_mismatch={c["action_mismatch"]}/{c["checked"]} | step_gaps={c["step_gap"]}', flush=True)
                    if result == 'INVALID_WIN':
                        print('INVALID WIN terminal state:', json.dumps(state), flush=True)
                    if c['ground_frames']:
                        print(f'  ground_hold={100*c["ground_hold"]/c["ground_frames"]:.1f}%', flush=True)
                    if policy.startswith('model_'):
                        print(f'  p_hold range={p_min:.3f}..{p_max:.3f} | max_hazard_mask_delta={max_mask_diff:.3f}', flush=True)
        finally:
            f.flush()
    print('CSV:', args.output, flush=True)


if __name__ == '__main__':
    main()
