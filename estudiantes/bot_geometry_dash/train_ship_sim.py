"""Provisional ship-only offline training using the team's SimuladorModos/Fisica.
The default ship physics is NOT calibrated to live Geometry Dash; do not treat simulator metrics as live success.
No human input, no real-level action replay. Separate checkpoint to preserve cube policy.
"""
import argparse, json, random, sys
from pathlib import Path
from functools import lru_cache
import numpy as np
import torch
from torch.nn import functional as F
from gd_modos import Nivel, Fisica, SimuladorModos, SUELO, TECHO
from gd_env import extract_sim_state
from gd_bridge import encode_observation
from train_rl import ActorCritic


def course(seed):
    rng=random.Random(seed);blocks=[];spikes=[];end=rng.randrange(1500,2701,60);x=rng.randrange(180,361,30)
    while x<end-300:
        # Alternating corridors with varying obstacle lengths, clearance and approach distance.
        w=rng.randrange(60,181,30);lower=rng.randrange(0,121,15);upper=rng.randrange(0,121,15)
        if lower+upper>165:upper=165-lower
        if lower:blocks.append((x,w,lower,SUELO))
        if upper:blocks.append((x,w,upper,TECHO))
        x+=w+rng.randrange(90,271,30)
    return Nivel(blocks=blocks,spikes=spikes,modos=[(0,'nave')],altura=240,end_x=float(end),speed_segments=[(0,6)])


def state_obs(sim,t,s):
    # Existing encoder; this remains a simulation-only baseline.
    return np.asarray(encode_observation(extract_sim_state(sim,t,s,int(s[3]))),np.float32)

class ShipExpert:
    def __init__(self,seed):
        self.seed=seed;self.sim=sim=SimuladorModos(course(seed),Fisica());self.start=sim.estado_inicial
        # Canonicalize prev input: ship mode has no fresh-press mechanic in these levels.
        def canonical(s):return (*s[:3],0,*s[4:])
        self.canonical=canonical
        @lru_cache(None)
        def viable(t,s):
            if t>=sim.T:return True
            for a in (0,1):
                n=sim.paso(t,s,a)
                if n is not None and viable(t+1,canonical(n)):return True
            return False
        self.viable=viable;self.solvable=viable(0,canonical(self.start))
    def choose(self,t,s):
        sim=self.sim;opts=[]
        # If both actions are viable, prefer clearance near the center of the upcoming corridor.
        x=sim.X[t];look=x+60;lo=0;hi=sim.H
        for bx,w,h,side in sim.n.blocks:
            if bx<=look+30 and bx+w>=x:
                if side==SUELO:lo=max(lo,h)
                else:hi=min(hi,sim.H-h)
        target=(lo+hi)/2-15
        for a in (0,1):
            n=sim.paso(t,s,a)
            if n is not None and self.viable(t+1,self.canonical(n)):
                opts.append((abs(n[0]+3*n[1]-target)+.05*abs(n[1]),a))
        return min(opts)[1] if opts else None


def get_experts(n,seed,label):
    out=[];k=0
    while len(out)<n and k<10*n:
        e=ShipExpert(seed+k);k+=1
        if e.solvable:out.append(e)
        if len(out) and (len(out)%25==0 or len(out)==n):print(f'{label} {len(out)}/{n}',flush=True)
    if len(out)!=n:raise RuntimeError('Not enough solvable ship levels')
    return out

@torch.no_grad()
def run(model,experts,rng,beta=0.,collect=False):
    es=[(e,0,e.start,False) for e in experts];active=list(range(len(es)));xs=[];ys=[]
    model.eval()
    while active:
        vec=np.asarray([state_obs(es[i][0].sim,es[i][1],es[i][2]) for i in active]);actions=model(torch.from_numpy(vec))[0].argmax(1).tolist()
        for j,i in enumerate(active):
            e,t,s,_=es[i];a=actions[j]
            if collect:
                label=e.choose(t,s)
                if label is not None:
                    xs.append(vec[j]);ys.append(label)
                    if rng.random()<beta:a=label
            n=e.sim.paso(t,s,a);es[i]=(e,t+1,n,n is not None and t+1==e.sim.T)
        active=[i for i in active if es[i][2] is not None and not es[i][3]]
    metrics=dict(wins=sum(e[3] for e in es),n=len(es),mean_pct=float(np.mean([100*min(1,max(0,(t-int(s is None))/e.sim.T)) for e,t,s,w in es])))
    return metrics,np.asarray(xs,np.float32),np.asarray(ys,np.int64)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--save',required=True,type=Path)
    for k,v in [('train-levels',150),('holdout',30),('rounds',6),('epochs',5),('threads',4),('seed',49000)]:p.add_argument('--'+k,type=int,default=v)
    a=p.parse_args();meta=a.save.with_suffix('.json')
    if a.save.exists() or meta.exists():p.error('Output exists')
    if min(a.train_levels,a.holdout,a.rounds,a.epochs,a.threads)<1 or a.train_levels*10>=100000 or a.holdout*10>=100000:p.error('Invalid counts')
    sys.setrecursionlimit(10000);torch.set_num_threads(a.threads);torch.manual_seed(a.seed);rng=random.Random(a.seed)
    train=get_experts(a.train_levels,a.seed,'TRAIN');val=get_experts(a.holdout,a.seed+100000,'VAL');test=get_experts(a.holdout,a.seed+200000,'TEST')
    model=ActorCritic();opt=torch.optim.Adam(list(model.backbone.parameters())+list(model.actor.parameters()),lr=3e-4);a.save.parent.mkdir(parents=True,exist_ok=True)
    baseline=run(model,val,rng)[0];best=baseline;best_r=0;torch.save(model.state_dict(),a.save);history=[];xs=[];ys=[]
    for r in range(1,a.rounds+1):
        beta=1. if r==1 else max(.15,.7*(1-(r-2)/max(1,a.rounds-1)));roll,x,y=run(model,train,rng,beta,True)
        if not len(y):raise RuntimeError('No expert labels')
        xs.append(x);ys.append(y);tx=torch.from_numpy(np.concatenate(xs));ty=torch.from_numpy(np.concatenate(ys))
        for ep in range(a.epochs):
            for ids in torch.randperm(len(ty)).split(512):
                loss=F.cross_entropy(model(tx[ids])[0],ty[ids]);opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        v=run(model,val,rng)[0];history.append(dict(round=r,beta=beta,labels=len(y),rollout=roll,validation=v));print('ROUND',r,'VAL',json.dumps(v),'labels',len(y),flush=True)
        if (v['wins'],v['mean_pct'])>(best['wins'],best['mean_pct']):best=v;best_r=r;torch.save(model.state_dict(),a.save)
    model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));res=run(model,test,rng)[0];print('BEST',best_r,'TEST',res,flush=True)
    meta.write_text(json.dumps(dict(physics='provisional team Fisica defaults; simulator only',seed=a.seed,best_round=best_r,baseline_validation=baseline,validation=best,test=res,history=history),indent=2),encoding='utf8')
if __name__=='__main__':main()
