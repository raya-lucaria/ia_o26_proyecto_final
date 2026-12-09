"""Offline PPO on randomized, solvable cube geometries; no fixed real level or human input.
Requires existing train_dagger_vertical, train_bc_vertical, stereo_geometry_probe_v2 modules.
"""
import argparse, copy, json, math, random
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from gd_bridge import encode_observation, OBS_DIM
from train_rl import ActorCritic
from train_dagger_vertical import Expert, freeze, novel_layout, make_env
from stereo_geometry_probe_v2 import DX, GROUND


def layout(rng, cat):
    if cat=='flat': return freeze(novel_layout(rng,'flat'))
    objects=[]; x=rng.choice(range(180,481,30))
    def spike(x,y=105.): objects.append((float(x),float(y),6.,12.,2,2))
    def platform(x,h,w):
        for j in range(w):
            for k in range(h): objects.append((float(x+30*j),105.+30*k,30.,30.,1,0))
    for _ in range(rng.randint(3,7)):
        if rng.random()<.27:
            for k in range(rng.randint(1,3)):spike(x+30*k)
            x+=rng.choice([210,270,330,420]);continue
        h=rng.choice([1,1,2]);w=rng.randint(3,12);platform(x,h,w)
        if w>=6 and rng.random()<.7:
            j=rng.randint(2,w-3);spike(x+30*j,105.+30*h)
            if j+1<w-1 and rng.random()<.25:spike(x+30*(j+1),105.+30*h)
        x+=30*w
        if rng.random()<.6:
            for j in range(rng.randint(1,3)):objects.append((float(x+30*j),92.,9.,10.8,2,2))
        x+=rng.choice([150,180,240,300,360])
    return freeze((objects,float(max(o[0] for o in objects)+300),cat))


def generate(n,rng,seen,label):
    out=[];tries=0
    while len(out)<n and tries<40*n:
        tries+=1;cat='flat' if len(out)%3==0 else 'mixed';lv=layout(rng,cat)
        if lv in seen:continue
        seen.add(lv);ex=Expert(lv)
        if not ex.solvable:continue
        out.append(ex)
        if len(out)%10==0 or len(out)==n:print(f'{label}: {len(out)}/{n} solvable ({tries} candidates)',flush=True)
    if len(out)!=n:raise RuntimeError(f'{label}: insufficient solvable levels')
    return out


def features(envs):return torch.from_numpy(np.asarray([encode_observation(e.state()) for e in envs],np.float32))

@torch.no_grad()
def evaluate(model,expert_sets,seed):
    # Independent validation at level starts, with no teacher or random starts.
    model.eval();results={}
    for name,experts in expert_sets.items():
        es=[make_env(ex,seed+7919*i) for i,ex in enumerate(experts)];active=list(range(len(es)))
        while active:
            actions=model(features([es[i] for i in active]))[0].argmax(1).tolist()
            for i,a in zip(active,actions):es[i].step(a)
            active=[i for i in active if not(es[i].dead or es[i].won)]
        results[name]={}
        for c in ('flat','mixed'):
            group=[e for e in es if e.lv[2]==c]
            if group:results[name][c]={'wins':sum(e.won for e in group),'n':len(group),'mean_pct':float(np.mean([min(100,100*e.geom.x[e.i]/e.lv[1]) for e in group]))}
    return results

def score(r):
    rows=[v for group in r.values() for v in group.values()];rates=[v['wins']/v['n'] for v in rows]
    return (min(rates),sum(rates)/len(rates),sum(v['mean_pct'] for v in rows)/len(rows))

class Pool:
    def __init__(self,experts,rng):
        self.rng=rng;self.groups={c:[e for e in experts if e.lv[2]==c] for c in ('flat','mixed')};self.starts={}
        for ex in experts:
            # Only states the mathematical expert can recover from; include distant positions.
            candidates=[]
            for i,y in ex.actions:
                if i>25 and i<ex.geom.n-100 and i%7==0 and any(0<=x-ex.geom.x[i]<=160 for x,*_ in ex.geom.haz+ex.geom.sol):candidates.append((i,y))
            self.starts[id(ex)]=candidates
    def reset(self):
        ex=self.rng.choice(self.groups['mixed' if self.rng.random()<.7 else 'flat']);e=make_env(ex,self.rng.randrange(2**31));e.expert=ex;starts=self.starts[id(ex)]
        if starts and self.rng.random()<.8:e.i,e.y=self.rng.choice(starts)
        return e

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('load','bc-metadata','dagger-metadata','save'):p.add_argument('--'+k,type=Path,required=True)
    for k,v in [('updates',60),('envs',24),('horizon',256),('new-levels',120),('replay-levels',90),('holdout',30),('epochs',4),('threads',6),('seed',84321),('eval-every',5)]:p.add_argument('--'+k,type=int,default=v)
    p.add_argument('--lr',type=float,default=5e-5);p.add_argument('--kl',type=float,default=.06);p.add_argument('--expert-coef',type=float,default=.15);a=p.parse_args()
    if min(a.updates,a.envs,a.horizon,a.new_levels,a.replay_levels,a.holdout,a.epochs,a.threads,a.eval_every)<1 or min(a.new_levels,a.replay_levels,a.holdout)<3:p.error('Invalid counts')
    meta=a.save.with_suffix('.json');roundlog=a.save.with_suffix('.jsonl')
    if any(x.exists() for x in (a.save,meta,roundlog)):p.error('Output exists; choose a new name')
    torch.set_num_threads(a.threads);torch.manual_seed(a.seed);rng=random.Random(a.seed)
    bc=json.loads(a.bc_metadata.read_text(encoding='utf-8-sig'));dag=json.loads(a.dagger_metadata.read_text(encoding='utf-8-sig'))
    oldtrain=list(dict.fromkeys(freeze(lv) for lv in bc['train']+dag['train_layouts']));rng.shuffle(oldtrain)
    oldval=list(dict.fromkeys(freeze(lv) for lv in bc['val']+dag['novel_val']));oldtest=list(dict.fromkeys(freeze(lv) for lv in bc['test_layouts']+dag['novel_test']))
    if set(oldtrain)&(set(oldval)|set(oldtest)) or set(oldval)&set(oldtest):raise RuntimeError('Training/holdout layout overlap')
    seen=set(oldtrain+oldval+oldtest);replay=[]
    for lv in oldtrain:
        ex=Expert(lv)
        if ex.solvable:replay.append(ex)
        if len(replay)==a.replay_levels:break
    if len(replay)<a.replay_levels:raise RuntimeError('Not enough replay layouts')
    new=generate(a.new_levels,rng,seen,'NEW TRAIN');val=generate(a.holdout,rng,seen,'NEW VAL');test=generate(a.holdout,rng,seen,'NEW TEST')
    valsets={'previous':[Expert(lv) for lv in oldval],'new':val};testsets={'previous':[Expert(lv) for lv in oldtest],'new':test}
    pool=Pool(replay+new,rng);envs=[pool.reset() for _ in range(a.envs)]
    model=ActorCritic();model.load_state_dict(torch.load(a.load,map_location='cpu',weights_only=True));anchor=copy.deepcopy(model).eval().requires_grad_(False)
    # Independent critic: value gradients cannot alter the actor features.
    critic=nn.Sequential(nn.Linear(OBS_DIM,256),nn.Tanh(),nn.Linear(256,128),nn.Tanh(),nn.Linear(128,1));critic[-1].weight.data.zero_();critic[-1].bias.data.zero_()
    actor_opt=torch.optim.Adam(list(model.backbone.parameters())+list(model.actor.parameters()),lr=a.lr);critic_opt=torch.optim.Adam(critic.parameters(),lr=3e-4)
    a.save.parent.mkdir(parents=True,exist_ok=True);base=evaluate(model,valsets,a.seed+1);best=base;bestscore=score(base);best_update=0;torch.save(model.state_dict(),a.save);print('BASE VAL',json.dumps(base),flush=True)
    history=[];gamma=.997;lam=.97
    with roundlog.open('x',encoding='utf8') as lf:
        for u in range(1,a.updates+1):
            obs=[];actions=[];logs=[];values=[];rewards=[];dones=[];teacher=[];wins=deaths=0
            with torch.no_grad():
                for t in range(a.horizon):
                    x=features(envs);dist=torch.distributions.Categorical(logits=model(x)[0]);act=dist.sample();v=critic(x).squeeze(-1)
                    rr=[];dd=[];tt=[]
                    for i,(e,b) in enumerate(zip(envs,act.tolist())):
                        label=e.expert.label(e) if e.g else None
                        # Collect corrections only on recoverable grounded states near relevant obstacles.
                        near=any(0<=o[0]<=160 and int(o[4]) in (1,2) for o in e.state()['objects']) if label is not None else False
                        tt.append(int(label) if label is not None and near else -1)
                        e.step(b);done=e.dead or e.won;rr.append(2. if e.won else -2. if e.dead else .005);dd.append(done)
                        if done:wins+=int(e.won);deaths+=int(e.dead);envs[i]=pool.reset()
                    obs.append(x);actions.append(act);logs.append(dist.log_prob(act));values.append(v);rewards.append(torch.tensor(rr));dones.append(torch.tensor(dd,dtype=torch.float32));teacher.append(torch.tensor(tt,dtype=torch.long))
                nextv=critic(features(envs)).squeeze(-1);adv=torch.zeros_like(nextv);aa=[]
                for t in reversed(range(a.horizon)):
                    mask=1-dones[t];delta=rewards[t]+gamma*nextv*mask-values[t];adv=delta+gamma*lam*mask*adv;aa.append(adv);nextv=values[t]
                adv=torch.cat(list(reversed(aa)));target=adv+torch.cat(values);adv=(adv-adv.mean())/(adv.std(unbiased=False)+1e-8)
                x=torch.cat(obs);act=torch.cat(actions);oldlog=torch.cat(logs);teacher=torch.cat(teacher);ref=anchor(x)[0].softmax(1)
            # Critic warmup for first two updates, actor starts afterwards.
            for ep in range(a.epochs):
                for ids in torch.randperm(len(act)).split(512):
                    pred=critic(x[ids]).squeeze(-1);vl=F.smooth_l1_loss(pred,target[ids]);critic_opt.zero_grad();vl.backward();nn.utils.clip_grad_norm_(critic.parameters(),1.);critic_opt.step()
                    if u<=2:continue
                    logits=model(x[ids])[0];d=torch.distributions.Categorical(logits=logits);ratio=(d.log_prob(act[ids])-oldlog[ids]).exp();clip=ratio.clamp(.9,1.1);pl=-torch.minimum(ratio*adv[ids],clip*adv[ids]).mean()+a.kl*F.kl_div(logits.log_softmax(1),ref[ids],reduction='batchmean')-.002*d.entropy().mean()
                    mask=teacher[ids]>=0
                    if mask.any() and a.expert_coef>0:
                        pl=pl+a.expert_coef*F.cross_entropy(logits[mask],teacher[ids][mask],weight=torch.tensor([1.,3.]))
                    actor_opt.zero_grad();pl.backward();nn.utils.clip_grad_norm_(list(model.backbone.parameters())+list(model.actor.parameters()),.5);actor_opt.step()
            row={'update':u,'rollout_wins':wins,'rollout_deaths':deaths,'expert_labels':int((teacher>=0).sum())};print(f'UPDATE {u}/{a.updates}: wins={wins} deaths={deaths} expert_labels={int((teacher>=0).sum())}',flush=True)
            if u%a.eval_every==0 or u==a.updates:
                v=evaluate(model,valsets,a.seed+1);row['validation']=v;sc=score(v);print('VAL',json.dumps(v),flush=True)
                if sc>bestscore:best=v;bestscore=sc;best_update=u;tmp=a.save.with_suffix('.tmp');torch.save(model.state_dict(),tmp);tmp.replace(a.save);print('NEW BEST',u,flush=True)
            history.append(row);lf.write(json.dumps(row)+'\n');lf.flush()
    model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));result={'baseline':evaluate(anchor,testsets,a.seed+2),'selected':evaluate(model,testsets,a.seed+2)}
    meta.write_text(json.dumps({'seed':a.seed,'best_update':best_update,'baseline_validation':base,'validation':best,'test':result,'history':history},indent=2),encoding='utf8');print('BEST',best_update,'TEST',json.dumps(result),flush=True)
if __name__=='__main__':main()
