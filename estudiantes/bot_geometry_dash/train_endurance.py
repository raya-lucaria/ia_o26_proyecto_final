"""Time-budgeted offline cube training: fresh procedural scenarios, failure replay,
feasible-window labels, fixed validation and independent final test. No human demos.
Run from bot_geometry_dash with existing timing update installed.
"""
import argparse, collections, copy, json, math, os, random, subprocess, sys, time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from train_cube_timing import TimingExpert, new_layout, freeze, make_env
from gd_bridge import encode_observation
from train_rl import ActorCritic

class Budget(Exception): pass

def check(deadline):
    if time.monotonic()>=deadline: raise Budget()

def atomic_json(p,obj):
    q=p.with_name(p.name+'.tmp');q.write_text(json.dumps(obj,indent=2),encoding='utf8');os.replace(q,p)
def atomic_model(p,m):
    q=p.with_name(p.name+'.tmp');torch.save(m.state_dict(),q);os.replace(q,p)

def short_layout(rng,cat):
    # Independent compact practice courses. No real map or level coordinate is read.
    x=rng.choice(range(150,361,15));obs=[]
    def block(cx,cy,w=30,h=30):obs.append((float(cx),float(cy),float(w),float(h),1,0))
    def spike(cx,cy=105,small=False):obs.append((float(cx),float(cy-9 if small else cy),6.,5.6 if small else 12.,2,2))
    if cat=='flat':
        for _ in range(rng.randint(2,5)):
            for j in range(rng.choice([1,1,2,3])):spike(x+30*j,small=rng.random()<.18)
            x=max(o[0] for o in obs)+rng.choice([90,105,120,150,180,210,270])
    else:
        if rng.random()<.6:spike(x);x+=rng.choice([120,150,180,210])
        h=rng.choice([1,2]);width=rng.randint(3,9)
        for j in range(width):
            for k in range(h):block(x+30*j,105+30*k)
        if rng.random()<.8:spike(x+30*rng.randint(1,width-1),105+30*h)
        x+=30*width;gap=rng.choice([60,90,120,150]);h2=max(1,min(3,h+rng.choice([-1,0,1])))
        if rng.random()<.75:
            for j in range(gap//30):obs.append((float(x+j*30),92.,9.,10.8,2,2))
        x+=gap;w=rng.randint(1,6)
        for j in range(w):
            for k in range(h2):block(x+30*j,105+30*k)
        if w>=3 and rng.random()<.5:spike(x+30*rng.randint(1,w-1),105+30*h2)
        x+=30*w+rng.choice([120,180,240]);spike(x)
    return freeze((obs,max(o[0] for o in obs)+rng.choice([180,240,300]),cat))

def build(n,rng,seen,deadline,source=None,cat=None):
    out=[];tries=0;pool=list(source) if source is not None else None
    if pool is not None:rng.shuffle(pool)
    while len(out)<n and tries<max(80,40*n):
        check(deadline);c=cat or ('flat' if len(out)%4==0 else 'mixed')
        if pool is not None:
            if not pool:break
            lv=pool.pop()
        else:lv=short_layout(rng,c) if rng.random()<.65 else new_layout(rng,c)
        tries+=1
        if lv in seen:continue
        seen.add(lv);ex=TimingExpert(lv)
        if ex.solvable:out.append(ex)
    if len(out)!=n:raise RuntimeError(f'Could only construct {len(out)}/{n} solvable layouts')
    return out

@torch.inference_mode()
def evaluate(model,groups,seed,deadline):
    model.eval();out={}
    for name,exs in groups.items():
        es=[make_env(e,seed+7919*i) for i,e in enumerate(exs)];active=list(range(len(es)));tick=0
        while active:
            if tick%64==0:check(deadline)
            eligible=[i for i in active if es[i].g];acts={}
            if eligible:
                x=np.asarray([encode_observation(es[i].state()) for i in eligible],np.float32)
                acts=dict(zip(eligible,model(torch.from_numpy(x))[0].argmax(1).tolist()))
            for i in active:es[i].step(acts.get(i,0))
            active=[i for i in active if not(es[i].dead or es[i].won)];tick+=1
        out[name]={}
        for cat in ('flat','mixed'):
            a=[e for e in es if e.lv[2]==cat]
            if a:out[name][cat]=dict(wins=sum(e.won for e in a),n=len(a),mean_pct=float(np.mean([min(100.,100*e.geom.x[e.i]/e.lv[1]) for e in a])))
    return out

def stratified(n,rng,deadline,source):
    if n<2:return build(n,rng,set(),deadline,source)
    nf=max(1,n//3)
    return build(nf,rng,set(),deadline,[l for l in source if l[2]=='flat'])+build(n-nf,rng,set(),deadline,[l for l in source if l[2]=='mixed'])

def score(m):
    rows=[v for g in m.values() for v in g.values()];mixed=[g['mixed']['wins']/g['mixed']['n'] for g in m.values() if 'mixed' in g]
    # Prefer balanced success, then total success and progress. Same validation set for all models.
    return (min(mixed),sum(v['wins'] for v in rows)/sum(v['n'] for v in rows),sum(v['mean_pct']*v['n'] for v in rows)/sum(v['n'] for v in rows))

def collect(exs,model,rng,seed,deadline):
    """Expert labels across viable grounded states plus policy-visited states near failures.
    Never label the actual collision as a correct action; only use viable DP states.
    """
    xs=[];ys=[];weights=[];failure=[];nfail=0;num=0
    def add(e,a,w):
        xs.append(encode_observation(e.state()));ys.append(a);weights.append(w)
    for j,ex in enumerate(exs):
        check(deadline)
        # Verify the timing teacher itself before accepting labels.
        e=make_env(ex,seed+j,distractors=False)
        while not(e.dead or e.won):
            a=ex.label(e)
            if a is None:raise RuntimeError('Teacher left viable set')
            e.step(a)
        if not e.won:raise RuntimeError('Teacher failed')
        e=make_env(ex,seed+j)
        for (i,y),a in ex.actions.items():
            # Dense viable windows plus subsampled wait states; mandatory decisions higher weight.
            if a or rng.random()<.19:
                e.i=i;e.y=y;e.v=0.;e.g=True;e.prev=0
                mandatory=not all(ex.opt[i,y]);add(e,a,1.6 if mandatory else 1.)
        # Run a full autonomous policy. Store recent recoverable decision states for correction.
        e=make_env(ex,seed+j+100000);tail=collections.deque(maxlen=200)
        with torch.inference_mode():
            while not(e.dead or e.won):
                if e.i%128==0:check(deadline)
                a=0
                if e.g:
                    obs=np.asarray(encode_observation(e.state()),np.float32);a=int(model(torch.from_numpy(obs)[None])[0].argmax(1).item());label=ex.label(e)
                    if label is not None:
                        tail.append((obs,label,a!=label,not all(ex.opt[e.i,e.y])))
                        if a!=label:xs.append(obs);ys.append(label);weights.append(2.5)
                e.step(a)
        num+=1
        if e.dead:
            nfail+=1;failure.append(ex)
            for obs,label,disagree,mandatory in tail:
                if disagree or mandatory or rng.random()<.12:xs.append(obs);ys.append(label);weights.append(3. if disagree or mandatory else 1.5)
    return (np.asarray(xs,np.float32),np.asarray(ys,np.int64),np.asarray(weights,np.float32)),failure,dict(episodes=num,failures=nfail,labels=len(ys),jumps=int(sum(ys)))

def worker(a):
    deadline=time.monotonic()+60*a.minutes- min(120,60*a.minutes*.15)
    # Reserve time for final independent evaluation. A parent watchdog enforces the total budget.
    train_until=deadline-min(90,60*a.minutes*.15)
    torch.set_num_threads(a.threads);torch.manual_seed(a.seed);rng=random.Random(a.seed);ng=np.random.default_rng(a.seed)
    meta=json.loads(a.metadata.read_text(encoding='utf-8-sig'));old={k:[freeze(l) for l in meta[k]] for k in ('train','val','test_layouts')}
    model=ActorCritic();model.load_state_dict(torch.load(a.load,map_location='cpu',weights_only=True));model.eval();anchor=copy.deepcopy(model).requires_grad_(False).eval()
    a.save.parent.mkdir(parents=True,exist_ok=True);mp=a.save.with_suffix('.json');atomic_model(a.save,model)
    report=dict(status='initializing',seed=a.seed,source=str(a.load),minutes=a.minutes,best_round=0,history=[],baseline_validation=None,validation=None,test=None)
    atomic_json(mp,report);seen=set(sum(old.values(),[]));history=report['history'];best=None;val=test=None
    try:
        # Old splits remain disjoint; new validation and test are generated from separate random draws.
        val={'old':stratified(a.holdout,rng,train_until,old['val']),'new':build(a.holdout,rng,seen,train_until)}
        test={'old':stratified(a.holdout,rng,train_until,old['test_layouts']),'new':build(a.holdout,rng,seen,train_until)}
        replay=stratified(a.replay,rng,train_until,old['train']);best=evaluate(model,val,a.seed+101,train_until);report.update(status='training',baseline_validation=best,validation=best);atomic_json(mp,report);print('BASE VAL',json.dumps(best),flush=True)
        buffer=collections.deque();hard=[];r=0;stale=0;opt=torch.optim.AdamW(model.parameters(),lr=a.lr)
        while True:
            check(train_until);r+=1
            # Fresh random layouts every round; previous failure layouts kept only in a small rehearsal pool.
            exs=build(a.fresh,rng,seen,train_until)
            batch=exs+rng.sample(replay,min(len(replay),max(2,a.fresh//2)))+rng.sample(hard,min(len(hard),max(1,a.fresh//2)))
            print(f'ROUND {r}: fresh={len(exs)} replay={len(batch)-len(exs)}',flush=True)
            model.eval()
            data,failed,stats=collect(batch,model,rng,a.seed+r*1000,train_until);print('COLLECT',stats,flush=True)
            hard=list({e.lv:e for e in hard+failed}.values());rng.shuffle(hard);hard=hard[:a.fresh*3]
            buffer.append(data)
            while len(buffer)>1 and sum(len(z[1]) for z in buffer)>a.max_rows:buffer.popleft()
            xx=np.concatenate([z[0] for z in buffer]);yy=np.concatenate([z[1] for z in buffer]);ww=np.concatenate([z[2] for z in buffer]);
            if len(yy)>a.max_rows:
                ids=ng.choice(len(yy),a.max_rows,replace=False);xx,yy,ww=xx[ids],yy[ids],ww[ids]
            x=torch.from_numpy(xx);y=torch.from_numpy(yy);w=torch.from_numpy(ww)
            lossval=0.;model.train()
            for ep in range(a.epochs):
                for ids in torch.randperm(len(y)).split(512):
                    check(train_until);logits=model(x[ids])[0];ce=F.cross_entropy(logits,y[ids],reduction='none');loss=(ce*w[ids]).mean()
                    # A small KL penalty against original timing checkpoint limits large regressions.
                    with torch.no_grad():p=anchor(x[ids])[0].softmax(1)
                    loss=loss+a.kl*F.kl_div(logits.log_softmax(1),p,reduction='batchmean');opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step();lossval=float(loss.detach())
                print(f'ROUND {r} epoch {ep+1}/{a.epochs} loss={lossval:.5f}',flush=True)
            v=evaluate(model,val,a.seed+101,train_until)
            baseflat=report['baseline_validation']['old'].get('flat');curflat=v['old'].get('flat')
            flat_ok=not baseflat or not curflat or (curflat['wins']>=baseflat['wins']-1 and curflat['mean_pct']>=baseflat['mean_pct']-10.)
            promote=flat_ok and score(v)>score(best)
            if promote:
                atomic_model(a.save,model);best=v;report.update(best_round=r,validation=v);stale=0;print('NEW BEST',r,flush=True)
            else:
                stale+=1
                if stale>=5:
                    model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));opt=torch.optim.AdamW(model.parameters(),lr=a.lr*random.Random(a.seed+r).choice([.5,.75,1.]));stale=0;print('ROLLBACK to best; retaining training buffer',flush=True)
            history.append(dict(round=r,collection=stats,replay_rows=len(y),validation=v,promoted=promote));report['rounds_completed']=r;atomic_json(mp,report);print('VAL',json.dumps(v),flush=True)
    except Budget:print('Training budget reached; retaining best validated checkpoint.',flush=True)
    report['status']='training_finished';atomic_json(mp,report)
    if test is not None and best is not None:
        try:
            model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));base_test=evaluate(anchor,test,a.seed+202,deadline);res=evaluate(model,test,a.seed+202,deadline);report['test']=dict(baseline=base_test,selected=res);print('FINAL TEST',json.dumps(report['test']),flush=True)
        except Budget:print('Not enough remaining time for complete independent test.',flush=True)
    report['status']='finished';atomic_json(mp,report);print('BEST ROUND',report['best_round'],'CHECKPOINT',a.save,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('load','metadata','save'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--minutes',type=float,default=115)
    for k,v in [('threads',6),('seed',20261208),('fresh',20),('replay',24),('holdout',24),('epochs',3),('max-rows',180000)]:p.add_argument('--'+k,type=int,default=v)
    p.add_argument('--lr',type=float,default=.0002);p.add_argument('--kl',type=float,default=.025);p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS);a=p.parse_args()
    if not 0.5<=a.minutes<=118 or min(a.threads,a.epochs,a.replay,a.fresh,a.holdout)<1 or a.max_rows<1000:p.error('Invalid budget/counts')
    if not a.load.is_file() or not a.metadata.is_file():p.error('Missing input files')
    if a.save.exists() or a.save.with_suffix('.json').exists():p.error('Output exists; use a unique run')
    if a.worker:worker(a);return
    # Wall-clock limit, including startup, generation, training and final test. No subprocess tree in worker.
    proc=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),*sys.argv[1:],'--worker'])
    try:rc=proc.wait(timeout=60*a.minutes)
    except subprocess.TimeoutExpired:
        proc.kill();proc.wait();print('Hard time limit: best atomically saved checkpoint retained.',flush=True);rc=0
    except KeyboardInterrupt:
        proc.kill();proc.wait();raise
    if rc:raise SystemExit(rc)
if __name__=='__main__':main()
