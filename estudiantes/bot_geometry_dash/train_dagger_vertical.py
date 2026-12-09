"""Offline DAgger for the calibrated cube simulator. No human demos or level-specific replay at inference.
Requires train_bc_vertical.py, stereo_geometry_probe_v2.py and the existing repo modules.
"""
import argparse, json, math, random, copy
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from gd_bridge import encode_observation
from train_rl import ActorCritic
from train_bc_vertical import Env, layout
from stereo_geometry_probe_v2 import Geometry, DX, GROUND


def freeze(lv):
    objects,end,cat=lv
    return tuple(sorted(tuple(o) for o in objects)),float(end),cat


def novel_layout(rng,cat):
    objects,end,_=layout(rng,cat); objects=set(objects)
    # New layouts, not excerpts from Stereo Madness. Solvability checked below.
    for x,y,w,h,k,s in list(sorted(objects)):
        if k==2 and y==105 and rng.random()<.13:
            objects.add((x+30,y,w,h,k,s)); objects.add((x+60,y,w,h,k,s))
        if k==1 and rng.random()<.24:
            objects.add((x+30,y,w,h,k,s))
            if rng.random()<.35: objects.add((x+60,y,w,h,k,s))
        if k==1 and rng.random()<.06 and not any(o[0]==x and o[1]>y and o[4]==1 for o in objects):
            objects.add((x,y+30,6.,12.,2,2))
    shift=rng.choice([-30,0,30,90,180,360]);objects=tuple(sorted((x+shift,y,w,h,k,s) for x,y,w,h,k,s in objects))
    return objects,max(o[0] for o in objects)+rng.choice([210.,300.,450.,600.]),cat


class Expert:
    """Backward DP over all recoverable grounded states, not just one demonstration."""
    def __init__(self,lv):
        self.lv=lv;self.geom=g=Geometry(lv[0],DX,lv[1]);self.actions={};cost={}
        for i in range(g.n-1,-1,-1):
            for y in g.heights:
                if not g.supports(i,y) or not g.safe(i,y):continue
                best=math.inf;act=None
                for a in (0,1):
                    e=g.edge(i,y,a)
                    if e is None:continue
                    j,states=e;tail=0. if j==g.n else cost.get((j,states[-1][0]),math.inf)
                    if not math.isfinite(tail):continue
                    margin=min((max(lo-ny,ny-hi) for t,(ny,_,_) in enumerate(states,1) for lo,hi in g.haz_at[i+t]),default=math.inf)
                    c=tail+1000*a+(30/(1+max(0,margin)) if math.isfinite(margin) else 0)
                    if c<best:best=c;act=a
                if act is not None:cost[i,y]=best;self.actions[i,y]=act
        self.solvable=(0,GROUND) in self.actions
    def label(self,e):
        # In this cube model the action has no effect in the air; release by convention.
        if not e.g:return 0
        return self.actions.get((e.i,e.y))


def make_env(ex,seed,distractors=True):
    e=Env.__new__(Env);e.lv=ex.lv;e.geom=ex.geom;e.i=0;e.y=GROUND;e.v=0.;e.g=True;e.prev=0;e.dead=False;e.won=False
    obs=list(ex.lv[0])+[(0.,105.,6.,12.,2,2)]
    # Simulated *inert* high objects, solely to make perception less sensitive to irrelevant features.
    # No actual portal dynamics are claimed; keep them above all reachable cube trajectories.
    rng=random.Random(seed)
    if distractors and rng.random()<.65:
        top=max([GROUND]+[y+h/2+15 for x,y,w,h,k,s in ex.lv[0] if k==1])+100
        for _ in range(rng.randint(1,4)):
            x=rng.uniform(65,max(66,ex.lv[1]-30));obs.append((x,top+rng.choice([0,30,60]),30.,30.,6,20))
    e.objects=np.array(sorted(obs),dtype=float);e.centers=e.objects[:,0]
    return e


def select_new(n,seed,seen,label):
    rng=random.Random(seed);out=[];tries=0
    while len(out)<n and tries<25*n:
        tries+=1;cat='flat' if len(out)%3==0 else 'mixed';lv=freeze(novel_layout(rng,cat))
        if lv in seen:continue
        seen.add(lv);ex=Expert(lv)
        if not ex.solvable:continue
        out.append(ex)
        if len(out)%10==0 or len(out)==n:print(f'{label}: {len(out)}/{n} solvable ({tries} candidates)',flush=True)
    if len(out)!=n:raise RuntimeError(f'{label}: only {len(out)}/{n} solvable')
    return out


def prepare_old(levels,n,seed):
    rng=random.Random(seed);pool=list(levels);rng.shuffle(pool);out=[]
    for lv in pool:
        ex=Expert(lv)
        if ex.solvable:out.append(ex)
        if len(out)%20==0 and out:print(f'Replay experts: {len(out)}/{n}',flush=True)
        if len(out)==n:return out
    raise RuntimeError('Not enough solvable replay levels')


@torch.no_grad()
def rollout(model,experts,seed,beta,collect=False,pure=False,sample=False):
    """DAgger labels are expert responses to policy-visited states. beta is teacher intervention probability."""
    rng=np.random.default_rng(seed);gen=torch.Generator().manual_seed(seed);model.eval()
    envs=[make_env(ex,seed+7919*i) for i,ex in enumerate(experts)];active=list(range(len(envs)))
    xs=[];ys=[];counts=Counter();greedy_mask=rng.random(len(envs))<.5
    while active:
        states=[envs[i].state() for i in active];features=np.asarray([encode_observation(s) for s in states],np.float32)
        if pure:acts=np.zeros(len(active),dtype=np.int64)
        else:
            probs=model(torch.from_numpy(features))[0].softmax(1);greedy=probs.argmax(1).numpy();draw=torch.multinomial(probs,1,generator=gen).squeeze(1).numpy()
            acts=draw if sample else greedy
            if collect:acts=np.where(greedy_mask[active],greedy,draw)
        for j,i in enumerate(active):
            e=envs[i];label=experts[i].label(e) if collect or pure else None;a=int(acts[j]);counts['steps']+=1
            if collect or pure:
                if label is None:counts['unrecoverable']+=1
                else:
                    counts['labelable']+=1
                    disagree=(a!=label and e.g and not pure);counts['ground_disagree']+=int(disagree)
                    near=any(-25<=o[0]<=180 and int(o[4]) in (1,2) and abs(e.geom.x[e.i]+o[0])>.1 for o in states[j]['objects'])
                    if collect and (label or disagree or (e.g and (near and e.i%2==0 or e.i%10==0)) or e.i%20==0):
                        xs.append(features[j].copy());ys.append(label)
                    if pure or (not pure and rng.random()<beta):a=label
            e.step(a)
        active=[i for i in active if not(envs[i].dead or envs[i].won)]
    results={}
    for cat in ('flat','mixed'):
        es=[e for e in envs if e.lv[2]==cat]
        if es:results[cat]=dict(wins=sum(e.won for e in es),n=len(es),mean_pct=float(np.mean([min(100.,100*e.geom.x[e.i]/e.lv[1]) for e in es])))
    return results,np.asarray(xs,np.float32),np.asarray(ys,np.int64),dict(counts)


def evaluate(model,experts,seed):
    return {mode:rollout(model,experts,seed,0,sample=mode=='sample')[0] for mode in ('greedy','sample')}


def score(metrics):
    cats=('flat','mixed');rates=[];progress=[]
    for c in cats:
        rows=[v[c] for m in metrics.values() for v in m.values() if c in v]
        rates.append(sum(r['wins'] for r in rows)/sum(r['n'] for r in rows));progress.append(sum(r['mean_pct']*r['n'] for r in rows)/sum(r['n'] for r in rows))
    return (min(rates),sum(rates)/2,sum(progress)/2)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--load',type=Path,required=True);p.add_argument('--metadata',type=Path,required=True);p.add_argument('--save',type=Path,required=True)
    for k,v in [('rounds',6),('new-levels',120),('replay-levels',90),('levels-per-round',90),('holdout',30),('epochs',5),('threads',6),('seed',73219),('max-rows',450000)]:p.add_argument('--'+k,type=int,default=v)
    p.add_argument('--lr',type=float,default=0.00015);p.add_argument('--kl',type=float,default=.08);a=p.parse_args()
    meta_path=a.save.with_suffix('.json')
    if a.save.exists() or meta_path.exists():p.error('Output exists; choose new names')
    if min(a.rounds,a.new_levels,a.replay_levels,a.levels_per_round,a.holdout,a.epochs,a.threads)<1 or a.holdout<3 or a.max_rows<2000:p.error('Invalid counts')
    if not a.load.is_file() or not a.metadata.is_file():p.error('Missing checkpoint or metadata')
    torch.set_num_threads(a.threads);torch.manual_seed(a.seed);rng=np.random.default_rng(a.seed)
    meta=json.loads(a.metadata.read_text(encoding='utf-8-sig'));old={k:[freeze(lv) for lv in meta[k]] for k in ('train','val','test_layouts')};seen=set(sum(old.values(),[]))
    if len(old['train'])<a.replay_levels:p.error('Not enough old train layouts')
    replay=prepare_old(old['train'],a.replay_levels,a.seed);new=select_new(a.new_levels,a.seed+1,seen,'NEW TRAIN');newval=select_new(a.holdout,a.seed+2,seen,'NEW VAL');newtest=select_new(a.holdout,a.seed+3,seen,'NEW TEST')
    oldval=[Expert(lv) for lv in old['val']];oldtest=[Expert(lv) for lv in old['test_layouts']]
    if not all(e.solvable for e in oldval+oldtest):raise RuntimeError('Previous validation/test differs from simulator')
    model=ActorCritic();model.load_state_dict(torch.load(a.load,map_location='cpu',weights_only=True));anchor=copy.deepcopy(model).eval();anchor.requires_grad_(False)
    opt=torch.optim.Adam(model.parameters(),lr=a.lr);a.save.parent.mkdir(parents=True,exist_ok=True)
    def val():return {'previous':evaluate(model,oldval,a.seed+4),'novel':evaluate(model,newval,a.seed+5)}
    best=val();best_score=score(best);best_round=0;torch.save(model.state_dict(),a.save);print('ROUND 0 VAL',json.dumps(best),flush=True)
    # Fixed expert replay prevents forgetting. A growing buffer stores corrective labels.
    pool=replay+new
    res,bx,by,c=rollout(model,pool,a.seed+6,1,collect=True,pure=True);print('EXPERT REPLAY',len(by),'labels',int(by.sum()),'jumps',json.dumps(res),flush=True)
    if not all(v['wins']==v['n'] for v in res.values()):raise RuntimeError('Expert replay failed')
    cx=np.empty((0,bx.shape[1]),np.float32);cy=np.empty(0,np.int64);history=[]
    for r in range(1,a.rounds+1):
        beta=max(.05,.65*(1-(r-1)/max(1,a.rounds-1)))
        idx=rng.choice(len(pool),size=min(a.levels_per_round,len(pool)),replace=False);subset=[pool[i] for i in idx]
        res,x,y,c=rollout(model,subset,a.seed+100*r,beta,collect=True);print(f'ROUND {r} beta={beta:.3f} labels={len(y)} jumps={int(y.sum())} stats={c} mixed rollout={json.dumps(res)}',flush=True)
        if len(y)==0:raise RuntimeError('No corrective labels')
        cx=np.concatenate((cx,x));cy=np.concatenate((cy,y));limit=max(1000,a.max_rows//2)
        if len(cy)>limit:
            ix=rng.choice(len(cy),limit,replace=False);cx=cx[ix];cy=cy[ix]
        # Balanced source replay, capped for memory. Oversampling of rare expert jumps is deliberately mild.
        take=min(len(by),max(1000,a.max_rows-len(cy)));ix=rng.choice(len(by),take,replace=False)
        tx=torch.from_numpy(np.concatenate((bx[ix],cx)));ty=torch.from_numpy(np.concatenate((by[ix],cy)))
        weight=min(6.,max(1.,math.sqrt((len(ty)-int(ty.sum()))/max(1,int(ty.sum())))));weights=torch.tensor([1.,weight]);model.train()
        for ep in range(a.epochs):
            total=0.
            for ids in torch.randperm(len(ty)).split(512):
                batch=tx[ids];logits=model(batch)[0]
                with torch.no_grad():ref=anchor(batch)[0].softmax(1)
                loss=F.cross_entropy(logits,ty[ids],weight=weights)+a.kl*F.kl_div(logits.log_softmax(1),ref,reduction='batchmean')
                opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step();total+=float(loss.detach())*len(ids)
            print(f'ROUND {r} epoch {ep+1}/{a.epochs} loss={total/len(ty):.5f}',flush=True)
        v=val();s=score(v);history.append(dict(round=r,beta=beta,labels=len(y),rollout=res,counts=c,validation=v));print(f'ROUND {r} VAL {json.dumps(v)} SCORE {s}',flush=True)
        if s>best_score:best=v;best_score=s;best_round=r;torch.save(model.state_dict(),a.save);print('NEW BEST',r,flush=True)
    model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));test={k:{'baseline':evaluate(anchor,es,a.seed+7),'selected':evaluate(model,es,a.seed+7)} for k,es in [('previous',oldtest),('novel',newtest)]}
    print('BEST ROUND',best_round,'TEST',json.dumps(test),flush=True)
    meta_path.write_text(json.dumps(dict(seed=a.seed,best_round=best_round,validation=best,test=test,history=history,train_layouts=[e.lv for e in pool],novel_val=[e.lv for e in newval],novel_test=[e.lv for e in newtest]),indent=2),encoding='utf8');print('Checkpoint:',a.save,'Metadata:',meta_path,flush=True)

if __name__=='__main__':main()
