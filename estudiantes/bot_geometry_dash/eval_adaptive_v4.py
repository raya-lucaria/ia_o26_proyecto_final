"""Independent evaluation without saved search interventions, local offline levels only."""
import argparse,csv,json,time
from pathlib import Path
import torch
from gd_session import StrictSession
from train_live_adaptive_v4 import load_bundle,rollout,atomic_json

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cube','ship','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--mechanics',type=Path);p.add_argument('--episodes',type=int,default=3);p.add_argument('--max-steps',type=int,default=24000);p.add_argument('--minutes',type=float,default=30);p.add_argument('--port',type=int,default=5555);p.add_argument('--ship-floor',type=float,default=105);p.add_argument('--ship-ceiling',type=float,default=365);a=p.parse_args()
    if a.output.exists() or a.output.with_suffix('.json').exists():p.error('Output exists')
    if min(a.episodes,a.max_steps,a.minutes)<=0:p.error('positive budgets required')
    torch.set_num_threads(1);b=load_bundle(a.cube,a.ship,a.mechanics);a.output.parent.mkdir(parents=True,exist_ok=True);deadline=time.monotonic()+a.minutes*60;rows=[]
    with StrictSession(port=a.port,timeout=10) as sess,a.output.open('x',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames='episode policy outcome x percent steps mode gravity cube_steps ship_steps'.split());w.writeheader()
        for guard in (True,False):
            for ep in range(a.episodes):
                if time.monotonic()>=deadline:break
                r=rollout(sess,b,a,deadline,guard=guard);s=r['terminal'];row=dict(episode=ep+1,policy='hybrid' if guard else 'no_guard',outcome=r['outcome'],x=r['x'],percent=r['pct'],steps=len(r['rows']),mode=s['mode'],gravity=s.get('upside_down'),cube_steps=r['mode_counts'].get('cubo',0),ship_steps=r['mode_counts'].get('nave',0));w.writerow(row);f.flush();rows.append(row);print(row,flush=True)
                atomic_json(a.output.with_suffix('.json'),dict(episodes=rows,note='no search replay; specialist and ship controller may use learned physics'))
                if r['outcome']=='UNSUPPORTED':atomic_json(a.output.with_suffix('.unsupported.json'),dict(state=s,tail=r['tail']));break
if __name__=='__main__':main()
