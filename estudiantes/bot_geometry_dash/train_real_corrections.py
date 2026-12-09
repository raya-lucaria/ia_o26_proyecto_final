"""Distill model-based corrections from local real rollouts; no human demos.
Use only designated training-level correction files, never held-out evaluation levels.
Save candidate only if procedural validation does not regress materially.
"""
import argparse,copy,glob,json,random
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from gd_bridge import encode_observation
from train_rl import ActorCritic
from train_cube_timing import freeze,replay,collect,evaluate
from train_endurance import atomic_model,atomic_json

def read(paths):
    samples={};conflicts=set();count=0
    for path in paths:
        with open(path,encoding='utf-8-sig') as f:
            for line in f:
                if not line.strip():continue
                obj=json.loads(line);summary=obj['summary'];end=float(summary['x'])
                if summary['outcome'] not in ('DEAD','WIN','LIMIT'):continue
                for row in obj['overrides']:
                    s=row['state'];a=int(row['action'])
                    if s.get('mode')!='cubo' or not s.get('on_ground') or any(s.get(k) for k in ('mini','dual','upside_down')) or abs(float(s['speed'])-.9)>.02:continue
                    if row.get('reason') not in ('veto','last_chance','pad_veto') or a not in (0,1):continue
                    if end-float(s['x'])<180:continue
                    x=np.asarray(encode_observation(s),np.float32)
                    if not np.isfinite(x).all():continue
                    count+=1;key=np.round(x,3).tobytes()
                    if key in samples and samples[key][1]!=a:conflicts.add(key)
                    samples[key]=(x,a)
    out=[v for k,v in samples.items() if k not in conflicts]
    if not out:return np.empty((0,280),np.float32),np.empty(0,np.int64),count
    return np.stack([x for x,a in out]),np.asarray([a for x,a in out],np.int64),count

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('load','metadata','save'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--corrections',nargs='+',required=True);p.add_argument('--threads',type=int,default=6);p.add_argument('--epochs',type=int,default=12);p.add_argument('--replay',type=int,default=48);p.add_argument('--holdout',type=int,default=30);p.add_argument('--seed',type=int,default=48093);a=p.parse_args()
    if a.save.exists() or a.save.with_suffix('.json').exists():p.error('Output exists')
    paths=sorted(set(q for pat in a.corrections for q in glob.glob(pat)))
    if not paths:p.error('No correction files found')
    rx,ry,raw=read(paths);print('REAL labels raw',raw,'deduplicated',len(ry),'jumps',int(ry.sum()),flush=True)
    if len(ry)<8:raise SystemExit('Too few usable corrections; keep existing model and collect more diverse training rollouts.')
    torch.set_num_threads(a.threads);torch.manual_seed(a.seed);ng=np.random.default_rng(a.seed)
    meta=json.loads(a.metadata.read_text(encoding='utf-8-sig'));old={k:[freeze(z) for z in meta[k]] for k in ('train','val','test_layouts')}
    xs,ys=collect(replay(old['train'],a.replay,a.seed),a.seed+1)
    val={'old':replay(old['val'],min(a.holdout,len(old['val'])),a.seed+2)};test={'old':replay(old['test_layouts'],min(a.holdout,len(old['test_layouts'])),a.seed+3)}
    model=ActorCritic();model.load_state_dict(torch.load(a.load,map_location='cpu',weights_only=True));anchor=copy.deepcopy(model).eval().requires_grad_(False)
    tx=torch.from_numpy(rx);ty=torch.from_numpy(ry);base=evaluate(anchor,val,a.seed+4);print('BASE VAL',base,flush=True)
    def ce(m):
        with torch.no_grad():return float(F.cross_entropy(m(tx)[0],ty))
    best=ce(anchor);a.save.parent.mkdir(parents=True,exist_ok=True);atomic_model(a.save,anchor)
    report=dict(source=str(a.load),files=paths,real_labels=len(ry),raw_labels=raw,baseline_validation=base,validation=base,baseline_correction_ce=best,best_epoch=0,history=[])
    atomic_json(a.save.with_suffix('.json'),report)
    opt=torch.optim.AdamW(model.parameters(),lr=0.00008)
    for epoch in range(1,a.epochs+1):
        model.train()
        for ids in torch.randperm(len(ys)).split(512):
            # Bounded real correction contribution; procedural rehearsal prevents narrow overfit.
            ix=torch.from_numpy(ng.integers(0,len(ry),size=min(64,max(8,len(ry)))))
            x=xs[ids];logits=model(x)[0];rlog=model(tx[ix])[0]
            with torch.no_grad():prior=anchor(x)[0].softmax(1)
            loss=F.cross_entropy(logits,ys[ids])+.25*F.cross_entropy(rlog,ty[ix])+.10*F.kl_div(logits.log_softmax(1),prior,reduction='batchmean')
            opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        model.eval();v=evaluate(model,val,a.seed+4);c=ce(model)
        # Per-category floor, no holdout leakage from real logs. Correction CE is training fit, not validation.
        ok=all(v['old'][k]['wins']>=b['wins']-1 and v['old'][k]['mean_pct']>=b['mean_pct']-5 for k,b in base['old'].items())
        promote=ok and c<best-1e-4
        if promote:best=c;atomic_model(a.save,model);report.update(best_epoch=epoch,validation=v,correction_ce=c)
        report['history'].append(dict(epoch=epoch,validation=v,correction_ce=c,promoted=promote));atomic_json(a.save.with_suffix('.json'),report);print('EPOCH',epoch,'VAL',v,'CORRECTION_CE',round(c,5),'PROMOTED',promote,flush=True)
    model.load_state_dict(torch.load(a.save,map_location='cpu',weights_only=True));report['test']=dict(baseline=evaluate(anchor,test,a.seed+5),selected=evaluate(model,test,a.seed+5));atomic_json(a.save.with_suffix('.json'),report);print('BEST',report['best_epoch'],'TEST',report['test'],flush=True)
if __name__=='__main__':main()
