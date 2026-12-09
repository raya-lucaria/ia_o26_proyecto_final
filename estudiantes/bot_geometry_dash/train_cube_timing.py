"""Offline cube training from feasible jump windows (all viable grounded states).
No real-level coordinates or human demos. Standard ActorCritic output; evaluate with eval_timing.py.
"""
import argparse,json,math,random
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from gd_bridge import encode_observation
from train_rl import ActorCritic
from train_dagger_vertical import freeze,novel_layout,make_env
from train_curriculum_ppo import layout as curriculum_layout
from stereo_geometry_probe_v2 import Geometry,DX,GROUND

class TimingExpert:
    def __init__(self,lv):
        self.lv=lv;self.geom=g=Geometry(lv[0],DX,lv[1]);self.opt={};self.actions={};cost={}
        for i in range(g.n-1,-1,-1):
            for y in g.heights:
                if not g.supports(i,y) or not g.safe(i,y):continue
                cs=[]
                for a in (0,1):
                    e=g.edge(i,y,a)
                    cs.append(math.inf if e is None else a+(0 if e[0]==g.n else cost.get((e[0],e[1][-1][0]),math.inf)))
                m=min(cs)
                if math.isfinite(m):cost[i,y]=m;self.opt[i,y]=(cs[0]==m,cs[1]==m)
        self.solvable=(0,GROUND) in self.opt
        # Contiguous intervals of optimal jump times. Prefer the interior, not an arbitrary first tick.
        for y in g.heights:
            i=0
            while i<g.n:
                pair=self.opt.get((i,y))
                if pair is None:i+=1;continue
                if not pair[1]:self.actions[i,y]=0;i+=1;continue
                j=i+1
                while j<g.n and self.opt.get((j,y),(False,False))[1]:j+=1
                pivot=i+int(.45*(j-i-1))
                for k in range(i,j):self.actions[k,y]=int(not self.opt[k,y][0] or k>=pivot)
                i=j
    def label(self,e):return self.actions.get((e.i,e.y)) if e.g else 0

def new_layout(rng,cat):
    if cat=='flat':return freeze(novel_layout(rng,cat))
    if rng.random()<.45:return freeze(curriculum_layout(rng,cat))
    obs=[];x=rng.choice(range(180,421,30))
    def block(cx,cy,w=30,h=30):obs.append((float(cx),float(cy),float(w),float(h),1,0))
    def spike(cx,base,small=False):obs.append((float(cx),float(base-13 if small else base),9. if small else 6.,10.8 if small else 12.,2,2))
    for _ in range(rng.randint(2,5)):
        typ=rng.randrange(4)
        if typ==0:
            for j in range(rng.randint(1,3)):spike(x+30*j,105)
            x+=rng.choice([180,240,300]);continue
        h=rng.choice([1,1,2]);w=rng.randint(2,9)
        for j in range(w):
            for k in range(h):block(x+30*j,105+30*k)
        if w>=4 and rng.random()<.6:spike(x+30*rng.randint(1,w-2),105+30*h)
        x+=30*w
        if typ==1:
            gap=rng.choice([60,90,120])
            for j in range(gap//30):spike(x+30*j,105,True)
            x+=gap
            for j in range(rng.randint(2,5)):
                for k in range(h):block(x+30*j,105+30*k)
            x=max(o[0] for o in obs)+rng.choice([180,240,300])
        elif typ==2:
            for j in range(rng.randint(1,3)):
                x+=rng.choice([90,120,135]);block(x,143+30*j,30,14)
            x+=240
        else:x+=rng.choice([150,180,240,300])
    return freeze((obs,max(o[0] for o in obs)+300,cat))

def gen(n,seed,seen,name):
    rng=random.Random(seed);out=[];tries=0
    while len(out)<n and tries<40*n:
        cat='flat' if len(out)%4==0 else 'mixed';lv=new_layout(rng,cat);tries+=1
        if lv in seen:continue
        seen.add(lv);ex=TimingExpert(lv)
        if ex.solvable:
            out.append(ex)
            if len(out)%10==0 or len(out)==n:print(f'{name} {len(out)}/{n} ({tries} candidates)',flush=True)
    if len(out)!=n:raise RuntimeError(f'{name} insufficient solvable levels {len(out)}/{n}')
    return out

def replay(lvs,n,seed):
    pool=list(lvs);random.Random(seed).shuffle(pool);out=[]
    for lv in pool:
        ex=TimingExpert(lv)
        if ex.solvable:out.append(ex)
        if len(out)==n:return out
    raise RuntimeError('Insufficient replay layouts')

def collect(experts,seed):
    rng=random.Random(seed);xs=[];ys=[]
    for j,ex in enumerate(experts):
        e=make_env(ex,seed+j,distractors=False)
        while not(e.dead or e.won):
            a=ex.label(e)
            if a is None:raise RuntimeError('Timing teacher left viable states')
            e.step(a)
        if not e.won:raise RuntimeError('Timing teacher failed')
        e=make_env(ex,seed+j)
        for (i,y),a in ex.actions.items():
            e.i=i;e.y=y;e.v=0.;e.g=True;e.prev=0
            s=e.state();near=any(-45<=o[0]<=200 and int(o[4]) in (1,2) and abs(s['x']+o[0])>.1 for o in s['objects'])
            if a or rng.random()<(.36 if near else .05):xs.append(encode_observation(s));ys.append(a)
        if (j+1)%20==0 or j+1==len(experts):print(f'LABELS {j+1}/{len(experts)} rows={len(ys)}',flush=True)
    return torch.tensor(np.asarray(xs,np.float32)),torch.tensor(ys,dtype=torch.long)

@torch.inference_mode()
def evaluate(model,groups,seed):
    model.eval();out={}
    for name,exs in groups.items():
        es=[make_env(ex,seed+7919*i) for i,ex in enumerate(exs)];active=list(range(len(es)))
        while active:
            eligible=[i for i in active if es[i].g];acts={}
            if eligible:
                x=torch.tensor(np.asarray([encode_observation(es[i].state()) for i in eligible],np.float32));acts=dict(zip(eligible,model(x)[0].argmax(1).tolist()))
            for i in active:es[i].step(acts.get(i,0))
            active=[i for i in active if not(es[i].dead or es[i].won)]
        out[name]={}
        for cat in ('flat','mixed'):
            a=[e for e in es if e.lv[2]==cat]
            if a:out[name][cat]=dict(wins=sum(e.won for e in a),n=len(a),mean_pct=float(np.mean([min(100.,100*e.geom.x[e.i]/e.lv[1]) for e in a])))
    return out

def score(res):
    groups=[v for m in res.values() for v in m.values()];rates=[v['wins']/v['n'] for v in groups];mixed=[m['mixed']['wins']/m['mixed']['n'] for m in res.values() if 'mixed' in m]
    return min(mixed),sum(rates)/len(rates),sum(v['mean_pct'] for v in groups)/len(groups)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('load','metadata','save'):p.add_argument('--'+k,type=Path,required=True)
    for k,v in [('new-levels',160),('replay-levels',100),('holdout',40),('epochs',25),('threads',6),('seed',197341)]:p.add_argument('--'+k,type=int,default=v)
    p.add_argument('--lr',type=float,default=.0003);a=p.parse_args();mp=a.save.with_suffix('.json')
    if a.save.exists() or mp.exists():p.error('Output exists')
    if min(a.new_levels,a.replay_levels,a.holdout)<4 or min(a.epochs,a.threads)<1:p.error('Invalid counts')
    torch.set_num_threads(a.threads);torch.manual_seed(a.seed)
    m=json.loads(a.metadata.read_text(encoding='utf-8-sig'));old={k:[freeze(lv) for lv in m[k]] for k in ('train','val','test_layouts')};seen=set(sum(old.values(),[]))
    train=replay(old['train'],a.replay_levels,a.seed)+gen(a.new_levels,a.seed+1,seen,'TRAIN');val={'old':replay(old['val'],min(a.holdout,len(old['val'])),a.seed+2),'new':gen(a.holdout,a.seed+3,seen,'VAL')};test={'old':replay(old['test_layouts'],min(a.holdout,len(old['test_layouts'])),a.seed+4),'new':gen(a.holdout,a.seed+5,seen,'TEST')}
    x,y=collect(train,a.seed+6);print('DATA',len(y),'jump labels',int(y.sum()),flush=True)
    if int(y.sum())==0:raise RuntimeError('No positive labels')
    model=ActorCritic();model.load_state_dict(torch.load(a.load,map_location='cpu',weights_only=True));baseline=evaluate(model,val,a.seed+7);print('BASE VAL',json.dumps(baseline),flush=True)
    a.save.parent.mkdir(parents=True,exist_ok=True);torch.save(model.state_dict(),a.save);best=baseline;best_ep=0;history=[];opt=torch.optim.Adam(model.parameters(),lr=a.lr)
    weight=torch.tensor([1.,min(2.,max(1.,(len(y)-int(y.sum()))/max(1,int(y.sum()))))])
    for ep in range(1,a.epochs+1):
        model.train();total=0.
        for ids in torch.randperm(len(y)).split(512):
            loss=F.cross_entropy(model(x[ids])[0],y[ids],weight=weight);opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step();total+=float(loss.detach())*len(ids)
        if ep==1 or ep==a.epochs or ep%5==0:
            v=evaluate(model,val,a.seed+7);history.append(dict(epoch=ep,loss=total/len(y),validation=v));print('EPOCH',ep,'VAL',json.dumps(v),flush=True)
            if score(v)>score(best):best=v;best_ep=ep;torch.save(model.state_dict(),a.save);print('NEW BEST',ep,flush=True)
    model.load_state_dict(torch.load(a.load,map_location='cpu',weights_only=True));base_test=evaluate(model,test,a.seed+8)
    model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));res=evaluate(model,test,a.seed+8);print('BEST',best_ep,'TEST',json.dumps(dict(baseline=base_test,selected=res)),flush=True)
    mp.write_text(json.dumps(dict(seed=a.seed,best_epoch=best_ep,ground_gate=True,baseline_validation=baseline,validation=best,test=dict(baseline=base_test,selected=res),rows=len(y),jumps=int(y.sum()),history=history),indent=2),encoding='utf8')
if __name__=='__main__':main()
