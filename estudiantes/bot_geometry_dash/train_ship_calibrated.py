"""Fit a new ship policy to measured GD dynamics and diverse procedural corridors."""
import argparse,csv,json,random
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from ship_calibrated import *

def verify(path):
    rows=list(csv.DictReader(path.open(encoding='utf-8-sig')));q=[r for r in rows if r['mode']==r['next_mode']=='nave' and abs(float(r['dx'])-DX)<.01 and all(r[k].lower()=='false' for k in ('ground','next_ground','mini','upside_down','dual','dead','won'))]
    y=np.array([float(r['y']) for r in q]);v=np.array([float(r['vy']) for r in q]);a=np.array([int(r['hold']) for r in q]);ny,nv=advance(y,v,a);ev=np.abs(nv-np.array([float(r['next_vy']) for r in q]));ey=np.abs(ny-np.array([float(r['next_y']) for r in q]));good=(ev<.001)&(ey<.003)
    if len(q)<100 or good.mean()<.95:raise ValueError('Calibration does not match measured model')
    return dict(rows=len(rows),regular=len(q),matching=int(good.sum()),velocity_mae=float(ev[good].mean()),position_mae=float(ey[good].mean()))

class Course:
    def __init__(self,seed):
        r=random.Random(seed);self.floor=float(r.choice([75,90,105,120]));self.ceiling=self.floor+r.choice([240,270,300,330]);self.end=r.randrange(1500,3001,150);self.n=int(np.ceil(self.end/DX));self.x=np.arange(self.n+1)*DX;self.lo=np.full(self.n+1,self.floor,np.float32);self.hi=np.full(self.n+1,self.ceiling,np.float32);self.scale=r.uniform(.97,1.03);self.start_y=r.uniform(self.floor+1,self.ceiling-1)
        # Wide corridors with variable height/length; no absolute real-level coordinates.
        start=240;prev_mid=(self.floor+self.ceiling)/2
        while start<self.end-240:
            width=r.choice([60,90,120,150,180]);gap=r.choice([120,150,180]);mid=float(np.clip(prev_mid+r.choice([-60,-30,0,30,60]),self.floor+gap/2,self.ceiling-gap/2));prev_mid=mid
            mask=(self.x>=start-HALF-2)&(self.x<=start+width+HALF+2);self.lo[mask]=mid-gap/2;self.hi[mask]=mid+gap/2;start+=width+r.choice([180,210,240,270])
        idx=np.minimum(np.arange(self.n+1)[:,None]+np.rint(OFF/DX).astype(int)[None,:],self.n);self.looklo=self.lo[idx];self.lookhi=self.hi[idx]

@torch.inference_mode()
def roll(model,courses,rng,beta=0.,collect=False,teacher=False):
    # Vectorized across courses; only store every fourth step or disagreement.
    n=len(courses);y=np.array([c.start_y for c in courses]);v=np.zeros(n);prev=np.zeros(n,dtype=int);active=np.ones(n,dtype=bool);wins=np.zeros(n,dtype=bool);progress=np.zeros(n);xx=[];yy=[]
    for t in range(max(c.n for c in courses)):
        ids=np.flatnonzero(active)
        if not len(ids):break
        lo=np.stack([courses[i].looklo[t] for i in ids]);hi=np.stack([courses[i].lookhi[t] for i in ids]);obs=np.stack([features(y[i],v[i],prev[i],l,h,courses[i].floor,courses[i].ceiling) for i,l,h in zip(ids,lo,hi)])
        targets=np.array([desired_velocity(y[i],l,h)/8. for i,l,h in zip(ids,lo,hi)],np.float32) if collect or teacher else None
        labels=(v[ids]<8*targets).astype(int) if targets is not None else None
        actions=labels.copy() if teacher else (v[ids]<8*model(torch.from_numpy(obs)).squeeze(1).numpy()).astype(int)
        if collect:
            keep=(t%4==0)|(actions!=labels);xx.extend(obs[keep]);yy.extend(targets[keep]);actions=np.where(rng.random(len(ids))<beta,labels,actions)
        ny,nv=advance(y[ids],v[ids],actions,np.array([courses[i].scale for i in ids]));y[ids]=ny;v[ids]=nv;prev[ids]=actions
        for j,i in enumerate(ids):
            c=courses[i];progress[i]=100*min(1,(t+1)/c.n)
            if ny[j]<c.lo[t+1] or ny[j]>c.hi[t+1]:active[i]=False
            elif t+1>=c.n:active[i]=False;wins[i]=True
    return dict(wins=int(wins.sum()),n=n,mean_pct=float(progress.mean())),np.asarray(xx,np.float32),np.asarray(yy,np.float32)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--physics',type=Path,required=True);p.add_argument('--save',type=Path,required=True)
    for k,v in [('train-levels',240),('holdout',60),('rounds',6),('epochs',5),('threads',6),('seed',102731)]:p.add_argument('--'+k,type=int,default=v)
    a=p.parse_args();meta=a.save.with_suffix('.json');assert min(a.train_levels,a.holdout,a.rounds,a.epochs,a.threads)>0 and max(a.train_levels,a.holdout)<100000
    if a.save.exists() or meta.exists():p.error('Output exists')
    fit=verify(a.physics);print('CALIBRATION',fit,flush=True);torch.set_num_threads(a.threads);torch.manual_seed(a.seed);rng=np.random.default_rng(a.seed);model=ShipNet()
    train=[Course(a.seed+i) for i in range(a.train_levels)];val=[Course(a.seed+100000+i) for i in range(a.holdout)];test=[Course(a.seed+200000+i) for i in range(a.holdout)]
    teacher=roll(model,train,rng,teacher=True)[0];print('TEACHER TRAIN',teacher,flush=True)
    if teacher['wins']<.7*teacher['n']:raise RuntimeError('Teacher insufficiently reliable for this curriculum')
    base=roll(model,val,rng)[0];best=base;best_round=0;history=[];xs=[];ys=[];a.save.parent.mkdir(parents=True,exist_ok=True)
    def save():torch.save({'format':'calibrated_ship_v2','model':model.state_dict()},a.save)
    save();opt=torch.optim.AdamW(model.parameters(),lr=.0005)
    # Randomize position and velocity over reachable corridor interiors, not just teacher trajectories.
    bx=[];by=[]
    for c in train:
        for t in rng.integers(0,c.n,size=300):
            lo,hi=c.looklo[t],c.lookhi[t];yy=float(rng.uniform(lo[0],hi[0]));vv=float(rng.uniform(VMN,VMX));bx.append(features(yy,vv,int(rng.integers(0,2)),lo,hi,c.floor,c.ceiling));by.append(desired_velocity(yy,lo,hi)/8.)
    xs.append(np.asarray(bx,np.float32));ys.append(np.asarray(by,np.float32))
    tx=torch.from_numpy(xs[0]);ty=torch.from_numpy(ys[0]);model.train()
    for _ in range(max(10,a.epochs*2)):
        for ids in torch.randperm(len(ty)).split(512):
            loss=F.smooth_l1_loss(model(tx[ids]).squeeze(1),ty[ids]);opt.zero_grad();loss.backward();opt.step()
    model.eval();m=roll(model,val,rng)[0];print('BOOTSTRAP VAL',m,flush=True)
    if (m['wins'],m['mean_pct'])>(best['wins'],best['mean_pct']):best=m;best_round=-1;save()
    for r in range(1,a.rounds+1):
        beta=1. if r==1 else max(.1,.7*(1-(r-2)/max(1,a.rounds-1)));model.eval();metrics,x,z=roll(model,train,rng,beta,True);xs.append(x);ys.append(z);tx=torch.from_numpy(np.concatenate(xs));ty=torch.from_numpy(np.concatenate(ys));model.train()
        for _ in range(a.epochs):
            for ids in torch.randperm(len(ty)).split(1024):
                loss=F.smooth_l1_loss(model(tx[ids]).squeeze(1),ty[ids]);opt.zero_grad();loss.backward();opt.step()
        model.eval();m=roll(model,val,rng)[0];print('ROUND',r,'VAL',m,'labels',len(z),flush=True);history.append(dict(round=r,beta=beta,rollout=metrics,validation=m,labels=len(z)))
        if (m['wins'],m['mean_pct'])>(best['wins'],best['mean_pct']):best=m;best_round=r;save()
    model=load_ship(a.save);res=roll(model,test,rng)[0];print('BEST',best_round,'TEST',res,flush=True);meta.write_text(json.dumps(dict(calibration=fit,best_round=best_round,best_stage=("bootstrap" if best_round==-1 else "initial" if best_round==0 else "dagger"),baseline=base,validation=best,test=res,teacher_train=teacher,history=history),indent=2))
if __name__=='__main__':main()
