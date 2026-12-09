"""Mixed flat/vertical procedural BC using the calibrated experimental cube geometry.
Requires stereo_geometry_probe_v2.py and existing repository modules. Offline only.
"""
import argparse, json, math, random
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from torch import nn
from gd_bridge import encode_observation
from train_rl import ActorCritic
from stereo_geometry_probe_v2 import Geometry, DX, GROUND


def layout(rng, category):
    obs=[]
    def spike(x,kind=0,base=0):
        y,w,h=[(105,6,12),(96,6,5.6),(92,9,10.8)][kind]
        obs.append((float(x),float(y+base),float(w),float(h),2,2))
    def stack(x,h,width=1):
        for j in range(width):
            for i in range(h):obs.append((float(x+30*j),105.+30*i,30.,30.,1,0))
    x=rng.choice(range(150,601,30))
    for _ in range(rng.randint(2,6) if category=='mixed' else rng.randint(5,12)):
        spike(x,rng.choices([0,1],[4,1])[0]);
        if rng.random()<.2:spike(x+30,0);x+=30
        x+=rng.choice([75,90,105,120,150,180,210,270,330,450])
    if category=='mixed':
        for _ in range(rng.randint(1,3)):
            x+=rng.choice([30,60,90,120]); h=rng.choice([1,2]);n=rng.randint(2,4)
            for j in range(n):
                if j and rng.random()<.75:h=min(3,max(1,h+rng.choice([-1,0,1,1])))
                stack(x,h); gap=rng.choice([90,105,120,135,150]);
                if rng.random()<.5:
                    for z in range(30,gap,30):spike(x+z,2)
                x+=gap
            x+=rng.choice([240,300,420]);spike(x,rng.choice([0,1]));x+=rng.choice([150,210,300])
    end=max(o[0] for o in obs)+rng.choice([210,300,450])
    return tuple(sorted(obs)),float(end),category


class Env:
    def __init__(self,lv):
        objects,end,category=lv; self.lv=lv; self.geom=Geometry(objects,DX,end);self.i=0;self.y=GROUND;self.v=0.;self.g=True;self.prev=0;self.dead=False;self.won=False
        # Origin hazard is present in real telemetry but not a physical obstacle.
        self.objects=np.array(sorted(((0.,105.,6.,12.,2,2),*objects)),dtype=float)
        self.centers=self.objects[:,0]
    def state(self):
        x=float(self.geom.x[self.i]);lo=np.searchsorted(self.centers,x-60);hi=min(lo+24,np.searchsorted(self.centers,x+600,side='right'))
        objs=self.objects[lo:hi].copy();objs[:,0]-=x;objs[:,1]-=self.y
        return dict(x=x,y=self.y,vy=self.v,on_ground=self.g,prev_hold=bool(self.prev),mode='cubo',speed=.9,mini=False,dual=False,upside_down=False,objects=objs.tolist())
    def step(self,a):
        nxt=self.geom.advance(self.i,self.y,self.v,self.g,a);self.i+=1;self.prev=int(a)
        if nxt is None:self.dead=True;return
        self.y,self.v,self.g=nxt;self.won=self.i>=self.geom.n


def generate(n,seed,label,seen,collect):
    rng=random.Random(seed);levels=[];xs=[];ys=[];tries=0;counts=Counter()
    while len(levels)<n and tries<max(100,n*25):
        tries+=1;cat='flat' if len(levels)%3==0 else 'mixed';lv=layout(rng,cat)
        if lv in seen:continue
        seen.add(lv);env=Env(lv);plan=env.geom.plan(GROUND)
        if plan is None:continue
        obs=[];actions=[]
        for a,*_ in plan:
            s=env.state();near=any(-25<=o[0]<=170 for o in s['objects'] if o[4] in (1,2) and abs(s['x']+o[0])>.1)
            if collect and (a or (s['on_ground'] and (near or env.i%5==0)) or env.i%12==0):obs.append(encode_observation(s));actions.append(a)
            env.step(a)
            if env.dead:break
        if not env.won:continue
        if collect:xs.append(np.asarray(obs,np.float32));ys.append(np.asarray(actions,np.int64))
        levels.append(lv);counts[cat]+=1
        if len(levels)%10==0 or len(levels)==n:print(f'{label}: {len(levels)}/{n} solved ({tries} candidates; {dict(counts)})',flush=True)
    if len(levels)!=n:raise RuntimeError(f'{label}: unable to generate requested mix: {len(levels)}/{n}; {dict(counts)}')
    return levels,torch.from_numpy(np.concatenate(xs)) if collect else None,torch.from_numpy(np.concatenate(ys)) if collect else None


@torch.inference_mode()
def evaluate(model,levels):
    envs=[Env(lv) for lv in levels];active=list(range(len(envs)));model.eval()
    while active:
        x=torch.tensor([encode_observation(envs[i].state()) for i in active],dtype=torch.float32)
        for i,a in zip(active,model(x)[0].argmax(1).tolist()):envs[i].step(a)
        active=[i for i in active if not(envs[i].dead or envs[i].won)]
    results={}
    for cat in ('flat','mixed'):
        es=[e for e in envs if e.lv[2]==cat]
        if es:results[cat]=dict(wins=sum(e.won for e in es),n=len(es),mean_pct=float(np.mean([min(100,100*e.geom.x[e.i]/e.lv[1]) for e in es])))
    return results


def score(res):
    rates=[v['wins']/v['n'] for v in res.values()];pct=[v['mean_pct'] for v in res.values()]
    return min(rates),sum(rates)/len(rates),sum(pct)/len(pct)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name,default in [('train-levels',300),('val-levels',30),('test-levels',30),('epochs',40),('threads',4),('seed',2027)]:p.add_argument('--'+name,type=int,default=default)
    p.add_argument('--save',type=Path,required=True);p.add_argument('--load',type=Path);p.add_argument('--lr',type=float,default=.0005);a=p.parse_args()
    if min(a.train_levels,a.val_levels,a.test_levels)<3 or min(a.epochs,a.threads)<1:p.error('At least 3 levels per split; positive epochs and threads')
    meta=a.save.with_suffix('.json');
    if a.save.exists() or meta.exists():p.error('Output exists; choose new name')
    if a.load and not a.load.is_file():p.error('Load file missing')
    torch.set_num_threads(a.threads);torch.manual_seed(a.seed);seen=set()
    train,x,y=generate(a.train_levels,a.seed,'TRAIN',seen,True);val,_,_=generate(a.val_levels,a.seed+100000,'VAL',seen,False);test,_,_=generate(a.test_levels,a.seed+200000,'TEST',seen,False)
    model=ActorCritic();
    if a.load:model.load_state_dict(torch.load(a.load,map_location='cpu',weights_only=True))
    weight=min(30.,max(1.,math.sqrt((len(y)-int(y.sum()))/max(1,int(y.sum())))));lossfn=nn.CrossEntropyLoss(weight=torch.tensor([1.,weight]));opt=torch.optim.Adam(model.parameters(),lr=a.lr)
    print(f'Train rows={len(y)} jumps={int(y.sum())} weight={weight:.3f}',flush=True)
    a.save.parent.mkdir(parents=True,exist_ok=True);best=(-1.,-1.,-1.);best_ep=0
    for ep in range(a.epochs+1):
        total=0.
        if ep:
            model.train()
            for idx in torch.randperm(len(y)).split(512):
                loss=lossfn(model(x[idx])[0],y[idx]);opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step();total+=float(loss.detach())*len(idx)
        if ep in (0,1,a.epochs) or ep%5==0:
            res=evaluate(model,val);s=score(res);print(f'Epoch {ep}: loss={total/max(1,len(y)):.4f} VAL={json.dumps(res)}',flush=True)
            if s>best:best=s;best_ep=ep;best_res=res;torch.save(model.state_dict(),a.save)
    model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));res=evaluate(model,test);print(f'BEST epoch={best_ep} VAL={json.dumps(best_res)} TEST={json.dumps(res)}',flush=True)
    meta.write_text(json.dumps(dict(seed=a.seed,best_epoch=best_ep,validation=best_res,test=res,train=train,val=val,test_layouts=test),indent=2),encoding='utf8')
    print('Checkpoint:',a.save,'Metadata:',meta,flush=True)
if __name__=='__main__':main()
