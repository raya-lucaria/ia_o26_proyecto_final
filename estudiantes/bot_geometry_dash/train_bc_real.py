"""Train the repository's existing ActorCritic on credible local GD expert CSVs.
Run from bot_geometry_dash. No live game connection and no source modifications.
"""
import argparse
import csv
import glob
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import torch
from torch import nn
from gd_bridge import encode_observation, OBS_DIM
from train_rl import ActorCritic


def resolve(patterns):
    files = sorted({Path(p).resolve() for pat in patterns for p in glob.glob(str(Path(pat).expanduser())) if Path(p).is_file()})
    if not files:
        raise ValueError(f'No files matched: {patterns}')
    return files


def truth(v):
    return str(v).lower() in ('true', '1')


def read_files(files, label):
    obs, actions, ground = [], [], []
    for path in files:
        groups = defaultdict(list)
        with path.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            required = {'state_json','policy','episode','outcome','action','step','next_step','next_x','next_won','next_dead','next_prev_hold','next_percent','level_length'}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError(f'{path.name}: missing full observation or diagnostic columns; recollect with v3')
            for row in reader:
                groups[row['policy'], row['episode']].append(row)
        accepted = rejected = n = jumps = 0
        # Exact duplicate observations within a file are not counted repeatedly.
        seen = set()
        for (policy, episode), rows in groups.items():
            last = rows[-1]
            try:
                states = [json.loads(r['state_json']) for r in rows]
                length = float(last['level_length'])
                end_x = float(last['next_x'])
                valid = ((policy.startswith(('rule','adaptive')) or policy=='planner') and last['outcome']=='WIN'
                         and truth(last['next_won']) and not truth(last['next_dead'])
                         and float(last['next_percent']) >= 99 and length > 0
                         and end_x >= 0.95*length and int(rows[0]['step'])==0
                         and abs(float(states[0]['x'])) <= 5
                         and len(rows) >= 20 and any(int(r['action'])==1 for r in rows))
                for i,(r,s) in enumerate(zip(rows,states)):
                    if s.get('dead') or s.get('won') or s.get('mode')!='cubo' or s.get('dual') or s.get('mini') or s.get('upside_down'):
                        valid=False
                    if int(r['action']) not in (0,1) or int(r['next_step']) != int(r['step'])+1:
                        valid=False
                    if i<len(rows)-1:
                        if truth(r['next_dead']) or truth(r['next_won']) or truth(r['next_prev_hold']) != bool(int(r['action'])) or int(rows[i+1]['step']) != int(r['next_step']):
                            valid=False
                if not valid:
                    rejected += 1; continue
                accepted += 1
                for r,s in zip(rows,states):
                    v=encode_observation(s); a=int(r['action']); g=bool(s.get('on_ground'))
                    if len(v)!=OBS_DIM or not all(math.isfinite(x) for x in v):
                        raise ValueError('Invalid observation vector')
                    key=(tuple(round(float(x),5) for x in v),a)
                    if key in seen: continue
                    seen.add(key); obs.append(v); actions.append(a); ground.append(g)
                    n+=1; jumps+=a
            except (ValueError,KeyError,TypeError,IndexError) as e:
                raise ValueError(f'{path.name} {policy}/{episode}: {e}') from e
        print(f'{label} {path.name}: accepted={accepted}, rejected={rejected}, unique_rows={n}, hold={jumps}',flush=True)
    if not obs or not any(actions) or all(actions):
        raise ValueError(f'{label}: need credible wins with both actions')
    return torch.tensor(obs,dtype=torch.float32), torch.tensor(actions,dtype=torch.long), torch.tensor(ground,dtype=torch.bool)


@torch.no_grad()
def metrics(model,x,y):
    model.eval(); logits,_=model(x); pred=logits.argmax(1)
    tp=int(((pred==1)&(y==1)).sum()); fp=int(((pred==1)&(y==0)).sum()); fn=int(((pred==0)&(y==1)).sum()); tn=int(((pred==0)&(y==0)).sum())
    precision=tp/max(1,tp+fp); recall=tp/max(1,tp+fn); f1=2*precision*recall/max(1e-12,precision+recall)
    return f1,precision,recall,(tp,fp,fn,tn)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train',nargs='+',required=True);p.add_argument('--val',nargs='+',required=True)
    p.add_argument('--save',type=Path,required=True);p.add_argument('--load',type=Path)
    p.add_argument('--epochs',type=int,default=80);p.add_argument('--seed',type=int,default=42)
    p.add_argument('--lr',type=float,default=0.001);p.add_argument('--positive-weight',type=float,default=0,help='0 = sqrt(class imbalance), capped at 40')
    args=p.parse_args();torch.set_num_threads(2);torch.manual_seed(args.seed)
    if args.epochs<1 or args.lr<=0 or args.positive_weight<0: p.error('Invalid training settings')
    if args.save.exists(): p.error('Output exists; choose a new checkpoint name')
    if args.load and not args.load.is_file(): p.error('Checkpoint to load does not exist')
    train=resolve(args.train);val=resolve(args.val)
    if set(train)&set(val):p.error('Train and validation files overlap. Use different level layouts.')
    x,y,g=read_files(train,'TRAIN');vx,vy,vg=read_files(val,'VAL')
    npos=int(y.sum());nneg=len(y)-npos
    weight=args.positive_weight or min(40.,max(1.,math.sqrt(nneg/npos)))
    print(f'Train: {len(y)} rows, {npos} hold; validation: {len(vy)} rows, {int(vy.sum())} hold; positive weight={weight:.2f}')
    if npos<30:print('WARNING: very few distinct positive examples; collect more varied levels.',flush=True)
    model=ActorCritic()
    if args.load:
        model.load_state_dict(torch.load(args.load,map_location='cpu',weights_only=True));print('Loaded:',args.load)
    optimizer=torch.optim.Adam(model.parameters(),lr=args.lr)
    weights=torch.tensor([1.,weight]);criterion=nn.CrossEntropyLoss(weight=weights,reduction='none')
    best=-1.; best_epoch=0
    args.save.parent.mkdir(parents=True,exist_ok=True)
    for epoch in range(1,args.epochs+1):
        model.train();total=0.
        for ids in torch.randperm(len(y)).split(256):
            logits,_=model(x[ids]);losses=criterion(logits,y[ids]);
            # Reduce easy airborne negative dominance; keep all positive decisions.
            rowweight=torch.where(g[ids] | (y[ids]==1),1.,0.25)
            loss=(losses*rowweight).sum()/rowweight.sum();optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step();total+=float(loss.detach())*len(ids)
        f1,pr,rc,counts=metrics(model,vx,vy)
        if epoch==1 or epoch%5==0 or epoch==args.epochs:
            print(f'Epoch {epoch:3d}/{args.epochs}: loss={total/len(y):.4f} val_F1={f1:.3f} precision={pr:.3f} recall={rc:.3f} TP/FP/FN/TN={counts}',flush=True)
        if f1>best:
            best=f1;best_epoch=epoch;torch.save(model.state_dict(),args.save)
        if epoch-best_epoch>=25:
            print('Early stopping: no improvement in validation F1 for 25 epochs');break
    print(f'Best validation F1={best:.3f}, epoch={best_epoch}; checkpoint={args.save}')
    if best <= 0:
        print('WARNING: no correctly predicted jump in validation. Do not start PPO; collect more varied demonstrations or tune class weighting.')
    print('Offline action classification is not a completion rate. Evaluate live on held-out levels before PPO.')

if __name__=='__main__':main()
