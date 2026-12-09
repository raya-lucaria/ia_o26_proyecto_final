"""Ground-gated evaluation for normal cube timing policy; stops at unsupported modes/modifiers."""
import argparse,csv,json
from collections import deque,Counter
from pathlib import Path
import torch
from gd_bridge import encode_observation
from gd_session import StrictSession
from train_rl import ActorCritic

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--episodes',type=int,default=5);p.add_argument('--max-steps',type=int,default=22000);p.add_argument('--port',type=int,default=5555);p.add_argument('--seed',type=int,default=42);p.add_argument('--policies',nargs='+',choices=['greedy','sample'],default=['greedy']);p.add_argument('--trace-steps',type=int,default=120);a=p.parse_args()
    if min(a.episodes,a.max_steps)<1 or not 0<=a.trace_steps<=500:p.error('Invalid episode, step or trace count')
    trace=a.output.with_suffix('.terminal.jsonl')
    if a.output.exists() or (a.trace_steps and trace.exists()):p.error('Output exists; use another name')
    torch.set_num_threads(1);torch.manual_seed(a.seed);model=ActorCritic();model.load_state_dict(torch.load(a.model,map_location='cpu',weights_only=True));model.eval();a.output.parent.mkdir(parents=True,exist_ok=True)
    fields=['policy','episode','outcome','percent','x','y','mode','level_length','steps','attempt_id','holds','presses','max_dx','modes']
    with a.output.open('x',newline='',encoding='utf8') as f, StrictSession(port=a.port,timeout=10) as session:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();f.flush()
        for policy in a.policies:
            for ep in range(1,a.episodes+1):
                s=session.reset();tail=deque(maxlen=a.trace_steps);counts=Counter();prev=0;holds=presses=0;maxdx=0.;pct=float(s['percent']);outcome='LIMIT'
                for i in range(a.max_steps):
                    with torch.inference_mode():
                        logits=model(torch.tensor([encode_observation(s)],dtype=torch.float32))[0];probs=logits.softmax(1);act=int(logits.argmax(1).item() if policy=='greedy' else torch.multinomial(probs[0],1).item())
                    if s["mode"]!="cubo" or s.get("mini") or s.get("dual") or s.get("upside_down") or abs(float(s["speed"])-.9)>.02:
                        outcome="UNSUPPORTED_MODE";break
                    if not s["on_ground"]:act=0
                    n=session.step(act);maxdx=max(maxdx,abs(float(n['x'])-float(s['x'])));pct=max(pct,float(n['percent']));counts[s['mode']]+=1;holds+=act;presses+=int(act and not prev);prev=act
                    if a.trace_steps:tail.append({'state':s,'action':act,'p_hold':float(probs[0,1]),'next':n})
                    s=n
                    if s['dead'] or s['won']:
                        outcome='DEAD' if s['dead'] else 'WIN' if float(s['percent'])>=99 else 'INVALID_WIN';break
                row=dict(policy=policy,episode=ep,outcome=outcome,percent=pct,x=s['x'],y=s['y'],mode=s['mode'],level_length=s['level_length'],steps=i+1,attempt_id=s['attempt_id'],holds=holds,presses=presses,max_dx=maxdx,modes=json.dumps(counts));writer.writerow(row);f.flush();print(row,flush=True)
                if a.trace_steps:
                    with trace.open('a',encoding='utf8') as tf:tf.write(json.dumps(dict(summary=row,tail=list(tail)),separators=(',',':'))+'\n')
    print('CSV:',a.output,flush=True)
if __name__=='__main__':main()
