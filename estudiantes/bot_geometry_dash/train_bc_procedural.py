"""Offline BC on generated flat-cube layouts using the calibrated planner.
No Geometry Dash connection. Uses the existing 280-input ActorCritic and encoder.
Model and collision envelope are approximate; simulated wins are not real wins.
"""
from __future__ import annotations
import argparse, json, math, random
from pathlib import Path
from dataclasses import dataclass
import numpy as np
import torch
from torch import nn
from gd_bridge import encode_observation, OBS_DIM
from gd_planner import PredictiveExpert, NoPlan, DX, JUMP_TICKS, PROFILE, GROUND_Y
from train_rl import ActorCritic

HALF_WIDTH, CLEARANCE = 18.5, 22.0

@dataclass
class Layout:
    centers: tuple[float, ...]
    end: float

class FlatCube:
    def __init__(self, layout):
        self.layout=layout
        self.centers=np.array(layout.centers, dtype=float)
        self.visible=np.r_[0., self.centers] # origin object observed in real bridge
        self.x=0.; self.age=0; self.step_n=0; self.prev=0; self.dead=False; self.won=False
    def state(self):
        h=float(PROFILE[self.age]); y=GROUND_Y+h
        vy=0. if not self.age else 10.964-.216*(self.age-1)
        lo=np.searchsorted(self.visible,self.x-60.,side='left')
        hi=np.searchsorted(self.visible,self.x+600.,side='right')
        objects=[[float(c-self.x),-h,6.,12.,2,2] for c in self.visible[lo:min(hi,lo+24)]]
        return dict(x=self.x,y=y,vy=vy,on_ground=self.age==0 and self.step_n>=2,
                    upside_down=False,mini=False,dual=False,mode='cubo',speed=.9,
                    prev_hold=bool(self.prev),objects=objects)
    def step(self,a):
        if self.dead or self.won: raise RuntimeError('terminal')
        if self.step_n>=2:
            if self.age==0 and a: self.age=1
            elif self.age: self.age=(self.age+1)%JUMP_TICKS
            self.x+=DX
        self.step_n+=1; self.prev=int(a)
        i=np.searchsorted(self.centers,self.x-HALF_WIDTH,side='left')
        self.dead=bool(i<len(self.centers) and self.centers[i]<=self.x+HALF_WIDTH and PROFILE[self.age]<CLEARANCE)
        self.won=not self.dead and self.x>=self.layout.end

def random_layout(rng):
    # Editor-compatible 7.5-unit grid, mixed single spikes, clusters and gaps.
    n=rng.randint(5,15)
    x=rng.choice(range(105,331,15)); centers=[float(x)]
    gaps=[15,30,60,67.5,75,90,105,120,135,150,165,180,210,240,270,330]
    weights=[1,2,1,1,2,4,2,4,2,3,3,4,4,4,3,2]
    for _ in range(n-1):
        x+=rng.choices(gaps,weights,k=1)[0]; centers.append(float(x))
    return Layout(tuple(centers),x+rng.choice([180,210,240,300]))

def expert_episode(layout, collect=False):
    env=FlatCube(layout); expert=PredictiveExpert(HALF_WIDTH,CLEARANCE)
    obs=[]; act=[]
    while not (env.dead or env.won):
        s=env.state()
        try: a=expert.action(s)
        except NoPlan: return None
        # Keep all jump decisions, dense ground negatives near hazards and sparse airborne negatives.
        # Sampling is independent of validation and does not alter the policy's action.
        near=any(0<=o[0]<=155 and o[4]==2 and abs(s['x']+o[0])>.1 for o in s['objects'])
        keep=a or env.step_n<4 or (s['on_ground'] and (near or env.step_n%4==0)) or (not s['on_ground'] and env.step_n%12==0)
        if collect and keep:
            obs.append(encode_observation(s)); act.append(a)
        env.step(a)
    if not env.won: return None
    return (np.asarray(obs,dtype=np.float32),np.asarray(act,dtype=np.int64)) if collect else True

def generate(n,seed,label,seen,collect):
    rng=random.Random(seed); layouts=[]; xs=[]; ys=[]; tries=0
    while len(layouts)<n and tries<max(200,n*50):
        tries+=1; lv=random_layout(rng)
        if lv.centers in seen: continue
        seen.add(lv.centers)
        out=expert_episode(lv,collect)
        if out is None: continue
        layouts.append(lv)
        if collect: xs.append(out[0]); ys.append(out[1])
        if len(layouts)%25==0 or len(layouts)==n:
            print(f'{label}: {len(layouts)}/{n} solved layouts ({tries} candidates)',flush=True)
    if len(layouts)<n: raise RuntimeError(f'{label}: only {len(layouts)} solved layouts in {tries} candidates')
    if not collect: return layouts,None,None
    x=torch.from_numpy(np.concatenate(xs)); y=torch.from_numpy(np.concatenate(ys))
    print(f'{label}: {len(y)} observations, {int(y.sum())} jump decisions',flush=True)
    return layouts,x,y

@torch.inference_mode()
def rollout(model,layouts):
    # Closed-loop greedy evaluation, no planner and no grounding override.
    envs=[FlatCube(lv) for lv in layouts]; model.eval(); active=list(range(len(envs)))
    while active:
        x=torch.tensor([encode_observation(envs[i].state()) for i in active],dtype=torch.float32)
        logits,_=model(x)
        for i,a in zip(active,logits.argmax(1).tolist()): envs[i].step(a)
        active=[i for i in active if not (envs[i].won or envs[i].dead)]
    wins=sum(e.won for e in envs); progress=float(np.mean([min(1.,e.x/e.layout.end) for e in envs]))
    return wins,progress

@torch.inference_mode()
def classification(model,x,y):
    model.eval(); preds=[]
    for batch in x.split(4096): preds.append(model(batch)[0].argmax(1))
    p=torch.cat(preds); tp=int(((p==1)&(y==1)).sum()); fp=int(((p==1)&(y==0)).sum()); fn=int(((p==0)&(y==1)).sum())
    return 2*tp/max(1,2*tp+fp+fn),tp,fp,fn

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train-levels',type=int,default=300); p.add_argument('--val-levels',type=int,default=40); p.add_argument('--test-levels',type=int,default=40)
    p.add_argument('--epochs',type=int,default=30); p.add_argument('--seed',type=int,default=42); p.add_argument('--threads',type=int,default=4)
    p.add_argument('--save',type=Path,required=True); p.add_argument('--lr',type=float,default=.001)
    args=p.parse_args()
    if min(args.train_levels,args.val_levels,args.test_levels,args.epochs,args.threads)<1 or args.lr<=0:p.error('positive sizes, epochs, threads and lr required')
    meta=args.save.with_suffix('.json')
    if args.save.exists() or meta.exists():p.error('Output exists; choose a new filename')
    torch.set_num_threads(args.threads); torch.manual_seed(args.seed)
    seen=set()
    train,x,y=generate(args.train_levels,args.seed,'TRAIN',seen,True)
    val,vx,vy=generate(args.val_levels,args.seed+100000,'VAL',seen,True)
    test,_,_=generate(args.test_levels,args.seed+200000,'TEST',seen,False)
    model=ActorCritic(); opt=torch.optim.Adam(model.parameters(),lr=args.lr)
    weight=min(40.,max(1.,math.sqrt((len(y)-int(y.sum()))/max(1,int(y.sum())))))
    criterion=nn.CrossEntropyLoss(weight=torch.tensor([1.,weight]))
    args.save.parent.mkdir(parents=True,exist_ok=True); best=(-1,-1.,-1.); best_epoch=0
    for ep in range(1,args.epochs+1):
        model.train(); total=0.
        for ids in torch.randperm(len(y)).split(512):
            logits,_=model(x[ids]); loss=criterion(logits,y[ids]); opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(),1.); opt.step(); total+=float(loss.detach())*len(ids)
        if ep==1 or ep%5==0 or ep==args.epochs:
            f1,tp,fp,fn=classification(model,vx,vy); wins,prog=rollout(model,val); score=(wins,prog,f1)
            print(f'Epoch {ep:3d}/{args.epochs}: loss={total/len(y):.4f} val_F1={f1:.3f} TP/FP/FN={tp}/{fp}/{fn} SIM_val_wins={wins}/{len(val)} SIM_val_mean_pct={100*prog:.2f}',flush=True)
            if score>best:
                best=score; best_epoch=ep; torch.save(model.state_dict(),args.save)
    model.load_state_dict(torch.load(args.save,map_location='cpu',weights_only=True))
    wins,prog=rollout(model,test)
    print(f'BEST epoch={best_epoch} SIM_val_wins={best[0]}/{len(val)} SIM_val_mean_pct={100*best[1]:.2f}',flush=True)
    print(f'SIM_test_wins={wins}/{len(test)} SIM_test_mean_pct={100*prog:.2f} checkpoint={args.save}',flush=True)
    meta.write_text(json.dumps(dict(seed=args.seed,model='calibrated flat cube approximate',train=[l.__dict__ for l in train],val=[l.__dict__ for l in val],test=[l.__dict__ for l in test],best_epoch=best_epoch,validation_wins=best[0],test_wins=wins,test_mean_progress=prog),indent=2),encoding='utf8')
    print('Layout metadata:',meta,'\nSimulated wins are not live GD wins. Evaluate live before PPO.',flush=True)

if __name__=='__main__':main()
