"""Recover an approximate V2 frontier on the same LOCAL level and distill real successful play.
Reconstruction is not exact: V2 did not save applied event coordinates. Never use a route on another level.
The learned model receives only the standard 280-feature observation, not the intervention schedule.
"""
import argparse, ast, copy, csv, json, math, random, time
from pathlib import Path
from statistics import median
import numpy as np
import torch
from torch.nn import functional as F
from train_live_search_v3 import (rollout, save_frontier, save_winning, atomic_model, atomic_json,
    StrictSession, ActorCritic, load_ship, freeze, replay, collect)


def reconstruct(csvpath, reportpath):
    report=json.loads(reportpath.read_text(encoding='utf-8-sig'))
    if report.get('promotions')!=0:
        raise ValueError('V2 reconstruction only supports a session with zero promotions (frozen search policy).')
    with csvpath.open(newline='',encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    base=next(r for r in rows if r['kind']=='BASE_HYBRID')
    best=float(base['x']);schedule=[];unreached=0;best_win=None
    lengths=[float(r['x'])*100/float(r['percent']) for r in rows if r['outcome']=='DEAD' and 1<float(r['percent'])<99]
    if not lengths:raise ValueError('Cannot infer level length from CSV.')
    for r in rows:
        if r['kind']!='EXPLORE' or r['outcome'] not in ('DEAD','WIN','LIMIT'):continue
        target=float(r['target_x']);x=float(r['x']);b=ast.literal_eval(r['branch']);ea=int(b[1]);width=max(1.29825,int(b[2])*1.29825)
        prefix=[e for e in schedule if e[0]+e[2]+8<target]
        if r['applied_step'] in ('','None'):
            unreached+=1
            if unreached>=3 and r['outcome']=='DEAD':
                schedule=[e for e in prefix if e[0]<=x];best=x;unreached=0
            continue
        unreached=0
        if not int(r['changed']):continue
        if x<best+25 and r['outcome']!='WIN':continue
        schedule=prefix+[(target,ea,width)];best=x
        if r['outcome']=='WIN' and float(r['percent'])>=99:
            best_win=dict(length=median(lengths),x=x,outcome='RECONSTRUCTED_WIN',schedule=schedule.copy(),approximate=True);break
    if best_win is None:raise ValueError('No reconstructable WIN in V2 CSV.')
    return best_win


def data_from_npz(paths):
    chunks=[]
    for path in paths:
        with np.load(path,allow_pickle=False) as z:
            x=np.asarray(z['x'],np.float32);y=np.asarray(z['y'],np.int64);w=np.asarray(z['w'],np.float32)
        if x.ndim!=2 or x.shape[1]!=280 or y.shape!=(len(x),) or w.shape!=(len(x),):raise ValueError(f'Invalid experience shape: {path}')
        if not len(x) or not np.isfinite(x).all() or not np.isfinite(w).all() or not np.isin(y,[0,1]).all():raise ValueError(f'Invalid experience data: {path}')
        chunks.append((x,y,np.clip(w,.25,5)))
    return chunks


def train_variant(base, chunks, rx, ry, seed, epochs, lr, rehearsal, anchor_coef, hard_coef, threads):
    torch.set_num_threads(threads);torch.manual_seed(seed);rng=np.random.default_rng(seed)
    m=copy.deepcopy(base).train();anchor=copy.deepcopy(base).eval().requires_grad_(False)
    # Deduplicate identical observations with the same action. Preserve different
    # labels when observations are ambiguous; avoid arbitrarily asserting one is correct.
    data={}
    for x,y,w in chunks:
        for xx,yy,ww in zip(x,y,w):
            key=(np.round(xx,4).tobytes(),int(yy))
            if key not in data or data[key][2]<ww:data[key]=(xx,int(yy),float(ww))
    vals=list(data.values());x=torch.from_numpy(np.stack([z[0] for z in vals]));y=torch.tensor([z[1] for z in vals]);w=torch.tensor([z[2] for z in vals])
    rx=torch.as_tensor(rx,dtype=torch.float32);ry=torch.as_tensor(ry,dtype=torch.long)
    opt=torch.optim.AdamW(m.parameters(),lr=lr)
    for ep in range(epochs):
        ids=rng.permutation(len(y))
        for start in range(0,len(ids),128):
            ix=torch.from_numpy(ids[start:start+128]);ri=torch.from_numpy(rng.integers(0,len(ry),size=128));r=rx[ri]
            logits=m(x[ix])[0];per=F.cross_entropy(logits,y[ix],reduction='none');weights=w[ix]*(1+hard_coef*(logits.detach().argmax(1)!=y[ix]).float())
            real=(per*weights).sum()/weights.sum();rlog=m(r)[0]
            with torch.no_grad():prior=anchor(r)[0].softmax(1)
            loss=real+rehearsal*F.cross_entropy(rlog,ry[ri])+anchor_coef*F.kl_div(rlog.log_softmax(1),prior,reduction='batchmean')
            opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.);opt.step()
    with torch.no_grad():
        correct=(m(x)[0].argmax(1)==y);j=y==1;print(f'DISTILL examples={len(y)} jump={int(j.sum())} accuracy={correct.float().mean().item():.3f} jump_recall={correct[j].float().mean().item() if j.any() else 0:.3f}',flush=True)
    torch.set_num_threads(1);return m.eval()


def score(rs):
    # Prefer wins, then worst progress, then mean progress; only complete evaluations count.
    if not rs or any(r['outcome'] not in ('WIN','DEAD','LIMIT') for r in rs):return None
    ps=[min(100.,r['pct']) for r in rs];return (sum(r['outcome']=='WIN' for r in rs),min(ps),sum(ps)/len(ps))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cube','ship','metadata','out'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--experience',nargs='+',type=Path,required=True);p.add_argument('--old-csv',type=Path);p.add_argument('--old-report',type=Path);p.add_argument('--plan',type=Path);p.add_argument('--minutes',type=float,default=90);p.add_argument('--threads',type=int,default=6);p.add_argument('--episodes',type=int,default=2);p.add_argument('--recover-attempts',type=int,default=3);p.add_argument('--route-checks',type=int,default=2);p.add_argument('--replay',type=int,default=24);p.add_argument('--max-steps',type=int,default=22000);p.add_argument('--port',type=int,default=5555);p.add_argument('--ship-floor',type=float,default=105);p.add_argument('--ship-ceiling',type=float,default=365);p.add_argument('--seed',type=int,default=90521);a=p.parse_args()
    if min(a.minutes,a.threads,a.episodes,a.recover_attempts,a.replay,a.max_steps)<=0 or a.route_checks<0:p.error('Positive budgets required')
    if bool(a.old_csv)!=bool(a.old_report) or (a.plan and a.old_csv):p.error('Use --old-csv and --old-report together, or --plan, or neither')
    a.out.mkdir(parents=True,exist_ok=False);deadline=time.monotonic()+a.minutes*60;torch.set_num_threads(1)
    base=ActorCritic();base.load_state_dict(torch.load(a.cube,map_location='cpu',weights_only=True));base.eval();ship=load_ship(a.ship)
    for name in ('cube.pt','cube_hybrid.pt'):atomic_model(a.out/name,base)
    chunks=data_from_npz(a.experience);report={'status':'INITIALIZING','source':str(a.cube),'experience':[str(q) for q in a.experience],'evaluations':[],'recovery':[],'selected_neural':'baseline','selected_hybrid':'baseline'};rp=a.out/'report.json';atomic_json(rp,report)
    plan=None;route_model=base
    if a.old_csv:plan=reconstruct(a.old_csv,a.old_report)
    if a.plan:
        plan=json.loads(a.plan.read_text(encoding='utf-8-sig'))
        if plan.get('search_model'):
            route_model=ActorCritic();route_model.load_state_dict(torch.load(a.plan.parent/plan['search_model'],map_location='cpu',weights_only=True));route_model.eval()
    if plan:
        # Keep even the approximate plan before connecting, including the exact policy weights.
        atomic_model(a.out/'recovered.search.pt',route_model);plan=dict(plan,search_model='recovered.search.pt');atomic_json(a.out/'recovered.frontier.json',plan)
    print('Preparing procedural rehearsal before connecting...',flush=True)
    meta=json.loads(a.metadata.read_text(encoding='utf-8-sig'));rx,ry=collect(replay([freeze(z) for z in meta['train']],a.replay,a.seed),a.seed+1)
    if not len(ry):raise RuntimeError('No rehearsal examples')
    def summarize(r):return {k:r[k] for k in ('x','pct','length','outcome')}
    try:
        with StrictSession(port=a.port,timeout=10) as sess:
            if plan:
                # Check length before scheduling. Length is not a full geometry identity;
                # the user must open exactly the same local level revision.
                s=sess.reset()
                if abs(float(s['level_length'])-float(plan['length']))>2:raise RuntimeError('Wrong level length: open the exact same local revision')
                best=None
                for shift in ([0.,.65,-.65,1.3,-1.3]*a.recover_attempts)[:a.recover_attempts]:
                    if time.monotonic()>=deadline:break
                    r=rollout(sess,route_model,ship,a,deadline,True,replay_schedule=[(x+shift,act,w) for x,act,w in plan['schedule']]);report['recovery'].append(summarize(r));print('RECOVERY',shift,summarize(r),flush=True)
                    if r['outcome'] in ('DEAD','LIMIT','WIN') and (best is None or r['x']>best['x']):
                        best=r;save_frontier(a.out/'verified.pt',r,route_model)
                    if r['outcome']=='WIN':
                        save_winning(a.out/'winning.npz',r);chunks.extend(data_from_npz([a.out/'winning.npz']))
                        # Check the actual recovered intervention schedule, not the guessed one.
                        for j in range(a.route_checks):
                            if time.monotonic()>=deadline:break
                            check=rollout(sess,route_model,ship,a,deadline,True,replay_schedule=r['schedule'])
                            report.setdefault('route_checks',[]).append(summarize(check));print('ROUTE CHECK',j+1,summarize(check),flush=True)
                            if check['outcome']=='WIN':
                                winpath=a.out/f'winning_check_{j+1}.npz';save_winning(winpath,check);chunks.extend(data_from_npz([winpath]))
                            atomic_json(rp,report)
                            if check['outcome'] not in ('WIN','DEAD','LIMIT'):break
                        break
                    if r['outcome']=='TIME':break
                atomic_json(rp,report)
            def evaluate(m,label,guard):
                rs=[]
                for i in range(a.episodes):
                    if time.monotonic()>=deadline:break
                    r=rollout(sess,m,ship,a,deadline,guard);rs.append(r);print('EVAL',label,'hybrid' if guard else 'neural',i+1,summarize(r),flush=True)
                    if r['outcome'] not in ('WIN','DEAD','LIMIT'):break
                summary=[summarize(r) for r in rs];sc=score(rs) if len(rs)==a.episodes else None
                report['evaluations'].append(dict(model=label,guard=guard,episodes=summary,score=sc));atomic_json(rp,report);return sc
            bn=evaluate(base,'baseline',False);bh=evaluate(base,'baseline',True)
            if bn is None or bh is None:raise RuntimeError('Incomplete baseline evaluation; no model replacement')
            bestn,besth=bn,bh
            # Different loss/anchor budgets, all trained from the same verified starting weights.
            # No candidate is accepted solely on its training accuracy.
            variants=[('gentle',6,3e-5,.8,.4,1.),('real_focus',12,8e-5,.35,.15,2.),('strong',20,1e-4,.15,.06,3.),('anchored',16,5e-5,.65,.35,3.)]
            for idx,(name,epochs,lr,rehearsal,kl,hard) in enumerate(variants):
                if time.monotonic()>=deadline:break
                candidate=train_variant(base,chunks,rx,ry,a.seed+idx,epochs,lr,rehearsal,kl,hard,a.threads)
                atomic_model(a.out/(name+'.pt'),candidate)
                n=evaluate(candidate,name,False);h=evaluate(candidate,name,True)
                if n is None or h is None:break
                if n>bestn and h[1]>=bh[1]-0.5:
                    bestn=n;atomic_model(a.out/'cube.pt',candidate);report['selected_neural']=name;print('PROMOTED NEURAL',name,n,flush=True)
                if h>besth:
                    besth=h;atomic_model(a.out/'cube_hybrid.pt',candidate);report['selected_hybrid']=name;print('PROMOTED HYBRID',name,h,flush=True)
                atomic_json(rp,report)
            report['status']='DONE';report['neural_score']=bestn;report['hybrid_score']=besth
    except (KeyboardInterrupt,RuntimeError,OSError,ConnectionError) as e:
        report['status']='STOPPED';report['error']=str(e);print('STOPPED',e,flush=True)
    finally:atomic_json(rp,report);print('Saved:',a.out,flush=True)

if __name__=='__main__':main()
