"""Adaptive real-game learning for private/local GD copies. Beam of interventions is search memory, not the policy. No Geode patch or practice checkpoint manipulation."""
import argparse,ast,collections,copy,csv,hashlib,json,math,os,random,time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from gd_session import StrictSession,ProtocolError
from gd_bridge import encode_observation
from train_rl import ActorCritic
from ship_calibrated import load_ship,profile,features,FEATURES
from cube_local_guard import guarded_action
from train_cube_timing import freeze,replay,collect,evaluate
from mechanics_v4 import load_mechanics,relevant,orb_near,reflected,CADENCE

DX=1.29825

def atomic_json(p,d):
    t=p.with_name(p.name+'.tmp');t.write_text(json.dumps(d,indent=2),encoding='utf8');os.replace(t,p)
def atomic_torch(p,d):
    t=p.with_name(p.name+'.tmp');torch.save(d,t);os.replace(t,p)
def atomic_npz(p,d):
    t=p.with_name(p.name+'.tmp')
    with t.open('wb') as f:np.savez_compressed(f,**d)
    os.replace(t,p)
def cube_load(p):
    m=ActorCritic();m.load_state_dict(torch.load(p,map_location='cpu',weights_only=True));return m.eval()
def save_bundle(prefix,b):
    atomic_torch(prefix.with_suffix('.pt'),b['cube'].state_dict())
    atomic_torch(prefix.with_suffix('.ship.pt'),dict(format='calibrated_ship_v2',model=b['ship'].state_dict()))
    if b['mech'] is not None:atomic_torch(prefix.with_suffix('.mechanics.pt'),dict(format='mechanics_v4',model=b['mech'].state_dict()))
def load_bundle(c,s,m=None):return dict(cube=cube_load(c),ship=load_ship(s),mech=load_mechanics(m) if m else None)
def supported(s):return s['mode'] in ('cubo','nave') and not s.get('mini') and not s.get('dual') and abs(float(s['speed'])-.9)<.025

def legacy_event(e):
    if isinstance(e,dict):
        # V4 saved actual trigger position, not the original target. Lock that
        # observed trigger when importing it; new records never rewrite x.
        out=dict(e)
        if 'source_x' in out and not out.get('fixed_anchor'):
            out.pop('source_x',None);out['fixed_anchor']=True
        return out
    return dict(x=float(e[0]),a=int(e[1]),width=float(e[2]),mode='cubo',ground=True,legacy=True,fixed_anchor=True)
def eventkey(e):return (round(e['x']/3),int(e['a']),round(e['width']/DX),e.get('mode',''),e.get('ground',None))
def schedulekey(root,es):return (root,tuple(eventkey(e) for e in sorted(es,key=lambda e:e['x'])))
def signature(root,es):return hashlib.sha256(repr(schedulekey(root,es)).encode()).hexdigest()[:24]
def merge(es,edits):
    # Keep useful earlier and later interventions. Replace only overlapping events.
    out=[dict(e) for e in es]
    for n in edits:
        out=[e for e in out if e['x']+e['width']+2<n['x'] or n['x']+n['width']+2<e['x']];out.append(dict(n))
    return sorted(out,key=lambda e:e['x'])

def proposal(s,b,args,guard,cache,i):
    mode=s['mode'];ground=bool(s['on_ground']);obs=np.asarray(encode_observation(s),np.float32)
    if mode=='cubo':
        special=relevant(s)
        if special and b['mech'] is not None:
            if not ground and not orb_near(s):
                cache['special']=False;return 0,'mech',obs,obs
            if cache.get('special_at',-100)+CADENCE<=i or not cache.get('special',False) or cache.get('gravity')!=s.get('upside_down'):
                cache.update(special_at=i,special=True,gravity=s.get('upside_down'),special_act=int(b['mech'](torch.from_numpy(obs)[None]).argmax(1).item()))
            return cache['special_act'],'mech',obs,obs
        cache['special']=False
        if not ground:return 0,'mech' if special else 'air',obs,obs
        rs=reflected(s,args.ship_floor,args.ship_ceiling);q=np.asarray(encode_observation(rs),np.float32)
        act=int(b['cube'](torch.from_numpy(q)[None])[0].argmax(1).item())
        if guard and not s.get('upside_down') and (not special or b['mech'] is None):act,_=guarded_action(s,act)
        return act,'mech' if special else 'cube',obs,q
    cache['special']=False
    rs=reflected(s,args.ship_floor,args.ship_ceiling);y,v=float(rs['y']),float(rs['vy']);lo,hi=profile(y,rs.get('objects',[]),args.ship_floor,args.ship_ceiling);q=features(y,v,rs['prev_hold'],lo,hi,args.ship_floor,args.ship_ceiling)
    a=int(v<float(b['ship'](torch.from_numpy(q)[None]).item())*8.)
    return a,'ship',obs,q

def rollout(sess,b,args,deadline,es=(),guard=True,edits=(),handoff=None):
    s=sess.reset();length=float(s['level_length']);rows=[];applied=[];missed=0;active=None;cursor=0;outcome='LIMIT';cache={};changed=0;tail=collections.deque(maxlen=160);mode_counts=collections.Counter();es=sorted([legacy_event(e) for e in es],key=lambda e:e['x']);newkeys={eventkey(e) for e in edits};new_changes=[];mechanic_events=[];switched=False
    with torch.inference_mode():
        for i in range(args.max_steps):
            if time.monotonic()>=deadline:outcome='TIME';break
            if not supported(s):outcome='UNSUPPORTED';break
            x=float(s['x'])
            if handoff is not None and x>=handoff[0] and not switched:
                b=handoff[1];cache={};active=None;cursor=len(es);switched=True
            act,kind,obs,feat=proposal(s,b,args,guard,cache,i);base=act
            if active and (x>=active[1] or s['mode']!=active[0].get('mode',s['mode'])):active=None
            while cursor<len(es):
                ev=es[cursor];ex=ev['x'];eg=ev.get('ground');em=ev.get('mode',s['mode'])
                if x>ex+(8 if ev.get('legacy') else 12):missed+=1;cursor+=1;continue
                if x<ex-.05:break
                if s['mode']!=em or (eg is not None and bool(s['on_ground'])!=eg):break
                cursor+=1;active=(ev,x+max(DX,ev['width']));applied.append(dict(ev,fixed_anchor=True,actual_x=x));break
            override=False
            if active:
                ev,_=active;act=ev['a'];override=True
                # Legacy one-shot jumps, legacy releases only affect grounded cube.
                if ev.get('legacy'):
                    if not s['on_ground']:act=base
                    if ev['a']==1:active=None
                if act!=base and eventkey(ev) in newkeys:
                    changed+=1;new_changes.append((i,obs.copy(),int(act),ev['width'],kind))
            mode_counts[s['mode']]+=1
            # Keep observation, local state and executed action. Raw absolute coordinates only in search data.
            rows.append(dict(x=x,y=float(s['y']),v=float(s['vy']),ground=bool(s['on_ground']),inv=bool(s.get('upside_down')),prev=bool(s['prev_hold']),mode=s['mode'],kind=kind,obs=obs,feat=feat,a=int(act),base=int(base),override=override,orb=orb_near(s),near=any(int(o[4]) in (1,2,4,5,6) and -25<=o[0]<=150 and abs(o[1])<=105 for o in s.get('objects',[]))))
            n=sess.step(act);tail.append(dict(state=s,action=int(act),next=n))
            if s.get('upside_down')!=n.get('upside_down') or (orb_near(s) and abs(float(n['vy'])-float(s['vy']))>1.5):
                mechanic_events.append(dict(state=s,action=int(act),next=n))
            s=n
            if s['dead'] or s['won']:
                outcome='DEAD' if s['dead'] else 'WIN' if float(s['percent'])>=99 else 'INVALID_WIN';break
    return dict(rows=rows,x=float(s['x']),pct=float(s['percent']),length=length,outcome=outcome,schedule=applied,missed=missed,changed=changed,new_changes=new_changes,terminal=s,tail=list(tail),mode_counts=dict(mode_counts),mechanic_events=mechanic_events,switched=switched,edit_applied=sum(eventkey(e) in newkeys for e in applied),pending=len(es)-cursor,edit_targets=[float(e['x']) for e in edits])

def valid(r):return r['outcome'] in ('DEAD','WIN','LIMIT')
def region(r):
    s=r['terminal'];return (round(r['x']/6),s['mode'],round(float(s['y'])/5),round(float(s['vy'])/1.5),bool(s.get('upside_down')),bool(s.get('prev_hold')))
def options(r,span,rng,wide=False):
    rows=r['rows'];start=max(0,len(rows)-span);idx=[]
    for i in range(start,len(rows)):
        z=rows[i];switch=i==0 or rows[i-1]['a']!=z['a'];use=z['mode']=='nave' or z['ground'] or z['orb'] or z['kind']=='mech' or (wide and z['near'])
        if use and (switch or i% (5 if z['orb'] or z['mode']=='nave' else 9)==0):idx.append(i)
    # Explore most recent decisions, but sample earlier states too. No single last jump monopoly.
    recent=idx[-55:];older=idx[:-55];rng.shuffle(older);ids=list(dict.fromkeys(recent+older[:35]));rng.shuffle(ids)
    candidates=[]
    for i in ids:
        z=rows[i];a=1-z['a'];
        durations=(1,3,8,18,36,64) if z['mode']=='nave' else ((1,2,4,9,18) if z['orb'] or z['kind']=='mech' else (1,4,12,25,45))
        for n in durations:
            if z['mode']=='cubo' and not z['ground'] and not z['orb'] and not wide and n<8:continue
            ev=dict(x=z['x'],a=a,width=DX*n,mode=z['mode'],ground=None,fixed_anchor=True)
            candidates.append((ev,z))
    return candidates

class Memory:
    """Contextual outcome model: local-state nearest neighbors + exploration bonus. Negative results are retained."""
    def __init__(self,paths=()):
        self.rows=[];self.count=collections.Counter();self.legacy=collections.Counter();self.legacy_site=collections.Counter();self.tested=set()
        for p in paths:
            with p.open(encoding='utf-8-sig') as f:
                for l in f:
                    try:d=json.loads(l);self.add(d)
                    except (ValueError,KeyError,TypeError):continue
    def import_legacy(self,path):
        # Prior V3 results contain no local observations. Use only as a soft search
        # penalty, never as supervised labels or evidence about the new policy.
        with path.open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                if r.get('kind')!='EXPLORE' or not r.get('target_x'):continue
                try:
                    _,act,duration=ast.literal_eval(r['branch']);x=float(r['target_x'])
                    self.legacy[(round(x/3),int(act),int(duration))]+=1;self.legacy_site[(round(x/15),int(act))]+=1
                except (ValueError,TypeError,SyntaxError):continue
    def add(self,d):
        if d.get('signature'):self.tested.add(d['signature'])
        if d.get('applied') and len(d.get('obs',[]))==280:
            self.rows.append(d);self.rows=self.rows[-6000:]
        if 'key' in d and d.get('count_attempt',True):self.count[d['key']]+=1
    def rank(self,z,ev):
        # Compare local state and action duration, not x or level id.
        if not self.rows:return 0.,0
        sample=self.rows[-2500:];inds=[i for i,d in enumerate(sample) if d['a']==ev['a'] and d.get('mode')==z['mode']]
        if not inds:return 0.,0
        a=np.asarray([sample[i]['obs'] for i in inds],np.float32);v=z['obs'];dist=np.mean((a-v)**2,axis=1)+.008*np.asarray([abs(math.log((sample[i]['width']+1)/(ev['width']+1))) for i in inds]);j=np.argsort(dist)[:8];near=j[dist[j]<.022]
        if not len(near):return 0.,0
        weights=1/(dist[near]+.001);reward=np.asarray([sample[inds[i]]['reward'] for i in near]);return float(np.dot(weights,reward)/weights.sum()),len(near)
    def index(self):
        # Cache numerical matrix per scheduling iteration; prevents quadratic Python array construction.
        a=self.rows[-700:];self.matrix=np.asarray([d['obs'] for d in a],np.float32).reshape(-1,280);self.aa=np.asarray([d['a'] for d in a]);self.mode=np.asarray([d['mode'] for d in a]);self.width=np.asarray([d['width'] for d in a]);self.reward=np.asarray([d['reward'] for d in a])
    def fast_rank(self,z,ev):
        ix=np.flatnonzero((self.aa==ev['a'])&(self.mode==z['mode']))
        if not len(ix):return 0.,0
        d=((self.matrix[ix]-z['obs'])**2).mean(1)+.008*np.abs(np.log((self.width[ix]+1)/(ev['width']+1)));j=np.argsort(d)[:8];j=j[d[j]<.022]
        if not len(j):return 0.,0
        w=1/(d[j]+.001);return float(np.dot(w,self.reward[ix[j]])/w.sum()),len(j)

def choose(beam,span,stale,tested,mem,rng):
    mem.index();choices=[];best=max(r['x'] for r in beam);width=min(2400,span*(1+stale//12));wide=stale>=10
    for r in beam:
        if r['outcome']=='WIN' or (stale<16 and r['x']<best-400):continue
        opts=options(r,width,rng,wide);rng.shuffle(opts)
        # Prevent one parent or x-region from consuming every experiment.
        for ev,z in opts[:150]:
            edits=[ev];es=merge(r['schedule'],edits);key=signature(r['root'],es)
            if key in tested:continue
            val,n=mem.fast_rank(z,ev);poskey=f"{round(r['length'])}:{round(ev['x']/15)}:{ev['mode']}:{ev['a']}";nov=mem.count[poskey]
            if nov>=12:continue
            proximity=1-min(1.,(r['x']-ev['x'])/max(100.,DX*width));old_count=mem.legacy[(round(ev['x']/3),ev['a'],round(ev['width']/DX))];score=.55*val+.35/math.sqrt(1+n)+.28*proximity-.18*math.log1p(nov)-.18*math.log1p(old_count)-.12*math.log1p(mem.legacy_site[(round(ev['x']/15),ev['a'])])+.30*(r['x']/max(best,1))+rng.random()*.32
            choices.append((score,r,edits,es,key,poskey,z))
            if stale>=6 and rng.random()<.25:
                # Joint mutation: change an earlier/later independent action in same local segment.
                partner=[(e,t) for e,t in opts if 10<abs(e['x']-ev['x'])<180 and (e['x']+e['width']+2<ev['x'] or ev['x']+ev['width']+2<e['x'])]
                if partner:
                    e2,_=rng.choice(partner);ed2=[ev,e2];es2=merge(r['schedule'],ed2);k2=signature(r['root'],es2)
                    if k2 not in tested:choices.append((score+.12 if stale>=16 else score-.06,r,ed2,es2,k2,poskey,z))
    return max(choices,key=lambda t:t[0]) if choices else None

def insert_beam(beam,r,width):
    # Distinct prefixes reaching the same terminal state are valuable fallbacks.
    key=signature(r['root'],r['schedule'])
    beam=[z for z in beam if signature(z['root'],z['schedule'])!=key]+[r]
    beam.sort(key=lambda z:z['x'],reverse=True)
    keep=[];counts=collections.Counter()
    for z in beam:
        group=(z['root'],region(z))
        if counts[group]>=2:continue
        keep.append(z);counts[group]+=1
        if len(keep)>=width:break
    return keep

class Bank:
    def __init__(self,paths=()):
        self.b={};self.recent=[];self.revision=0
        for p in paths:
            with np.load(p,allow_pickle=False) as d:
                for x,y,w in zip(d['x'],d['y'],d['w']):
                    k='mech' if p.name.endswith('.mechanics.npz') else 'ship' if p.name.endswith('.ship.npz') else 'cube'
                    if x.shape==((FEATURES,) if k=='ship' else (280,)) and np.isfinite(x).all() and int(y) in (0,1):self.put(k,x,int(y),float(w),False)
    def put(self,k,x,a,w,recent=True):
        key=(k,np.round(x,4).tobytes());v=(k,x.copy().astype(np.float32),int(a),float(w))
        if key in self.b and self.b[key][2]!=a and self.b[key][3]>w:return
        self.b[key]=v
        if recent:self.revision+=1
        if recent:self.recent.append(v);self.recent=self.recent[-12000:]
        if len(self.b)>50000:self.b.pop(next(iter(self.b)))
    def learn(self,r,start=0,full=False):
        if not valid(r):return 0
        cut=r['x']-(0 if r['outcome']=='WIN' else 150);n=0
        for i,z in enumerate(r['rows']):
            if i<start or z['x']>cut:continue
            k=z['kind']
            if k=='air':continue
            if k=='cube' and not z['ground']:continue
            if k=='mech' and not(z['ground'] or z['orb'] or z['override']):continue
            if k=='ship' and not(z['override'] or i%4==0):continue
            if not z['a'] and not z['override'] and i%5 and k=='cube':continue
            # For mechanics cadence is sampled; an isolated sub-cadence intervention is evidence, not a proven teacher label.
            if k=='mech' and i%CADENCE and not z['orb']:continue
            weight=4. if z['override'] and z['a']!=z['base'] else 1.
            self.put(k,z['feat'] if k!='mech' else z['obs'],z['a'],weight);n+=1
        return n
    def save(self,p):
        for k,suffix in [('cube','.npz'),('mech','.mechanics.npz'),('ship','.ship.npz')]:
            v=[z for z in self.b.values() if z[0]==k]
            if v:atomic_npz(p.with_suffix(suffix),dict(x=np.stack([z[1] for z in v]),y=np.asarray([z[2] for z in v]),w=np.asarray([z[3] for z in v],np.float32)))
    def train(self,model,rx,ry,epochs,ng,lr):
        b=copy.deepcopy(model);allv=list(self.b.values());recent=self.recent
        for k,mkey in [('cube','cube'),('mech','mech'),('ship','ship')]:
            v=[z for z in allv if z[0]==k];r=[z for z in recent if z[0]==k];m=b[mkey]
            if m is None or len(v)<24 or not r:continue
            if k in ('mech','ship') and min(sum(z[2]==j for z in v) for j in (0,1))<8:
                print('SKIP_IMBALANCED_BANK',k,len(v),flush=True);continue
            anchor=copy.deepcopy(model[mkey]).eval().requires_grad_(False);opt=torch.optim.AdamW(m.parameters(),lr=lr);m.train()
            def batch(pool,n):
                weights=np.asarray([min(8.,max(.1,t[3]))*(2 if t[2] else 1) for t in pool],dtype=float);weights/=weights.sum();z=[pool[i] for i in ng.choice(len(pool),size=n,p=weights)];return torch.from_numpy(np.stack([t[1] for t in z])),torch.tensor([t[2] for t in z]),torch.tensor([t[3] for t in z],dtype=torch.float32)
            for _ in range(epochs*16):
                x,y,w=batch(r,96);x2,y2,w2=batch(v,96);x=torch.cat([x,x2]);y=torch.cat([y,y2]);w=torch.cat([w,w2]);w=w/w.mean()
                if k=='cube':
                    logits=m(x)[0];loss=(F.cross_entropy(logits,y,reduction='none')*w).mean();ids=ng.integers(len(ry),size=256);q=rx[ids];l=m(q)[0]
                    with torch.no_grad():prior=anchor(q)[0].softmax(1)
                    loss+=.65*F.cross_entropy(l,ry[ids])+.3*F.kl_div(l.log_softmax(1),prior,reduction='batchmean')
                elif k=='mech':
                    logits=m(x);loss=(F.cross_entropy(logits,y,reduction='none')*w).mean();loss+=.35*F.mse_loss(logits,anchor(x).detach())
                else:
                    pred=m(x).squeeze(1)*8;v0=x[:,1]*8;logit=(pred-v0)*2;loss=(F.binary_cross_entropy_with_logits(logit,y.float(),reduction='none')*w).mean();loss+=.5*F.mse_loss(m(x),anchor(x).detach())
                opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.);opt.step()
            m.eval()
        return b

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cube','ship','metadata','save'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--resume-checks',type=int,default=2);p.add_argument('--mechanics',type=Path);p.add_argument('--initial-mechanics',type=Path);p.add_argument('--no-local',action='store_true');p.add_argument('--resume-plan',type=Path);p.add_argument('--legacy-csv',type=Path);p.add_argument('--experience',type=Path,nargs='*',default=[]);p.add_argument('--memory',type=Path,nargs='*',default=[])
    for k,v in [('attempts',180),('max-steps',24000),('span',650),('beam',4),('stall',50),('replay',16),('holdout',8),('epochs',4),('threads',6),('seed',81924),('port',5555),('train-every',8)]:p.add_argument('--'+k,type=int,default=v)
    p.add_argument('--minutes',type=float,default=90);p.add_argument('--ship-floor',type=float,default=105);p.add_argument('--ship-ceiling',type=float,default=365);a=p.parse_args()
    if a.attempts<3 or min(a.attempts,a.max_steps,a.span,a.beam,a.stall,a.replay,a.holdout,a.epochs,a.threads,a.train_every,a.minutes)<=0:p.error('positive budgets required')
    if list(a.save.parent.glob(a.save.stem+'.*')):p.error('Output exists')
    a.save.parent.mkdir(parents=True,exist_ok=True);torch.set_num_threads(1);torch.manual_seed(a.seed);rng=random.Random(a.seed);ng=np.random.default_rng(a.seed);deadline=time.monotonic()+a.minutes*60
    model=load_bundle(a.cube,a.ship,a.initial_mechanics);experimental=load_mechanics(a.mechanics) if a.mechanics else None;save_bundle(a.save,model);bank=Bank(a.experience);memory=Memory(a.memory)
    if a.legacy_csv:memory.import_legacy(a.legacy_csv);print('LEGACY SEARCH HISTORY',sum(memory.legacy.values()),'attempts; soft penalty only',flush=True)
    bank.save(a.save)
    report=dict(status='INITIALIZING',promotions=0,attempts=[],search_best=0,source=str(a.cube),ship=str(a.ship),mechanics=str(a.mechanics));rp=a.save.with_suffix('.json');atomic_json(rp,report)
    print('Preparing procedural rehearsal + independent validation',flush=True);meta=json.loads(a.metadata.read_text(encoding='utf-8-sig'));rx,ry=collect(replay([freeze(z) for z in meta['train']],a.replay,a.seed),a.seed+1);hold=replay([freeze(z) for z in meta['val']],a.holdout,a.seed+2)
    def val(b):
        d=evaluate(b['cube'],{'old':hold},a.seed+3)['old'];return sum(x['wins'] for x in d.values()),sum(x['mean_pct']*x['n'] for x in d.values())/sum(x['n'] for x in d.values())
    oldval=val(model);print('REHEARSAL VAL',oldval,flush=True);number=0;roots={};beam=[];tested=set(memory.tested);stale=0;since_train=0;last_labels=0;global_best=None;zero_by_parent=collections.Counter();unreachable=collections.Counter();blocked=set();historical=None
    def root(b):
        hasher=hashlib.sha256()
        for part in ('cube','ship','mech'):
            if b[part] is not None:
                for t in b[part].state_dict().values():hasher.update(t.detach().cpu().numpy().tobytes())
            else:hasher.update(b'none')
        name='r'+hasher.hexdigest()[:14]
        if name in roots:return name
        roots[name]=copy.deepcopy(b);c=a.save.with_name(a.save.stem+'.'+name+'.pt');s=a.save.with_name(a.save.stem+'.'+name+'.ship.pt');m=a.save.with_name(a.save.stem+'.'+name+'.mechanics.pt')
        atomic_torch(c,b['cube'].state_dict());atomic_torch(s,dict(format='calibrated_ship_v2',model=b['ship'].state_dict()))
        if b['mech'] is not None:atomic_torch(m,dict(format='mechanics_v4',model=b['mech'].state_dict()))
        return name
    def save_search():
        if not beam:return
        g=global_best or beam[0];rr=g['root'];rpath=a.save.stem+'.'+rr
        atomic_json(a.save.with_suffix('.frontier.json'),dict(length=g['length'],x=g['x'],outcome=g['outcome'],schedule=g['schedule'],search_model=rpath+'.pt',search_ship=rpath+'.ship.pt',search_mechanics=rpath+'.mechanics.pt' if roots[rr]['mech'] is not None else None))
        atomic_json(a.save.with_suffix('.beam.json'),dict(beam=[dict(x=r['x'],length=r['length'],outcome=r['outcome'],root=r['root'],schedule=r['schedule']) for r in beam],tested=sorted(tested)))
        atomic_json(a.save.with_suffix('.terminal.json'),dict(outcome=g['outcome'],state=g['terminal'],tail=g['tail']))
        if g['outcome']=='WIN':
            data=[z for z in g['rows'] if z['kind']=='cube' and z['ground']]
            if data:atomic_npz(a.save.with_suffix('.winning.npz'),dict(x=np.stack([z['feat'] for z in data]),y=np.asarray([z['a'] for z in data]),w=np.asarray([4. if z['override'] else 1. for z in data])))
    def record(kind,r,rootid=None):
        nonlocal number
        number+=1;row=dict(attempt=number,kind=kind,outcome=r['outcome'],x=r['x'],percent=r['pct'],steps=len(r['rows']),changed=r['changed'],missed=r['missed'],labels=len(bank.b),mode=r['terminal']['mode'],gravity=r['terminal'].get('upside_down'),root=rootid,edit_applied=r['edit_applied'],pending=r['pending'],targets=';'.join(str(round(x,2)) for x in r['edit_targets']));w.writerow(row);f.flush();report['attempts'].append(row);atomic_json(rp,report)
        with a.save.with_suffix('.deaths.jsonl').open('a',encoding='utf8') as ff:
            ff.write(json.dumps(dict(attempt=number,kind=kind,outcome=r['outcome'],state=r['terminal'],tail=r['tail'][-40:],schedule=r['schedule'],targets=r['edit_targets'],applied=r['edit_applied'],pending=r['pending']),separators=(',',':'))+'\n')
        if r['mechanic_events']:
            with a.save.with_suffix('.mechanic_events.jsonl').open('a',encoding='utf8') as ff:
                for ev in r['mechanic_events']:ff.write(json.dumps(dict(attempt=number,**ev),separators=(',',':'))+'\n')
        print(f"{number:03d} {kind} {r['outcome']} {r['pct']:.2f}% x={r['x']:.2f} mode={row['mode']} inverted={row['gravity']} changed={r['changed']} missed={r['missed']} labels={len(bank.b)} applied={r['edit_applied']} pending={r['pending']} targets={row['targets']}",flush=True)
    with a.save.with_suffix('.csv').open('x',newline='',encoding='utf8') as f, a.save.with_suffix('.memory.jsonl').open('x',encoding='utf8') as mf:
        for mp in a.memory:
            with mp.open(encoding='utf-8-sig') as oldmem:
                for line in oldmem:
                    try: json.loads(line)
                    except ValueError: continue
                    mf.write(line.rstrip('\r\n')+'\n')
        mf.flush()
        w=csv.DictWriter(f,fieldnames='attempt kind outcome x percent steps changed missed labels mode gravity root edit_applied pending targets'.split());w.writeheader()
        try:
            with StrictSession(port=a.port,timeout=10) as sess:
                def run(b,es=(),guard=True,edits=(),handoff=None):return rollout(sess,b,a,deadline,es,guard,edits,handoff)
                rid=root(model);h=run(model);record('BASE_HYBRID',h,rid);q=run(model,guard=False);record('BASE_NEURAL',q,rid)
                if not valid(h) or not valid(q):
                    atomic_json(a.save.with_suffix('.terminal.json'),dict(hybrid=h['terminal'],neural=q['terminal'],tail=h['tail']));raise RuntimeError('Baseline unsupported or incomplete; inspect terminal')
                h['root']=rid;beam=[h];global_best=h;length=h['length'];report.update(status='RUNNING',baseline_hybrid=h['x'],baseline_neural=q['x']);baseh=h['x'];baseq=q['x'];bank.learn(h);bank.save(a.save)
                if a.resume_plan and time.monotonic()<deadline:
                    plan=json.loads(a.resume_plan.read_text(encoding='utf-8-sig'))
                    if abs(float(plan['length'])-length)>.01:raise RuntimeError('Resume plan length mismatch; only resume on exact same local level')
                    pm=load_bundle(a.resume_plan.parent/plan['search_model'],a.resume_plan.parent/plan['search_ship'] if plan.get('search_ship') else a.ship,a.resume_plan.parent/plan['search_mechanics'] if plan.get('search_mechanics') else None) if plan.get('search_model') else model
                    rr=root(pm);historical=float(plan['x']);report['previous_record']=historical
                    recovered=[]
                    for _ in range(max(1,a.resume_checks)):
                        if number>=a.attempts or time.monotonic()>=deadline:break
                        r=run(pm,[legacy_event(e) for e in plan['schedule']]);r['root']=rr;record('RESUME_PLAN',r,rr)
                        if valid(r):
                            recovered.append(r)
                            if r['x']>=historical-30:
                                print('PREFIX_RECOVERED',r['x'],flush=True);break
                    if recovered:
                        r=max(recovered,key=lambda z:z['x']);beam=insert_beam(beam,r,a.beam);global_best=max([global_best,r],key=lambda z:z['x']);bank.learn(r);bank.save(a.save)
                    if not recovered or max(r['x'] for r in recovered)<historical-100:
                        print('RESUME_DRIFT: historical frontier not reproduced; old file untouched',flush=True)
                    report['recovered_record']=max((r['x'] for r in recovered),default=0.)
                    if a.resume_plan.name.endswith('.frontier.json'):
                        oldstem=a.resume_plan.name[:-len('.frontier.json')];bp=a.resume_plan.with_name(oldstem+'.beam.json')
                        if bp.exists():
                            saved=json.loads(bp.read_text(encoding='utf8'));tested.update(saved.get('tested',[]))
                            for row in saved.get('beam',[])[:a.beam]:
                                if time.monotonic()>=deadline or number>=a.attempts:break
                                if row.get('schedule')==plan.get('schedule'):continue
                                pref=a.resume_plan.parent/(oldstem+'.'+row['root']);cp=Path(str(pref)+'.pt');sp=Path(str(pref)+'.ship.pt');mp=Path(str(pref)+'.mechanics.pt')
                                if not cp.exists() or not sp.exists():continue
                                rb=load_bundle(cp,sp,mp if mp.exists() else None);rr=root(rb);br=run(rb,row['schedule']);br['root']=rr;record('RESUME_BEAM',br,rr)
                                if valid(br):beam=insert_beam(beam,br,a.beam);global_best=max([global_best,br],key=lambda z:z['x'])
                if experimental is not None and a.initial_mechanics is None and time.monotonic()<deadline and number+2<a.attempts:
                    # Test the simulator specialist without risking the already verified baseline.
                    em=copy.deepcopy(model);em['mech']=experimental;er=root(em);eh=run(em);record('SPECIALIST_HYBRID',eh,er);eq=run(em,guard=False);record('SPECIALIST_NEURAL',eq,er);eh['root']=er
                    if valid(eh):
                        beam=insert_beam(beam,eh,a.beam)
                        if eh['x']>global_best['x']:global_best=eh
                    if valid(eh) and valid(eq) and eh['x']>=baseh-5 and eq['x']>=baseq-5:
                        model=em;baseh=eh['x'];baseq=eq['x'];save_bundle(a.save,model);report['specialist_accepted']=True;print('SPECIALIST_ACCEPTED',flush=True)
                    else:report['specialist_accepted']=False;print('SPECIALIST_EXPERIMENTAL_ONLY',flush=True)
                save_search();last_labels=max(0,bank.revision-1)
                if global_best['outcome']=='WIN':since_train=a.train_every
                while number<a.attempts and time.monotonic()<deadline and stale<a.stall:
                    if global_best['outcome']=='WIN' and since_train==0:break
                    active_beam=[z for z in beam if signature(z['root'],z['schedule']) not in blocked]
                    if not active_beam and global_best['outcome']!='WIN':
                        print('NO_REACHABLE_PREFIX; stopping rather than repeating',flush=True);stale=a.stall;break
                    choice=choose(active_beam,a.span,stale,tested,memory,rng) if global_best['outcome']!='WIN' else None
                    if choice is None and global_best['outcome']!='WIN':
                        stale+=1;print('NO NOVEL BRANCH; widening',stale,flush=True)
                        if stale<a.stall:continue
                        break
                    if choice is not None:
                        _,parent,edits,es,key,poskey,z=choice;tested.add(key);memory.count[poskey]+=1;rid=parent['root'];trial=run(roots[rid],es,True,edits);trial['root']=rid;record('EXPLORE_'+str(len(edits)),trial,rid)
                        if abs(trial['length']-length)>.01:raise RuntimeError('Level changed')
                        if trial['outcome']=='TIME':break
                        if trial['outcome']=='UNSUPPORTED':
                            atomic_json(a.save.with_suffix('.unsupported.json'),dict(state=trial['terminal'],tail=trial['tail']));print('UNSUPPORTED STATE',trial['terminal']['mode'],trial['terminal'].get('speed'),trial['terminal'].get('mini'),flush=True)
                        stale+=1
                        if valid(trial):
                            changed=bool(trial['new_changes']);gain=trial['x']-parent['x']
                            if changed:
                                tested.add(signature(rid,trial['schedule']))
                                since_train+=1
                                for mi,(i,obs,act,width,kind) in enumerate(trial['new_changes'][::max(1,len(trial['new_changes'])//4)]):
                                    rr=float(np.clip(gain/180,-1,1));d=dict(key=poskey,obs=obs.tolist(),a=act,width=width,mode=trial['rows'][i]['mode'],reward=rr,applied=True,count_attempt=False);memory.add(d);d['count_attempt']=mi==0;d['signature']=key;mf.write(json.dumps(d,separators=(',',':'))+'\n')
                                if gain>=8 or trial['outcome']=='WIN':bank.learn(trial,max(0,trial['new_changes'][0][0]-20));bank.save(a.save)
                                if gain>=-120 or trial['outcome']=='WIN':beam=insert_beam(beam,trial,a.beam)
                            else:
                                d=dict(key=poskey,applied=False,reward=-1 if trial['edit_applied'] else 0,reason='no_effect' if trial['edit_applied'] else 'not_reached',signature=key);mf.write(json.dumps(d)+'\n')
                            mf.flush()
                            if trial['x']>global_best['x']+2 or trial['outcome']=='WIN':
                                old=global_best['x'];global_best=trial;beam=insert_beam(beam,trial,a.beam)
                                if trial['x']-old>=12 or trial['outcome']=='WIN':stale=0
                                bank.learn(trial,0,True);bank.save(a.save);print('NEW FRONTIER',old,'->',trial['x'],flush=True)
                            # A trial that never reaches its edit is not evidence about
                            # that action. Check the parent route instead of repeating.
                            parent_key=signature(rid,parent['schedule'])
                            if not changed and not trial['edit_applied'] and trial['edit_targets'] and trial['x']<min(trial['edit_targets'])-12:
                                zero_by_parent[parent_key]+=1
                                if zero_by_parent[parent_key]>=3 and number<a.attempts and time.monotonic()<deadline:
                                    zero_by_parent[parent_key]=0
                                    check=run(roots[rid],parent['schedule']);check['root']=rid;record('RECHECK_PREFIX',check,rid)
                                    if valid(check):
                                        # Remove the unreachable parent from active scheduling;
                                        # the historical best and its frozen root remain on disk.
                                        if check['x']<parent['x']-60:
                                            unreachable[parent_key]+=1;blocked.add(parent_key)
                                            print('PREFIX_DRIFT',parent['x'],'->',check['x'],'; using observed reachable trajectory',flush=True)
                                            beam=[z for z in beam if signature(z['root'],z['schedule'])!=parent_key]
                                            beam=insert_beam(beam,check,a.beam)
                                            if signature(check['root'],check['schedule'])==parent_key:blocked.discard(parent_key)
                                        else:
                                            print('PREFIX_OK; exploring earlier action combinations',flush=True)
                                            stale=max(stale,12)
                                            beam=[z for z in beam if signature(z['root'],z['schedule'])!=parent_key]
                                            beam=insert_beam(beam,check,a.beam)
                                        if check['x']>global_best['x']+2:
                                            global_best=check;stale=0;bank.learn(check,0,True);bank.save(a.save)
                                    else:
                                        print('PREFIX_RECHECK_INCOMPLETE; stopping safely',flush=True);stale=a.stall
                            elif changed or trial['edit_applied']:
                                zero_by_parent[parent_key]=0
                            save_search()
                        report['search_best']=global_best['x'];report['distinct_schedules']=len(tested);report['stale']=stale;atomic_json(rp,report)
                    if (since_train>=a.train_every or global_best['outcome']=='WIN' or stale>=a.stall-1) and number+2<=a.attempts and time.monotonic()<deadline and bank.revision>last_labels:
                        # Try focused and conservative candidates on alternating batches; do not train from scratch.
                        lr=.00025 if (number//a.train_every)%2==0 else .00007;torch.set_num_threads(a.threads)
                        try:
                            seedmodel=copy.deepcopy(model)
                            if seedmodel['mech'] is None and experimental is not None and any(z[0]=='mech' for z in bank.recent):seedmodel['mech']=copy.deepcopy(experimental)
                            cand=bank.train(seedmodel,rx,ry,a.epochs,ng,lr);cv=val(cand)
                        finally:torch.set_num_threads(1)
                        since_train=0;last_labels=bank.revision;print('CANDIDATE REHEARSAL',cv,'vs',oldval,flush=True)
                        if cv[0]<oldval[0]-1 or cv[1]<oldval[1]-6:print('REJECTED_REHEARSAL',flush=True)
                        else:
                            ch=run(cand);record('CANDIDATE_HYBRID',ch);cq=run(cand,guard=False);record('CANDIDATE_NEURAL',cq)
                            promising=valid(ch) and valid(cq) and ch['x']>=baseh-5 and cq['x']>=baseq-5 and (ch['x']>baseh+20 or cq['x']>baseq+20)
                            confirmed=False
                            if promising and number+2<=a.attempts and time.monotonic()<deadline:
                                h2=run(cand);record('CONFIRM_HYBRID',h2);q2=run(cand,guard=False);record('CONFIRM_NEURAL',q2)
                                if valid(h2) and valid(q2):
                                    ch=min([ch,h2],key=lambda z:z['x']);cq=min([cq,q2],key=lambda z:z['x']);confirmed=ch['x']>=baseh-5 and cq['x']>=baseq-5 and (ch['x']>baseh+20 or cq['x']>baseq+20)
                            if confirmed:
                                # New root gets its own weights; old beam paths still use the correct frozen policy.
                                model=cand;baseh=ch['x'];baseq=cq['x'];oldval=cv;save_bundle(a.save,model);report['promotions']+=1;rr=root(model);ch['root']=rr;beam=insert_beam(beam,ch,a.beam)
                                if ch['x']>global_best['x']:global_best=ch;stale=0
                                print('PROMOTED',report['promotions'],flush=True);save_search()
                            else:
                                print('REJECTED_REAL',flush=True)
                                # A later skill can improve even if early mistakes block full-level validation.
                                # Validate a local handoff, not a deployed coordinate-based policy.
                                if not a.no_local and number+2<=a.attempts and time.monotonic()<deadline and global_best['x']>baseh+200:
                                    gr=global_best;gb=roots[gr['root']];cut=max(0.,gr['x']-min(230.,a.span*DX*.45));
                                    for ev in gr['schedule']:
                                        if ev['x']-2<=cut<=ev['x']+ev['width']+4:cut=ev['x']+ev['width']+5
                                    prefix=[e for e in gr['schedule'] if e['x']<cut]
                                    control=run(gb,prefix,True,handoff=(cut,model));record('LOCAL_CONTROL',control,gr['root'])
                                    loc=run(gb,prefix,True,handoff=(cut,cand));record('LOCAL_CANDIDATE',loc,gr['root'])
                                    if valid(control) and valid(loc) and control['switched'] and loc['switched'] and loc['x']>control['x']+30:
                                        lp=a.save.with_name(a.save.stem+'.local');atomic_torch(Path(str(lp)+'.pt'),cand['cube'].state_dict());atomic_torch(Path(str(lp)+'.ship.pt'),dict(format='calibrated_ship_v2',model=cand['ship'].state_dict()))
                                        if cand['mech'] is not None:atomic_torch(Path(str(lp)+'.mechanics.pt'),dict(format='mechanics_v4',model=cand['mech'].state_dict()))
                                        atomic_json(a.save.with_suffix('.local.json'),dict(start=cut,control=control['x'],candidate=loc['x'],note='local handoff; NOT full-level verified'))
                                        bank.learn(loc,next((i for i,z in enumerate(loc['rows']) if z['x']>=cut),len(loc['rows'])));bank.save(a.save);report['local_improvements']=report.get('local_improvements',0)+1;print('LOCAL_LEARNED',control['x'],'->',loc['x'],flush=True)
                    if global_best['outcome']=='WIN':break
                report.update(status='DONE',reason='WIN_FOUND' if global_best['outcome']=='WIN' else 'STALLED' if stale>=a.stall else 'BUDGET',search_best=global_best['x'],selected_hybrid=baseh,selected_neural=baseq,labels=len(bank.b));save_search()
        except (KeyboardInterrupt,RuntimeError,ConnectionError,OSError,ValueError) as e:
            report.update(status='STOPPED',error=str(e));print('STOPPED',e,flush=True)
        finally:
            bank.save(a.save);atomic_json(rp,report);print('SAVED',a.save,'promotions',report['promotions'],'reason',report.get('reason',report.get('error','unknown')),flush=True)
if __name__=='__main__':main()
