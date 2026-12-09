"""Learned normal cube + calibrated learned normal ship. Optional local cube guard.
Offline local editor copies only. Unsupported player modes/variants stop evaluation explicitly; other geometry may remain unsupported.
"""
import argparse,csv,json
from collections import Counter,deque
from pathlib import Path
import torch
from gd_bridge import encode_observation
from gd_session import StrictSession
from train_rl import ActorCritic
from ship_calibrated import load_ship,profile,features,action,advance,DX
from cube_local_guard import guarded_action

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cube',type=Path,required=True);p.add_argument('--ship',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--episodes',type=int,default=2);p.add_argument('--max-steps',type=int,default=22000);p.add_argument('--port',type=int,default=5555);p.add_argument('--trace-steps',type=int,default=120);p.add_argument('--guard',action='store_true');p.add_argument('--ship-floor',type=float,default=105);p.add_argument('--ship-ceiling',type=float,default=365);p.add_argument('--empty-ship-entry',action='store_true',help='Release cube input until ship entered; only for empty calibration entrance.');a=p.parse_args()
    if a.episodes<1 or a.max_steps<1 or not 0<=a.trace_steps<=500 or a.ship_ceiling-a.ship_floor<100:p.error('Invalid parameters')
    trace=a.output.with_suffix('.terminal.jsonl');corrections=a.output.with_suffix('.corrections.jsonl')
    if a.output.exists() or trace.exists() or corrections.exists():p.error('Output exists; choose new name')
    torch.set_num_threads(1);cube=ActorCritic();cube.load_state_dict(torch.load(a.cube,map_location='cpu',weights_only=True));cube.eval();ship=load_ship(a.ship);a.output.parent.mkdir(parents=True,exist_ok=True)
    fields='episode outcome percent x y level_length steps cube_steps ship_steps transitions vetoes pad_vetoes forced ship_regular ship_fit ship_min_y ship_max_y max_dx guard'.split()
    with a.output.open('x',newline='',encoding='utf8') as f, StrictSession(port=a.port,timeout=10) as sess:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();f.flush()
        for ep in range(1,a.episodes+1):
            s=sess.reset();tail=deque(maxlen=a.trace_steps);counts=Counter();reasons=Counter();outcome='LIMIT';trans=0;reg=fit=0;ys=[];maxdx=0.;pct=float(s['percent']);entered=False;steps=0;overrides=[]
            for i in range(a.max_steps):
                mode=s['mode'];why='policy';p_hold=None;target=None
                if mode not in ('cubo','nave') or any(s.get(k) for k in ('mini','dual','upside_down')) or abs(float(s['speed'])-.9)>.02:outcome='UNSUPPORTED_MODE';break
                with torch.inference_mode():
                    if mode=='cubo':
                        if a.empty_ship_entry and not entered:act=0;why='empty_entry'
                        elif not s['on_ground']:act=0;why='air'
                        else:
                            probs=cube(torch.tensor([encode_observation(s)],dtype=torch.float32))[0].softmax(1);p_hold=float(probs[0,1]);act=int(p_hold>=.5)
                            if a.guard:act,why=guarded_action(s,act)
                    else:
                        entered=True;y=float(s['y']);v=float(s['vy']);ys.append(y)
                        if y<a.ship_floor-20 or y>a.ship_ceiling+20:outcome='SHIP_BOUNDS_MISMATCH';break
                        lo,hi=profile(y,s.get('objects',[]),a.ship_floor,a.ship_ceiling)
                        obs=features(y,v,s['prev_hold'],lo,hi,a.ship_floor,a.ship_ceiling);target=float(ship(torch.from_numpy(obs).unsqueeze(0)).item())*8;act=int(v<target)
                if why in ('veto','last_chance','pad_veto') and len(overrides)<5000:overrides.append(dict(state=s,action=act,reason=why,p_hold=p_hold))
                n=sess.step(act);steps+=1;counts[mode]+=1;reasons[why]+=1;dx=float(n['x'])-float(s['x']);maxdx=max(maxdx,abs(dx));pct=max(pct,float(n['percent']));trans+=int(mode!=n['mode'])
                if mode==n['mode']=='nave' and abs(dx-DX)<.01 and not any((s['on_ground'],n['on_ground'],n['dead'],n['won'])):
                    reg+=1;ny,nv=advance(float(s['y']),float(s['vy']),act);fit+=int(abs(float(n['y'])-ny)<.02 and abs(float(n['vy'])-nv)<.002)
                if a.trace_steps:tail.append(dict(state=s,action=act,p_hold=p_hold,target_v=target,reason=why,next=n))
                s=n
                if s['dead'] or s['won']:outcome='DEAD' if s['dead'] else 'WIN' if float(s['percent'])>=99 else 'INVALID_WIN';break
            row=dict(episode=ep,outcome=outcome,percent=pct,x=s['x'],y=s['y'],level_length=s['level_length'],steps=steps,cube_steps=counts['cubo'],ship_steps=counts['nave'],transitions=trans,vetoes=reasons['veto'],pad_vetoes=reasons['pad_veto'],forced=reasons['last_chance'],ship_regular=reg,ship_fit=fit,ship_min_y=min(ys) if ys else '',ship_max_y=max(ys) if ys else '',max_dx=maxdx,guard=a.guard);w.writerow(row);f.flush();print(row,flush=True)
            if a.guard:
                with corrections.open('a',encoding='utf8') as cf:cf.write(json.dumps(dict(summary=row,overrides=overrides),separators=(',',':'))+'\n')
            if a.trace_steps:
                with trace.open('a',encoding='utf8') as tf:tf.write(json.dumps(dict(summary=row,tail=list(tail)),separators=(',',':'))+'\n')
if __name__=='__main__':main()
