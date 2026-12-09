"""Sequential, time-capped offline training for normal cube and calibrated ship.
Requires the earlier timing and multimode updates. Does not run GD or modify input weights.
"""
import argparse, collections, copy, json, os, random, subprocess, sys, time
from pathlib import Path

def rare_layout(rng,cat):
    import train_endurance as e
    if cat=='flat':
        if rng.random()<.5:return e._original_short(rng,cat)
        x=rng.randint(140,340);obs=[]
        for _ in range(rng.randint(3,7)):
            n=rng.choice([1,1,2,3]);sep=rng.choice([24,30,34]);
            for j in range(n):
                y,w,h=rng.choice([(105,6,12),(96,6,5.6),(92,9,10.8)])
                obs.append((float(x+j*sep),float(y),float(w),float(h),2,2))
            x+= (n-1)*sep+rng.choice([75,90,105,120,135,150,180,240])
        return e.freeze((obs,x+180,cat))
    if rng.random()<.20:return e._original_short(rng,cat)
    x=rng.randint(160,330);obs=[]
    def block(cx,cy,w=30,h=30):obs.append((float(cx),float(cy),float(w),float(h),1,0))
    def spike(cx,cy=105,small=False):obs.append((float(cx),float(cy-9 if small else cy),6.,5.6 if small else 12.,2,2))
    def platform(start,n,height):
        # Include thin slabs and long solid runs with varied heights.
        for j in range(n):
            if height%30==0:
                for k in range(height//30):block(start+j*30,105+30*k)
            else:block(start+j*30,90+height-7,30,14)
    kind=rng.randrange(5)
    if rng.random()<.35:spike(x,small=rng.random()<.5);x+=rng.choice([135,165,195])
    h=rng.choice([22,30,60]);n=rng.randint(3,8);platform(x,n,h)
    if kind in (0,1,4):
        j=rng.randint(1,n-2);spike(x+j*30,105+h,rng.random()<.4)
        if kind==4 and j+1<n-1:spike(x+(j+1)*30,105+h)
    if kind==2:
        # Low overhead obstacles; only keep courses with a viable mathematical route.
        block(x+30*rng.randint(1,n-2),105+h+rng.choice([58,68,78]),30,14)
    x+=30*n;gap=rng.choice([60,75,90,105,120,135,150]);
    if kind!=2 or rng.random()<.5:
        for j in range(int(gap//30)):obs.append((float(x+j*30),92.,9.,10.8,2,2))
    x+=gap;h2=rng.choice([22,30,60,90] if kind!=3 else [22,30]);n2=rng.randint(2,7);platform(x,n2,h2)
    if n2>=4 and rng.random()<.55:spike(x+30*rng.randint(1,n2-2),105+h2,rng.random()<.4)
    x+=30*n2+rng.choice([105,135,165,225]);spike(x,small=rng.random()<.5)
    if rng.random()<.4:spike(x+30)
    return e.freeze((obs,max(o[0] for o in obs)+240,cat))

def cube_worker(a):
    import train_endurance as e
    e._original_short=e.short_layout;e.short_layout=rare_layout
    # Original trainer supplies teacher validation, failure replay, KL and atomic promotion.
    ns=argparse.Namespace(load=a.cube,metadata=a.metadata,save=a.out/'cube.pt',minutes=a.cube_minutes,threads=a.threads,seed=a.seed,fresh=a.fresh,replay=36,holdout=a.holdout,epochs=4,max_rows=200000,lr=.0002,kl=.025)
    e.worker(ns)

def ship_worker(a):
    import numpy as np
    import torch
    from torch.nn import functional as F
    from ship_calibrated import load_ship, features, desired_velocity, DX, HALF, OFF, VMN, VMX
    from train_ship_calibrated import Course, roll, verify
    from train_endurance import atomic_json
    end=time.monotonic()+60*a.ship_minutes-min(45,60*a.ship_minutes*.1)
    rng=np.random.default_rng(a.seed+11);torch.manual_seed(a.seed+11);torch.set_num_threads(a.threads)
    model=load_ship(a.ship);anchor=copy.deepcopy(model).requires_grad_(False).eval();opt=torch.optim.AdamW(model.parameters(),lr=.00015)
    out=a.out/'ship.pt';meta=out.with_suffix('.json')
    def save():
        tmp=out.with_name(out.name+'.tmp');torch.save({'format':'calibrated_ship_v2','model':model.state_dict()},tmp);os.replace(tmp,out)
    save();report=dict(source=str(a.ship),seed=a.seed+11,history=[],best_round=0,status='initializing',calibration=verify(a.physics));atomic_json(meta,report)
    def course(seed,hard):
        if not hard:return Course(seed)
        # Same calibrated dynamics; varied corridors and bounded acceleration perturbation.
        c=Course(seed);r=random.Random(seed+793);c.lo[:]=c.floor;c.hi[:]=c.ceiling;c.scale=r.uniform(.94,1.06)
        c.start_y=r.uniform(c.floor+20,c.ceiling-20);start=r.randint(180,260);mid=(c.floor+c.ceiling)/2
        while start<c.end-220:
            w=r.choice([45,60,90,120,150,180]);gap=r.choice([95,110,125,150,175]);mid=float(np.clip(mid+r.choice([-75,-45,0,45,75]),c.floor+gap/2,c.ceiling-gap/2))
            mask=(c.x>=start-HALF-2)&(c.x<=start+w+HALF+2);c.lo[mask]=mid-gap/2;c.hi[mask]=mid+gap/2
            start+=w+r.choice([140,170,200,240])
        idx=np.minimum(np.arange(c.n+1)[:,None]+np.rint(OFF/DX).astype(int)[None,:],c.n);c.looklo=c.lo[idx];c.lookhi=c.hi[idx];return c
    seedbase=a.seed*10000
    # Independent fixed splits; do not filter test by the trained agent or teacher.
    n=max(4,a.holdout//2);val={'standard':[course(seedbase+100000+i,False) for i in range(n)],'hard':[course(seedbase+200000+i,True) for i in range(n)]};test={'standard':[course(seedbase+300000+i,False) for i in range(n)],'hard':[course(seedbase+400000+i,True) for i in range(n)]}
    def evaluate(m,groups):
        m.eval();return {k:roll(m,c,rng)[0] for k,c in groups.items()}
    def score(m):return (min(v['wins']/v['n'] for v in m.values()),sum(v['wins'] for v in m.values()),sum(v['mean_pct'] for v in m.values()))
    base=best=evaluate(model,val);report.update(status='training',baseline_validation=base,validation=best);atomic_json(meta,report);print('SHIP BASE VAL',base,flush=True)
    buffer=collections.deque();hardbank=[];r=0;stale=0
    while time.monotonic()<end:
        r+=1;fresh=[course(seedbase+r*1000+i,i%3!=0) for i in range(24)]
        # Mix fresh courses with a bounded replay of previously sampled courses.
        batch=fresh+random.Random(a.seed+r).sample(hardbank,min(12,len(hardbank)))
        teacher=roll(model,batch,rng,teacher=True)[0];print('SHIP ROUND',r,'TEACHER',teacher,flush=True)
        beta=max(.1,.55/(1+.25*r));metrics,x,y=roll(model,batch,rng,beta,True)
        # Keep a diverse course rehearsal pool. No exact level replay at inference.
        hardbank=(hardbank+fresh)[-96:];buffer.append((x,y))
        while len(buffer)>1 and sum(len(z[1]) for z in buffer)>150000:buffer.popleft()
        xx=np.concatenate([z[0] for z in buffer]);yy=np.concatenate([z[1] for z in buffer]);ids=rng.choice(len(yy),min(len(yy),150000),replace=False);tx=torch.from_numpy(xx[ids]);ty=torch.from_numpy(yy[ids]);model.train()
        for ep in range(4):
            for ix in torch.randperm(len(ty)).split(1024):
                if time.monotonic()>=end:break
                pred=model(tx[ix]).squeeze(1)
                with torch.no_grad():prior=anchor(tx[ix]).squeeze(1)
                loss=F.smooth_l1_loss(pred,ty[ix])+.025*F.smooth_l1_loss(pred,prior);opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
            if time.monotonic()>=end:break
        if time.monotonic()>=end:break
        v=evaluate(model,val);promote=score(v)>score(best) and v['standard']['wins']>=base['standard']['wins']-1
        if promote:save();best=v;report.update(best_round=r,validation=v);stale=0;print('SHIP NEW BEST',r,flush=True)
        else:
            stale+=1
            if stale>=4:model=load_ship(out);opt=torch.optim.AdamW(model.parameters(),lr=.0001);stale=0
        report['history'].append(dict(round=r,rollout=metrics,teacher=teacher,labels=len(y),validation=v,promoted=promote));atomic_json(meta,report);print('SHIP VAL',v,flush=True)
    report.update(status='training_finished');atomic_json(meta,report)
    # Parent enforces absolute time, so test can be interrupted while best weights remain safe.
    model=load_ship(out);report['test']=dict(baseline=evaluate(anchor,test),selected=evaluate(model,test));report['status']='finished';atomic_json(meta,report);print('SHIP FINAL TEST',report['test'],flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cube','ship','metadata','physics','out'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--cube-minutes',type=float,default=76);p.add_argument('--ship-minutes',type=float,default=36);p.add_argument('--threads',type=int,default=6);p.add_argument('--seed',type=int,default=941837);p.add_argument('--fresh',type=int,default=24);p.add_argument('--holdout',type=int,default=30);p.add_argument('--worker',choices=['cube','ship'],help=argparse.SUPPRESS);a=p.parse_args()
    if a.worker:
        (cube_worker if a.worker=='cube' else ship_worker)(a);return
    start=time.monotonic()
    if not .5<=a.cube_minutes or not .5<=a.ship_minutes or a.cube_minutes+a.ship_minutes>112 or min(a.threads,a.fresh,a.holdout)<2:p.error('Invalid time budget/counts')
    for path in (a.cube,a.ship,a.metadata,a.physics):
        if not path.is_file():p.error(f'Missing {path}')
    # Preflight imports and exact checkpoint formats before launching either long stage.
    import torch
    from train_rl import ActorCritic
    from ship_calibrated import load_ship
    from train_ship_calibrated import verify
    from train_endurance import atomic_json
    m=ActorCritic();m.load_state_dict(torch.load(a.cube,map_location='cpu',weights_only=True));load_ship(a.ship);verify(a.physics);del m
    a.out.mkdir(parents=True,exist_ok=False);summary={'cube_input':str(a.cube),'ship_input':str(a.ship),'stages':[]};atomic_json(a.out/'session.json',summary)
    for mode,minutes in [('cube',a.cube_minutes),('ship',a.ship_minutes)]:
        limit=min(60*minutes,115*60-(time.monotonic()-start))
        if limit<=0:break
        print('START',mode,'budget seconds',round(limit),'output',a.out,flush=True);proc=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),*sys.argv[1:],'--worker',mode]);status='finished'
        try:
            rc=proc.wait(timeout=limit)
            if rc:status=f'error_{rc}'
        except subprocess.TimeoutExpired:proc.kill();proc.wait();status='time_limit'
        except KeyboardInterrupt:proc.kill();proc.wait();raise
        path=a.out/f'{mode}.pt';summary['stages'].append(dict(mode=mode,status=status,checkpoint=str(path) if path.exists() else None));atomic_json(a.out/'session.json',summary);print('END',mode,status,flush=True)
    print('SESSION',json.dumps(summary),flush=True)
if __name__=='__main__':main()
