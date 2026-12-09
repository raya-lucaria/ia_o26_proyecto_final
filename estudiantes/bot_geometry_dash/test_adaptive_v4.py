"""Technical self-tests; no real game process is used."""
import json,random,time,tempfile,sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import torch
from train_rl import ActorCritic
from ship_calibrated import ShipNet,FEATURES
from mechanics_v4 import MechanicNet
import train_live_adaptive_v4 as live
from train_mechanics_v4 import Batch,course,expert,FAMILIES,DX,FLOOR
from gd_bridge import encode_observation

def state(x=0,mode='cubo',ground=True,inv=False,y=105,prev=False):
    return dict(x=float(x),y=float(y),vy=0.,on_ground=ground,upside_down=inv,mini=False,dual=False,speed=.9,mode=mode,prev_hold=prev,percent=min(100,x/2.4),level_length=240.,dead=False,won=False,objects=[[max(0,65-x),40,30,30,4,11]] if 25<x<65 else [[max(0,65-x),0,6,12,2,2]])
class Fake:
    def reset(self):self.i=0;self.safe=False;self.s=state();return self.s
    def step(self,a):
        x=self.s['x'];self.safe|=bool(a and 34<=x<=56);self.i+=1;nx=self.i*DX
        # Repeatable fake transition, including inverted ship after first obstacle.
        s=state(nx,mode='nave' if nx>120 else 'cubo',ground=not(25<nx<70 or nx>120),inv=nx>120,y=145 if 25<nx<70 else 200 if nx>120 else 105,prev=bool(a))
        if nx>=76 and not self.safe:s['dead']=True
        if nx>=240:s['won']=True
        self.s=s;return s

def main():
    torch.set_num_threads(1);torch.manual_seed(5);rng=random.Random(4);ng=np.random.default_rng(4)
    b=dict(cube=ActorCritic().eval(),ship=ShipNet().eval(),mech=MechanicNet().eval())
    for m in b.values():
        for p in m.parameters():p.data.zero_()
    args=SimpleNamespace(ship_floor=105.,ship_ceiling=365.,max_steps=300)
    live.guarded_action=lambda s,a:(a,'test')
    base=dict(b,mech=None);r=live.rollout(Fake(),base,args,time.monotonic()+10,guard=True);assert r['outcome']=='DEAD' and r['x']<80
    r['root']='a';ev=dict(x=39.,a=1,width=8*DX,mode='cubo',ground=None)
    trial=live.rollout(Fake(),base,args,time.monotonic()+10,[ev],True,[ev]);trial['root']='a';assert trial['outcome']=='WIN' and trial['changed']>0 and trial['mode_counts']['nave']>0
    assert trial['mechanic_events'] and trial['terminal']['upside_down']
    mem=live.Memory();chosen=live.choose([r],80,0,set(),mem,rng);assert chosen is not None
    tested={chosen[4]};nxt=live.choose([r],80,0,tested,mem,rng);assert nxt and nxt[4] not in tested
    assert any(z[0]['mode']=='nave' for z in live.options(trial,300,rng,True))
    assert any(z[0]['ground'] is None and not z[1]['ground'] for z in live.options(r,80,rng,True))
    assert live.insert_beam([r],trial,3)[0]['outcome']=='WIN'
    bank=live.Bank();bank.learn(trial);assert {z[0] for z in bank.b.values()}=={'cube','mech','ship'}
    # Force enough examples per mode to exercise the three optimizers.
    for k,n in [('cube',280),('mech',280),('ship',FEATURES)]:
        for i in range(32):bank.put(k,ng.normal(size=n).astype(np.float32)*.03,i%2,2.)
    cand=bank.train(b,torch.zeros((32,280)),torch.zeros(32,dtype=torch.long),1,ng,.0001)
    assert all(torch.isfinite(p).all() for m in cand.values() for p in m.parameters())
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'test.pt';bank.save(p);live.save_bundle(p,cand);bb=live.load_bundle(p,p.with_suffix('.ship.pt'),p.with_suffix('.mechanics.pt'));assert bb['mech'] is not None
        restored=live.Bank([p.with_suffix('.npz'),p.with_suffix('.ship.npz'),p.with_suffix('.mechanics.npz')]);assert len(restored.b)==len(bank.b)
    # Direct checks: simulated geometry encoder, portal inversion, orb activation once.
    c=dict(objects=[[0,105,30,30,4,13]],inv=False,ceiling=345.,end=300.,cat='flip_orb');e=Batch([c],ng)
    s=state();s['objects']=[[0,0,30,30,4,13]];np.testing.assert_allclose(e.obs()[0],np.asarray(encode_observation(s),np.float32),atol=1e-6)
    e.step(np.array([1]));assert e.g[0]==-1 and e.activations[0]==1;e.step(np.array([0]));e.step(np.array([1]));assert e.activations[0]==1
    c=dict(objects=[[0,200,30,300,6,3]],inv=False,ceiling=345.,end=300.,cat='portal');e=Batch([c],ng);e.step(np.array([0]));assert e.g[0]==-1 and e.flips[0]==1
    print('PASS: air and ship exploration, beam uniqueness, memory, all three optimizers, persistence, observation encoding, gravity and orb transitions.')
if __name__=='__main__':main()
