"""Vectorized Double DQN for approximate cube gravity/orb dynamics. Offline only.
Physics of orbs/ceiling/inversion are provisional and randomized; not a GD calibration.
"""
import argparse,collections,copy,json,os,time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from mechanics_v4 import MechanicNet,CADENCE
from gd_bridge import encode_observation
DX=1.29825;DT=.225;G=.216;VJ=10.964;FLOOR=105.;CEIL=345.;MAXOBJ=24
# Actual bridge subtype integers, not editor object IDs. Orb impulses are hypotheses.
IMP={11:11.,12:7.5,13:0.,29:11.,32:-15.,35:15.5}
FAMILIES=('inverted','portal','boost','flip_orb','mixed')

def course(rng,cat):
    inv=bool(rng.integers(2)) if cat!='inverted' else True
    floor=FLOOR;ceil=float(rng.choice([315,345,375]));g=-1 if inv else 1
    surf=ceil if inv else floor;other=floor if inv else ceil
    x=float(rng.integers(70,115));obs=[]
    def add(x,y,w,h,k,s):obs.append([x,y,w,h,k,s])
    def spikes(x,y,n,spacing=30):
        for j in range(n):add(x+j*spacing,y,6,12,2,2)
    if cat=='inverted':
        for _ in range(3):
            n=int(rng.integers(1,4));spikes(x,surf,n);x+=(n-1)*30+float(rng.integers(110,215))
    elif cat=='portal':
        add(x,(floor+ceil)/2,24,ceil-floor+30,6,4 if inv else 3)
        x+=float(rng.integers(170,245));spikes(x,other,int(rng.integers(1,4)));x+=220
        add(x,(floor+ceil)/2,24,ceil-floor+30,6,3 if inv else 4);x+=210;spikes(x,surf,1);x+=100
    else:
        sub=int(rng.choice([11,12,35,32] if cat=='boost' else [13,29] if cat=='flip_orb' else [11,12,13,29,35,32]))
        # Orb reachable during a normal jump; gaps of varying width and approach.
        orb_x=x+float(rng.integers(45,85));orb_y=surf+g*float(rng.integers(35,62))
        add(orb_x,orb_y,30,30,4,sub)
        n=int(rng.integers(2,5)) if sub in (11,35) else int(rng.integers(1,4))
        spikes(x+15,surf,n,25);x+=max(185,n*25+110)
        if sub in (13,29):
            # Both surfaces may matter; some courses allow bypassing the orb.
            spikes(x+60,other,1);spikes(x+100,surf,1)
        else:spikes(x,surf,1)
        if cat=='mixed':
            x+=160;add(x,(floor+ceil)/2,24,ceil-floor+30,6,int(rng.choice([3,4,42])));x+=190;spikes(x,other,1)
        x+=180
    end=max(o[0] for o in obs)+125
    # Targeted starts within a jump, so the agent practices orb timing even before it
    # has learned every preceding jump. Retain full approach in most courses.
    start_y=None;start_v=0.
    if cat in ('boost','flip_orb','mixed') and rng.random()<.35:
        orb=next(o for o in obs if o[4]==4);shift=max(0.,orb[0]-float(rng.integers(22,55)))
        obs=[[o[0]-shift,*o[1:]] for o in obs if o[0]-shift>=-30];end-=shift
        start_y=orb[1]+g*float(rng.uniform(-10,10));start_v=g*float(rng.uniform(-3,5))
    return dict(objects=sorted(obs),inv=inv,ceiling=ceil,end=end,cat=cat,start_y=start_y,start_v=start_v)

class Batch:
    def __init__(self,courses,rng,randomize=False):
        self.n=len(courses);self.rng=rng;self.randomize=randomize;self.install(np.arange(self.n),courses,init=True)
    def install(self,ids,courses,init=False):
        if init:
            n=self.n;self.obj=np.zeros((n,MAXOBJ,6),np.float32);self.used=np.zeros((n,MAXOBJ),bool)
            for k in ('x','y','v','g','ceiling','end','grav','jump','orbscale','dx') :setattr(self,k,np.zeros(n,np.float32))
            for k in ('ground','prev','dead','won'):setattr(self,k,np.zeros(n,bool))
            self.activations=np.zeros(n,np.int32);self.flips=np.zeros(n,np.int32);self.cat=np.empty(n,object)
        for i,c in zip(ids,courses):
            o=np.asarray(c['objects'],np.float32);assert len(o)<=MAXOBJ
            self.obj[i]=0;self.obj[i,:len(o)]=o;self.used[i]=False;self.x[i]=self.v[i]=0;self.g[i]=-1 if c['inv'] else 1
            self.ceiling[i]=c['ceiling'];self.y[i]=self.ceiling[i] if c['inv'] else FLOOR;self.end[i]=c['end'];self.cat[i]=c['cat']
            self.ground[i]=c.get('start_y') is None
            if not self.ground[i]:self.y[i]=c['start_y'];self.v[i]=c['start_v']
            self.prev[i]=self.dead[i]=self.won[i]=False;self.activations[i]=self.flips[i]=0
            self.grav[i]=G*self.rng.uniform(.90,1.1) if self.randomize else G
            self.jump[i]=VJ*self.rng.uniform(.94,1.06) if self.randomize else VJ
            self.orbscale[i]=self.rng.uniform(.75,1.25) if self.randomize else 1
            self.dx[i]=DX*self.rng.uniform(.97,1.03) if self.randomize else DX
    def obs(self):
        n=self.n;o=self.obj;dx=o[:,:,0]-self.x[:,None];dy=o[:,:,1]-self.y[:,None]
        visible=(o[:,:,4]>0)&(dx>=-60)&(dx<=600)
        order=np.argsort(np.where(visible,dx,1e9),axis=1);j=np.arange(n)[:,None]
        a=o[j,order];d=dx[j,order];e=dy[j,order];mask=visible[j,order]
        q=np.zeros((n,280),np.float32);q[:,0]=self.y/300;q[:,1]=self.v/20;q[:,2]=self.ground;q[:,3]=self.g<0;q[:,5]=.9/15;q[:,7]=self.prev;q[:,8]=1
        b=q[:,16:].reshape(n,24,11);b[:,:,0]=d/600;b[:,:,1]=e/300;b[:,:,2]=a[:,:,2]/100;b[:,:,3]=a[:,:,3]/100
        for k in range(1,7):b[:,:,3+k]=a[:,:,4]==k
        b[:,:,10]=a[:,:,5]/50;b*=mask[:,:,None]
        return q
    def allowed(self):
        o=self.obj;dx=o[:,:,0]-self.x[:,None];dy=o[:,:,1]-self.y[:,None]
        near=((o[:,:,4]==4)&(np.abs(dx)<=o[:,:,2]/2+18)&(np.abs(dy)<=o[:,:,3]/2+18)).any(1)
        return (self.ground|near)&~(self.dead|self.won)
    def heuristic(self):
        o=self.obj;dx=o[:,:,0]-self.x[:,None];dy=(o[:,:,1]-self.y[:,None])*self.g[:,None]
        near=((o[:,:,4]==4)&(np.abs(dx)<=o[:,:,2]/2+14)&(np.abs(dy)<=o[:,:,3]/2+14)).any(1)
        spike=((o[:,:,4]==2)&(dx>=22)&(dx<=60)&(np.abs(dy)<25)).any(1)
        orb_ahead=((o[:,:,4]==4)&(dx>=45)&(dx<=90)&(dy>=20)&(dy<=70)).any(1)
        return (near&~self.prev | self.ground&(spike|orb_ahead)).astype(np.int64)
    def tick(self,hold):
        active=~(self.dead|self.won);o=self.obj;k=o[:,:,4];sub=o[:,:,5]
        dx=o[:,:,0]-self.x[:,None];dy=o[:,:,1]-self.y[:,None]
        touch=(np.abs(dx)<=o[:,:,2]/2+14)&(np.abs(dy)<=o[:,:,3]/2+14)&~self.used&active[:,None]
        portal=touch&(k==6);orb=touch&(k==4)&hold[:,None]&~self.prev[:,None]
        oldg=self.g.copy();boosted=orb.any(1)
        self.g[(portal&(sub==3)).any(1)]=-1;self.g[(portal&(sub==4)).any(1)]=1;self.g[(portal&(sub==42)).any(1)]*=-1;self.used|=portal
        j=orb.argmax(1);ids=np.arange(self.n);typ=sub[ids,j];self.used[ids[boosted],j[boosted]]=True
        for t,v in IMP.items():
            use=boosted&(typ==t)
            if t in (13,29):self.g[use]*=-1
            self.v[use]=self.g[use]*v*self.orbscale[use];self.ground[use]=False;self.activations[use]+=1
        flip=oldg!=self.g;self.flips+=flip;self.ground[flip]=False
        jump=active&self.ground&hold&~boosted;self.v[jump]=self.g[jump]*self.jump[jump];self.ground[jump]=False
        air=active&~self.ground;self.v[air]-=self.g[air]*self.grav[air];self.v=np.clip(self.v,-22,22)
        self.y[air]+=DT*self.v[air];self.x[active]+=self.dx[active]
        low=active&(self.y<=FLOOR);high=active&(self.y>=self.ceiling)
        self.y[low]=FLOOR;self.y[high]=self.ceiling[high];self.v[low|high]=0;self.ground[low|high]=(low&(self.g==1)|high&(self.g==-1))[low|high]
        hit=((k==2)&(np.abs(o[:,:,0]-self.x[:,None])<o[:,:,2]/2+13)&(np.abs(o[:,:,1]-self.y[:,None])<o[:,:,3]/2+13)).any(1)&active
        self.dead|=hit;self.won|=active&~hit&(self.x>=self.end);self.prev[active]=hold[active]
        return active,hit,boosted
    def step(self,a):
        a=np.where(self.allowed(),a,0)
        done0=self.dead|self.won;reward=np.zeros(self.n,np.float32)
        for _ in range(CADENCE):
            active,hit,boost=self.tick(a.astype(bool));reward+=active*.006-hit*1.0+boost*.10
        reward+=(self.won&~done0)*(1.5+.55*(self.activations>0))
        return reward,self.dead|self.won

def take(e,ids):
    q=object.__new__(Batch);q.n=len(ids);q.rng=e.rng;q.randomize=e.randomize
    for k,v in vars(e).items():
        if isinstance(v,np.ndarray):setattr(q,k,v[ids].copy())
    return q

def expert(c,rng,width=64,deadline=float('inf')):
    """Beam in approximate physics; only retain a verified simulated victory."""
    e=Batch([c],rng,False);paths=np.zeros((1,0),np.int8);changes=np.zeros(1,np.int32)
    for step in range(500):
        if time.monotonic()>=deadline:return None
        parents=np.repeat(np.arange(e.n),2);acts=np.tile(np.array([0,1],np.int8),e.n);q=take(e,parents);acts=np.where(q.allowed(),acts,0)
        ch=changes[parents]+(q.prev!=acts);pp=np.concatenate((paths[parents],acts[:,None]),1);q.step(acts)
        wins=np.flatnonzero(q.won)
        if len(wins):
            rank=2*q.activations[wins]-.04*ch[wins];wins=wins[np.argsort(-rank)];paths=np.unique(pp[wins[:min(12,len(wins))]],axis=0);check=Batch([c]*len(paths),rng,False);xs=[];ys=[]
            for a in paths.T:
                allowed=check.allowed();xx=check.obs();xs.append(xx[allowed]);ys.append(a[allowed]);check.step(a)
            if not check.won.all():return None
            xx=np.concatenate(xs);yy=np.concatenate(ys)
            # Exact duplicate rows with same action are redundant, but conflicting
            # viable actions are intentionally retained as a choice window.
            _,ix=np.unique(np.concatenate([np.round(xx,4),yy[:,None]],axis=1),axis=0,return_index=True)
            return xx[ix],yy[ix].astype(np.int64),int(check.activations.max())
        valid=np.flatnonzero(~q.dead)
        if not len(valid):return None
        # Preserve velocity/height/gravity/used-orb diversity; prefer smoother control.
        used=np.packbits(q.used,axis=1);rank=.22*q.activations-.012*ch+rng.random(q.n)*.60
        ordered=valid[np.argsort(-rank[valid])];keys=set();keep=[]
        for i in ordered:
            key=(round(float(q.y[i])/3),round(float(q.v[i])/.55),int(q.g[i]),bool(q.prev[i]),bool(q.ground[i]),used[i].tobytes())
            if key in keys:continue
            keys.add(key);keep.append(i)
            if len(keep)>=width:break
        ids=np.asarray(keep);e=take(q,ids);paths=pp[ids];changes=ch[ids]
    return None

def validate(net,courses,seed,threads=1):
    e=Batch(courses,np.random.default_rng(seed),False);old=torch.get_num_threads();torch.set_num_threads(threads)
    try:
        with torch.inference_mode():
            for _ in range(500):
                if (e.dead|e.won).all():break
                e.step(net(torch.from_numpy(e.obs())).argmax(1).numpy())
    finally:torch.set_num_threads(old)
    return {c:dict(n=int((e.cat==c).sum()),wins=int((e.won&(e.cat==c)).sum()),mean_pct=float(np.minimum(1,e.x[e.cat==c]/e.end[e.cat==c]).mean()*100),orb_activations=int(e.activations[e.cat==c].sum()),gravity_changes=int(e.flips[e.cat==c].sum()),wins_with_orb=int((e.won&(e.cat==c)&(e.activations>0)).sum()),wins_with_flip=int((e.won&(e.cat==c)&(e.flips>0)).sum())) for c in FAMILIES if (e.cat==c).any()}
def score(d):
    a=list(d.values());rates=[r['wins']/r['n'] for r in a];orb=[d[c]['wins_with_orb']/d[c]['n'] for c in ('boost','flip_orb','mixed') if c in d];return (.60*sum(rates)/len(rates)+.40*(sum(orb)/max(1,len(orb))),min(rates),sum(r['mean_pct'] for r in a)/len(a))
def save(path,m):
    t=path.with_name(path.name+'.tmp');torch.save(dict(format='mechanics_v4',model=m.state_dict()),t);os.replace(t,path)
def js(path,d):
    t=path.with_name(path.name+'.tmp');t.write_text(json.dumps(d,indent=2));os.replace(t,path)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--save',type=Path,required=True);p.add_argument('--load',type=Path);p.add_argument('--minutes',type=float,default=35);p.add_argument('--envs',type=int,default=32);p.add_argument('--threads',type=int,default=4);p.add_argument('--seed',type=int,default=72901);p.add_argument('--capacity',type=int,default=100000);p.add_argument('--holdout',type=int,default=20);p.add_argument('--steps',type=int,default=1000000);p.add_argument('--expert-levels',type=int,default=60);p.add_argument('--expert-width',type=int,default=64);a=p.parse_args()
    if a.save.exists() or a.save.with_suffix('.json').exists():p.error('Output exists')
    if min(a.minutes,a.envs,a.threads,a.capacity,a.holdout,a.steps,a.expert_width)<=0 or a.capacity<max(1024,a.envs) or a.expert_levels<0:p.error('invalid budgets')
    torch.set_num_threads(a.threads);torch.manual_seed(a.seed);rng=np.random.default_rng(a.seed);deadline=time.monotonic()+60*a.minutes
    def suite(seed):
        r=np.random.default_rng(seed);return [course(r,c) for c in FAMILIES for _ in range(a.holdout)]
    val=suite(a.seed+1);test=suite(a.seed+2);m=MechanicNet()
    if a.load:
        from mechanics_v4 import load_mechanics
        m.load_state_dict(load_mechanics(a.load).state_dict())
    initial_model=copy.deepcopy(m).eval();target=copy.deepcopy(m).eval();opt=torch.optim.AdamW(m.parameters(),lr=.00025);a.save.parent.mkdir(parents=True,exist_ok=True)
    best=validate(m,val,a.seed+3);initial=copy.deepcopy(best);
    def improves(v):
        old=sum(r['wins_with_orb'] for r in initial.values());new=sum(r['wins_with_orb'] for r in v.values());return score(v)>score(best) and new>=int(np.ceil(.7*old))
    save(a.save,m);history=[];beststep=0;print('BASE VAL',json.dumps(best),flush=True)
    js(a.save.with_suffix('.json'),dict(status='INITIALIZING',baseline_validation=initial,validation=best,physics='approximate; not calibrated for inversion/orbs'))
    # Seed the Q policy with mathematical successes, then let it learn from reward.
    teacher_x=[];teacher_y=[];teacher_acts=0;teacher_counts={c:0 for c in FAMILIES};expert_deadline=min(deadline,time.monotonic()+a.minutes*60*.35)
    for i in range(a.expert_levels*3):
        if len(teacher_x)>=a.expert_levels or time.monotonic()>=expert_deadline:break
        cat=min(FAMILIES,key=lambda c:teacher_counts[c]) if i%3 else FAMILIES[i%5];c=course(rng,cat);r=expert(c,rng,a.expert_width,expert_deadline)
        if r is None:continue
        teacher_x.append(r[0]);teacher_y.append(r[1]);teacher_acts+=r[2];teacher_counts[cat]+=1
        if len(teacher_x)%10==0:print('EXPERT',len(teacher_x),'verified simulated wins',teacher_counts,'orb activations',teacher_acts,flush=True)
    tx=torch.from_numpy(np.concatenate(teacher_x)) if teacher_x else None;ty=torch.from_numpy(np.concatenate(teacher_y)) if teacher_y else None
    if tx is not None:
        print('TEACHER DATA',len(ty),teacher_counts,'orb activations',teacher_acts,flush=True)
        for ep in range(8):
            if time.monotonic()>=deadline:break
            for ids in torch.randperm(len(ty)).split(256):
                loss=F.cross_entropy(m(tx[ids]),ty[ids],weight=torch.tensor([1.,min(5.,max(1.,float((ty==0).sum())/max(1,int((ty==1).sum()))))]));opt.zero_grad();loss.backward();opt.step()
            if ep in (3,7):
                v=validate(m,val,a.seed+3);print('TEACHER VAL',ep+1,json.dumps(v),flush=True)
                if improves(v):best=v;beststep=-(ep+1);save(a.save,m);print('NEW BEST TEACHER',ep+1,flush=True)
        m.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True)['model']);opt=torch.optim.AdamW(m.parameters(),lr=.00015)
        target.load_state_dict(m.state_dict())
    
    # Bounded replay; sampling of failure families adaptive to held-out TRAIN rollout results, not test.
    prob=np.ones(5)/5;trainwin=np.ones(5);traincount=np.ones(5)*2
    def fresh(n):return [course(rng,FAMILIES[int(rng.choice(5,p=prob))]) for _ in range(n)]
    e=Batch(fresh(a.envs),rng,True);x=e.obs();buf=np.empty((a.capacity,280),np.float32);nxt=np.empty_like(buf);actions=np.empty(a.capacity,np.int64);rewards=np.empty(a.capacity,np.float32);dones=np.empty(a.capacity,bool);pos=0;size=0;total=0;episodes=0;pending=collections.deque();gamma=.995;nstep=8;next_allowed=np.empty(a.capacity,bool)
    try:
        for it in range(1,a.steps+1):
            if time.monotonic()>=deadline:break
            frac=min(1.,(time.monotonic()-(deadline-60*a.minutes))/(60*a.minutes));eps=max(.05,.8*(1-frac*1.35))
            with torch.no_grad():act=m(torch.from_numpy(x)).argmax(1).numpy()
            mask=rng.random(a.envs)<eps;act[mask]=rng.integers(0,2,mask.sum());guided=(rng.random(a.envs)<max(.02,.35*(1-frac)));act[guided]=e.heuristic()[guided];act=np.where(e.allowed(),act,0)
            rew,done=e.step(act);xx=e.obs();pending.append((x,act.copy(),rew.copy(),done.copy(),xx,e.allowed().copy()));total+=a.envs*CADENCE
            if len(pending)>=nstep:
                ix=(pos+np.arange(a.envs))%a.capacity;first=pending[0];last=pending[-1];acc=np.zeros(a.envs,np.float32);alive=np.ones(a.envs,bool)
                for t,z in enumerate(pending):acc+=gamma**t*z[2]*alive;alive&=~z[3]
                buf[ix]=first[0];actions[ix]=first[1];rewards[ix]=acc;dones[ix]=~alive;nxt[ix]=last[4];next_allowed[ix]=last[5];pos=(pos+a.envs)%a.capacity;size=min(a.capacity,size+a.envs);pending.popleft()
            ids=np.flatnonzero(done)
            for i in ids:
                c=FAMILIES.index(e.cat[i]);traincount[c]+=1;trainwin[c]+=int(e.won[i]);episodes+=1
            if len(ids):e.install(ids,fresh(len(ids)))
            x=e.obs()
            if size>=1024:
                j=rng.integers(size,size=256);z=torch.from_numpy(buf[j]);zz=torch.from_numpy(nxt[j]);aa=torch.from_numpy(actions[j]);rr=torch.from_numpy(rewards[j]);dd=torch.from_numpy(dones[j])
                with torch.no_grad():
                    aa2=m(zz).argmax(1);aa2[~torch.from_numpy(next_allowed[j])]=0;y=rr+gamma**nstep*(~dd)*target(zz).gather(1,aa2[:,None]).squeeze(1)
                loss=F.smooth_l1_loss(m(z).gather(1,aa[:,None]).squeeze(1),y)
                if tx is not None:
                    jj=rng.integers(len(ty),size=128);loss+=.15*F.cross_entropy(m(tx[jj]),ty[jj],weight=torch.tensor([1.,2.]))
                opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),5);opt.step()
            if it%200==0:target.load_state_dict(m.state_dict());w=1.15-trainwin/traincount;prob=.5/5+.5*w/w.sum()
            if it%500==0 or it==a.steps:
                v=validate(m,val,a.seed+3);history.append(dict(iteration=it,steps=total,episodes=episodes,val=v));print('VAL',it,'steps',total,'episodes',episodes,json.dumps(v),flush=True)
                if improves(v):best=v;beststep=it;save(a.save,m);print('NEW BEST',it,flush=True)
                elif len(history)>=5 and it-max(0,beststep)>=2500 and it%2500==0:
                    m.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True)['model']);target.load_state_dict(m.state_dict());opt=torch.optim.AdamW(m.parameters(),lr=.00010);print('ROLLBACK to best',beststep,flush=True)
                js(a.save.with_suffix('.json'),dict(status='RUNNING',best_iteration=beststep,baseline_validation=initial,validation=best,history=history,teacher_counts=teacher_counts,teacher_orb_activations=teacher_acts,physics='approximate; not calibrated for inversion/orbs'))
    except KeyboardInterrupt:print('Interrupted: retaining best validation checkpoint',flush=True)
    from mechanics_v4 import load_mechanics
    res=dict(baseline=validate(initial_model,test,a.seed+4),selected=validate(load_mechanics(a.save),test,a.seed+4));js(a.save.with_suffix('.json'),dict(status='DONE',best_iteration=beststep,steps=total,episodes=episodes,baseline_validation=initial,validation=best,test=res,history=history,teacher_counts=teacher_counts,teacher_orb_activations=teacher_acts,physics='approximate; not calibrated for inversion/orbs'));print('TEST',json.dumps(res),flush=True)
if __name__=='__main__':main()
