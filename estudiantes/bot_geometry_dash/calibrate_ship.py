"""Local ship system identification, automated hold/release pulses, no human demonstrations.
Use empty local level with ship portal near start and normal speed/size/gravity.
"""
import argparse,csv,json,random,statistics
from pathlib import Path
from gd_session import StrictSession

def summarize(rows):
    ship=[r for r in rows if r['mode']=='nave' and r['next_mode']=='nave' and not r['dead'] and not r['won'] and not r['ground'] and not r['next_ground'] and not r['mini'] and not r['upside_down'] and not r['dual']]
    if not ship:return {'samples':0,'warning':'No normal airborne ship transitions'}
    dxs=[r['dx'] for r in ship if r['dx']>0];dx=statistics.median(dxs) if dxs else 0
    usable=[r for r in ship if abs(r['dx']-dx)<max(.02,.05*dx) and abs(r['next_vy'])>1e-4]
    def stats(a):
        if not a:return None
        a=sorted(a);return dict(n=len(a),median=statistics.median(a),p10=a[int(.1*(len(a)-1))],p90=a[int(.9*(len(a)-1))])
    return dict(samples=len(ship),regular_samples=len(usable),dx=stats(dxs),dy_per_next_vy=stats([r['dy']/r['next_vy'] for r in usable if abs(r['next_vy'])>1]),hold_dv=stats([r['dv'] for r in usable if r['hold'] and abs(r['dv'])>1e-4]),release_dv=stats([r['dv'] for r in usable if not r['hold'] and abs(r['dv'])>1e-4]),vy_min=min(r['next_vy'] for r in ship),vy_max=max(r['next_vy'] for r in ship),y_min=min(r['next_y'] for r in ship),y_max=max(r['next_y'] for r in ship),speeds=sorted(set(round(r['speed'],4) for r in ship)),warning='Preliminary statistics; boundary contacts and velocity dependence require checking before fitting physics.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--episodes',type=int,default=6);p.add_argument('--ship-steps',type=int,default=1000);p.add_argument('--entry-limit',type=int,default=2000);p.add_argument('--port',type=int,default=5555);p.add_argument('--seed',type=int,default=7204);a=p.parse_args();meta=a.output.with_suffix('.json')
    if a.output.exists() or meta.exists():p.error('Output exists')
    if min(a.episodes,a.ship_steps,a.entry_limit)<1:p.error('Invalid counts')
    rng=random.Random(a.seed);a.output.parent.mkdir(parents=True,exist_ok=True);rows=[]
    fields='episode step mode next_mode x y vy next_x next_y next_vy dx dy dv hold ground next_ground speed mini upside_down dual dead won'.split()
    with a.output.open('x',newline='',encoding='utf8') as f,StrictSession(port=a.port,timeout=10) as session:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();f.flush()
        for ep in range(1,a.episodes+1):
            s=session.reset();nship=0;remaining=0;act=0
            for i in range(a.entry_limit+a.ship_steps):
                if s['mode']=='nave':
                    if s.get('mini') or s.get('dual') or s.get('upside_down') or abs(float(s['speed'])-.9)>.02:raise RuntimeError('Use normal ship, gravity, size and speed')
                    if not remaining:act=1-act;remaining=rng.choice([5,10,20,35,50,80,120])
                    remaining-=1;nship+=1
                elif nship:break
                else:
                    act=0
                    if i>=a.entry_limit:break
                n=session.step(act)
                if s['mode']=='nave':
                    r=dict(episode=ep,step=s['step'],mode=s['mode'],next_mode=n['mode'],x=s['x'],y=s['y'],vy=s['vy'],next_x=n['x'],next_y=n['y'],next_vy=n['vy'],dx=n['x']-s['x'],dy=n['y']-s['y'],dv=n['vy']-s['vy'],hold=act,ground=s['on_ground'],next_ground=n['on_ground'],speed=s['speed'],mini=s['mini'],upside_down=s['upside_down'],dual=s['dual'],dead=n['dead'],won=n['won']);rows.append(r);w.writerow(r)
                s=n
                if s['dead'] or s['won'] or nship>=a.ship_steps:break
            f.flush();print('EP',ep,'ship_steps',nship,'terminal',s['dead'],s['won'],flush=True)
            if not nship:raise RuntimeError('Ship not reached: use an empty cube entrance with ship portal')
    result=summarize(rows);meta.write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':main()
