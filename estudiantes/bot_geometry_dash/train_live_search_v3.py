"""Local offline GD: branch search on real outcomes, distillation into state-only cube policy.
V3: persistent frontier and complete successful demonstrations; position-triggered exploration with live policy prefix; no exact frame replay. Search interventions are temporary, never the deployed policy. Normal cube + existing ship only.
"""
import argparse,copy,csv,json,math,random,time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from gd_session import StrictSession,ProtocolError
from gd_bridge import encode_observation
from train_rl import ActorCritic
from ship_calibrated import load_ship,profile,features
from cube_local_guard import guarded_action
from train_cube_timing import freeze,replay,collect
from train_endurance import atomic_model,atomic_json

# Each row: (state fingerprint, action, obs if grounded cube, proposal, reason)
def fingerprint(s):
    return (float(s['x']),float(s['y']),float(s['vy']),s['mode'],bool(s['on_ground']),bool(s['prev_hold']))
def same(a,b):
    return abs(a[0]-b[0])<.35 and abs(a[1]-b[1])<.8 and abs(a[2]-b[2])<.35 and a[3:]==b[3:]
def eligible(s):
    return s['mode'] in ('cubo','nave') and not any(s.get(k) for k in ('mini','dual','upside_down')) and abs(float(s['speed'])-.9)<.02

def rollout(sess,model,ship,args,deadline,guard=True,base=None,branch=None,replay_schedule=None):
    # Recompute the policy every frame. Only interventions are replayed, by
    # position, not the entire action trace. Coordinates are search bookkeeping,
    # never part of the observations or deployed policy.
    s=sess.reset();length=float(s['level_length']);rows=[];outcome='LIMIT';changed=0
    if base is not None and abs(length-base['length'])>.01:raise RuntimeError('Level changed during live search')
    schedule=[];target=None;applied=None;missed=0
    if branch is not None:
        target=float(base['rows'][branch[0]][0][0]); width=max(1.29825,branch[2]*1.29825)
        schedule=[e for e in base.get('schedule',[]) if e[0]+e[2]+8<target]
        schedule.append((target,branch[1],width))
    if replay_schedule is not None:
        schedule=[tuple(e) for e in replay_schedule]
    active=None;cursor=0;applied_events=[]
    model.eval()
    with torch.inference_mode():
        for i in range(args.max_steps):
            if time.monotonic()>=deadline:outcome='TIME';break
            if not eligible(s):outcome='UNSUPPORTED';break
            fp=fingerprint(s);x=fp[0];ground=s['mode']=='cubo' and s['on_ground'];obs=np.asarray(encode_observation(s),np.float32) if ground else None
            prop=-1;why='policy'
            if s['mode']=='cubo':
                if not ground:act=0;why='air'
                else:
                    prop=int(model(torch.from_numpy(obs).unsqueeze(0))[0].argmax(1).item());act=prop
                    if guard:act,why=guarded_action(s,act)
            else:
                y,v=float(s['y']),float(s['vy']);lo,hi=profile(y,s.get('objects',[]),args.ship_floor,args.ship_ceiling)
                if not args.ship_floor-20<=y<=args.ship_ceiling+20:outcome='SHIP_BOUNDS';break
                target_v=float(ship(torch.from_numpy(features(y,v,s['prev_hold'],lo,hi,args.ship_floor,args.ship_ceiling)).unsqueeze(0)).item())*8
                act=int(v<target_v)
            if active is not None and (x>=active[2] or s['mode']!='cubo'):active=None
            while cursor<len(schedule):
                ex,ea,ew=schedule[cursor]
                if x>ex+8:
                    missed+=1;cursor+=1;continue
                # Small position tolerance, but still require actual grounded state.
                if x>=ex-1.0 and ground and active is None:
                    cursor+=1;is_new=cursor==len(schedule)
                    applied_events.append((x,ea,ew))
                    active=(ea,is_new,x+ew)
                    if is_new:applied=i
                break
            if active is not None and s['mode']=='cubo':
                ea,is_new,_=active
                if ground:
                    # Jump exactly once; release interventions last their full interval.
                    changed+=int(is_new and ea!=act);act=ea;why='explore' if is_new else 'prior_explore'
                    if ea==1:active=None
                else:act=0
            rows.append((fp,int(act),obs,prop,why));s=sess.step(act)
            if s['dead'] or s['won']:
                outcome='DEAD' if s['dead'] else ('WIN' if float(s['percent'])>=99 else 'INVALID_WIN');break
    return dict(rows=rows,x=float(s['x']),pct=float(s['percent']),length=length,outcome=outcome,changed=changed,applied=applied,target=target,missed=missed,schedule=applied_events)

def branches(run,span,rng):
    rows=run['rows'];end=len(rows);start=max(0,end-span)
    jumps=[i for i in range(start,end) if rows[i][2] is not None and rows[i][1]==1]
    waits=[i for i in range(start,end) if rows[i][2] is not None and rows[i][1]==0]
    out=[]
    # Delay the last few jumps; test earlier jumps in the preceding ground window.
    for i in reversed(jumps[-4:]):
        for n in (6,12,20,32,2,45):out.append((i,0,n))
        for n in (4,8,12,20,30,45,60):
            j=i-n
            if j>=start and rows[j][2] is not None and rows[j][1]==0:out.append((j,1,1))
    if waits:
        # Multiple alternatives over the last grounded intervals, not just the last death frame.
        selected=waits[::max(1,len(waits)//40)]
        rng.shuffle(selected);out.extend((i,1,1) for i in selected)
    return list(dict.fromkeys(out))

def credit(run,branch,bank):
    # A successful branch supplies actions on real relative observations only.
    # No label from final 145 units of a failed trajectory.
    cutoff=run['x']-(0 if run['outcome']=='WIN' else 145)
    added=0
    for i in range(run['applied'],len(run['rows'])):
        fp,act,obs,_,why=run['rows'][i]
        if obs is None or fp[0]>cutoff:continue
        if not act and why!='explore' and i%5:continue
        key=np.round(obs,4).tobytes()
        if key in bank and bank[key][1]!=act:
            continue
        if key not in bank:added+=1
        if len(bank)>=30000 and key not in bank:bank.pop(next(iter(bank)))
        bank[key]=(obs,act,3. if why=='explore' else 1.)
    return added

def save_frontier(path,run,search_model):
    """Persist the actual applied schedule and the exact policy used to generate it."""
    atomic_model(path.with_suffix('.search.pt'),search_model)
    atomic_json(path.with_suffix('.frontier.json'),dict(length=run['length'],x=run['x'],outcome=run['outcome'],schedule=run['schedule'],search_model=path.with_suffix('.search.pt').name))

def save_winning(path,run):
    if run['outcome']!='WIN':return
    data=[(obs,act,3. if prop!=act else 1.) for fp,act,obs,prop,why in run['rows'] if obs is not None]
    if not data:return
    q=path.with_name(path.name+'.tmp')
    with q.open('wb') as f:np.savez_compressed(f,x=np.stack([z[0] for z in data]),y=np.asarray([z[1] for z in data]),w=np.asarray([z[2] for z in data]))
    q.replace(path)

def train_candidate(model,bank,rx,ry,rng,epochs):
    candidate=copy.deepcopy(model).train();anchor=copy.deepcopy(model).eval().requires_grad_(False)
    data=list(bank.values());x=torch.from_numpy(np.stack([z[0] for z in data]));y=torch.tensor([z[1] for z in data]);w=torch.tensor([z[2] for z in data],dtype=torch.float32)
    opt=torch.optim.AdamW(candidate.parameters(),lr=8e-5)
    for _ in range(epochs):
        # Bounded real updates, with procedural rehearsal and KL to current policy.
        for _ in range(12):
            ids=torch.tensor(rng.integers(0,len(y),size=128));ri=torch.tensor(rng.integers(0,len(ry),size=256));r=rx[ri]
            logits=candidate(x[ids])[0];real=(F.cross_entropy(logits,y[ids],reduction='none')*w[ids]).mean();rlog=candidate(r)[0]
            with torch.no_grad():prior=anchor(r)[0].softmax(1)
            loss=real+.5*F.cross_entropy(rlog,ry[ri])+.3*F.kl_div(rlog.log_softmax(1),prior,reduction='batchmean')
            opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(candidate.parameters(),1.);opt.step()
    return candidate.eval()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cube','ship','metadata','save'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--resume-plan',type=Path);p.add_argument('--experience',nargs='*',type=Path,default=[]);p.add_argument('--attempts',type=int,default=60);p.add_argument('--minutes',type=float,default=60);p.add_argument('--max-steps',type=int,default=22000);p.add_argument('--port',type=int,default=5555);p.add_argument('--span',type=int,default=300);p.add_argument('--replay',type=int,default=12);p.add_argument('--threads',type=int,default=4);p.add_argument('--epochs',type=int,default=3);p.add_argument('--seed',type=int,default=71623);p.add_argument('--ship-floor',type=float,default=105);p.add_argument('--ship-ceiling',type=float,default=365);a=p.parse_args()
    if min(a.attempts,a.minutes,a.max_steps,a.span,a.replay,a.epochs,a.threads)<=0:p.error('positive budgets required')
    reportpath=a.save.with_suffix('.json');logpath=a.save.with_suffix('.csv');bankpath=a.save.with_suffix('.npz')
    if any(z.exists() for z in (a.save,reportpath,logpath,bankpath,a.save.with_suffix('.frontier.json'),a.save.with_suffix('.winning.npz'),a.save.with_suffix('.search.pt'))):p.error('Output already exists')
    deadline=time.monotonic()+a.minutes*60;torch.set_num_threads(1);torch.manual_seed(a.seed);rng=random.Random(a.seed);ng=np.random.default_rng(a.seed)
    model=ActorCritic();model.load_state_dict(torch.load(a.cube,map_location='cpu',weights_only=True));model.eval();ship=load_ship(a.ship)
    a.save.parent.mkdir(parents=True,exist_ok=True);atomic_model(a.save,model)
    report=dict(source=str(a.cube),ship=str(a.ship),promotions=0,attempts=[],status='INITIALIZING');atomic_json(reportpath,report)
    print('Preparing procedural rehearsal (before connecting)...',flush=True)
    meta=json.loads(a.metadata.read_text(encoding='utf-8-sig'));rx,ry=collect(replay([freeze(z) for z in meta['train']],a.replay,a.seed),a.seed+1)
    if not len(ry):raise RuntimeError('No rehearsal examples')
    bank={};best=None;baseline=None;pure=None;queue=[];number=0
    for path in a.experience:
        with np.load(path,allow_pickle=False) as d:
            for x,y,wgt in zip(d['x'],d['y'],d['w']):
                if x.shape==(280,) and np.isfinite(x).all() and int(y) in (0,1):bank[np.round(x,4).tobytes()]=(x.astype(np.float32),int(y),float(wgt))
    def save_bank():
        if not bank:return
        data=list(bank.values())[-30000:];q=bankpath.with_name(bankpath.name+'.tmp')
        with q.open('wb') as f:np.savez_compressed(f,x=np.stack([z[0] for z in data]),y=np.asarray([z[1] for z in data]),w=np.asarray([z[2] for z in data]))
        q.replace(bankpath)
    save_bank()
    with logpath.open('x',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=['attempt','kind','outcome','x','percent','steps','branch','target_x','applied_step','changed','missed','labels']);w.writeheader();f.flush()
        def record(kind,r,b=None):
            nonlocal number
            number+=1;row=dict(attempt=number,kind=kind,outcome=r['outcome'],x=r['x'],percent=r['pct'],steps=len(r['rows']),branch=str(b or ''),target_x=r.get('target'),applied_step=r.get('applied'),changed=r.get('changed',0),missed=r.get('missed',0),labels=len(bank));w.writerow(row);f.flush();report['attempts'].append(row);atomic_json(reportpath,report);print(f"{number:03d} {kind:16s} {r['outcome']:16s} x={r['x']:.2f} pct={r['pct']:.2f} labels={len(bank)} target={r.get('target')} applied={r.get('applied')} changed={r.get('changed',0)}",flush=True)
        try:
            with StrictSession(port=a.port,timeout=10) as sess:
                def run(m,guard=True,base=None,b=None):return rollout(sess,m,ship,a,deadline,guard,base,b)
                baseline=run(model);record('BASE_HYBRID',baseline);pure=run(model,False);record('BASE_NEURAL',pure)
                if baseline['outcome'] not in ('DEAD','LIMIT','WIN') or pure['outcome'] not in ('DEAD','LIMIT','WIN'):raise RuntimeError('Baseline incomplete or unsupported')
                report['baseline_hybrid']=baseline['x'];report['baseline_neural']=pure['x']
                # Freeze exploration policy so prior interventions remain meaningful.
                search_model=copy.deepcopy(model).eval();best=baseline
                if a.resume_plan:
                    plan=json.loads(a.resume_plan.read_text(encoding='utf-8-sig'))
                    if abs(float(plan['length'])-baseline['length'])>1:raise RuntimeError('Resume plan belongs to a different level length')
                    if plan.get('search_model'):
                        pm=ActorCritic();pm.load_state_dict(torch.load(a.resume_plan.parent/plan['search_model'],map_location='cpu',weights_only=True));pm.eval()
                    else:pm=search_model
                    seedrun=rollout(sess,pm,ship,a,deadline,True,replay_schedule=plan['schedule']);record('RESUME_PLAN',seedrun)
                    if seedrun['outcome'] in ('DEAD','LIMIT','WIN') and seedrun['x']>best['x']:
                        best=seedrun;search_model=pm
                global_best=best['x'];span=a.span;queue=branches(best,span,rng);tested=set();unreached=0;rebases=0
                save_frontier(a.save,best,search_model);save_winning(a.save.with_suffix('.winning.npz'),best)
                report['status']='RUNNING';atomic_json(reportpath,report)
                while number<a.attempts and time.monotonic()<deadline and best['outcome']!='WIN':
                    if not queue:
                        if span>=max(a.span,1600):
                            print('Search exhausted; no more distinct alternatives at this frontier.',flush=True);break
                        span=min(max(a.span,1600),span*2);queue=[b for b in branches(best,span,rng) if b not in tested]
                        print(f'EXPAND SEARCH span={span}',flush=True);continue
                    b=queue.pop(0)
                    if b in tested:continue
                    tested.add(b);trial=run(search_model,True,best,b);record('EXPLORE',trial,b)
                    if trial['outcome']=='TIME':break
                    if trial['outcome'] not in ('DEAD','LIMIT','WIN'):print('Unsupported state; no training label.',flush=True);continue
                    if trial['outcome']=='WIN':
                        save_frontier(a.save,trial,search_model);save_winning(a.save.with_suffix('.winning.npz'),trial)
                        if trial['applied'] is None:
                            best=trial;global_best=max(global_best,trial['x']);break
                    if trial['applied'] is None:
                        unreached+=1
                        print(f'TARGET NOT REACHED: intended x={trial["target"]:.2f}; actual x={trial["x"]:.2f}',flush=True)
                        # Re-anchor to an actual trajectory instead of endlessly retrying a missing branch.
                        if unreached>=3 and trial['outcome']=='DEAD':
                            rebases+=1;best=trial;span=a.span;queue=branches(best,span,rng);tested=set();unreached=0
                            print(f'REANCHOR {rebases}: exploring reachable death x={best["x"]:.2f}; global best={global_best:.2f}',flush=True)
                        continue
                    unreached=0
                    if trial['changed']==0 and trial['outcome']!='WIN':continue
                    if trial['x']<best['x']+25 and trial['outcome']!='WIN':continue
                    old=best;best=trial;global_best=max(global_best,best['x']);span=a.span;queue=branches(best,span,rng);tested=set()
                    if best['x']>=global_best or best['outcome']=='WIN':
                        save_frontier(a.save,best,search_model);save_winning(a.save.with_suffix('.winning.npz'),best)
                    n=credit(trial,b,bank);save_bank();print(f'NEW SEARCH FRONTIER {old["x"]:.2f} -> {best["x"]:.2f}; new labels={n}',flush=True);report['search_best']=global_best;atomic_json(reportpath,report)
                    if n==0 or len(bank)<4 or number+2>a.attempts or time.monotonic()>=deadline:continue
                    torch.set_num_threads(a.threads)
                    try:candidate=train_candidate(model,bank,rx,ry,ng,a.epochs)
                    finally:torch.set_num_threads(1)
                    h=run(candidate);record('CANDIDATE_HYBRID',h);q=run(candidate,False);record('CANDIDATE_NEURAL',q)
                    valid=all(r['outcome'] in ('DEAD','LIMIT','WIN') for r in (h,q))
                    if valid and h['x']>=baseline['x']-3 and q['x']>=pure['x']-3 and (h['x']>baseline['x']+25 or q['x']>pure['x']+25):
                        model=candidate;baseline=h;pure=q;atomic_model(a.save,model);report['promotions']+=1;report['selected_hybrid']=h['x'];report['selected_neural']=q['x'];atomic_json(reportpath,report);print('PROMOTED: verified without intervention replay',flush=True)
                        if h['x']>best['x']+25:
                            search_model=copy.deepcopy(model).eval();best=h;global_best=max(global_best,h['x']);span=a.span;queue=branches(best,span,rng);tested=set();save_frontier(a.save,best,search_model);save_winning(a.save.with_suffix('.winning.npz'),best)
                    else:print('REJECTED: keeping verified weights',flush=True)
                report['status']='DONE';report['search_best']=global_best;report['selected_hybrid']=baseline['x'];report['selected_neural']=pure['x'];report['labels']=len(bank);report['rebases']=rebases
        except (KeyboardInterrupt,ProtocolError,ConnectionError,OSError,RuntimeError) as e:
            report['status']='STOPPED';report['error']=str(e);print('STOPPED:',e,flush=True)
        finally:
            atomic_json(reportpath,report);print('Saved verified checkpoint:',a.save,'promotions:',report['promotions'],flush=True)
if __name__=='__main__':main()
