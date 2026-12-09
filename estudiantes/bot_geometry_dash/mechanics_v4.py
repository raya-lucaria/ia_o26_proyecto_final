"""Experimental cube mechanic policy; bridge observation, no absolute x or level id."""
import numpy as np
import torch
from torch import nn
from gd_bridge import encode_observation
ORB_TYPES=(11,12,13,29,32,35)
PORTAL_TYPES=(3,4,42)
CADENCE=3
class MechanicNet(nn.Module):
    def __init__(self):
        super().__init__();self.net=nn.Sequential(nn.Linear(308,192),nn.SiLU(),nn.Linear(192,192),nn.SiLU(),nn.Linear(192,2))
        # Start from a simple mathematical approach policy, then learn a residual.
        nn.init.zeros_(self.net[-1].weight);nn.init.zeros_(self.net[-1].bias)
    def forward(self,x):
        o=x[:,16:].reshape(-1,24,11);sgn=1-2*x[:,3:4];dx=o[:,:,0]*600;dy=o[:,:,1]*300*sgn;w=o[:,:,2]*100;h=o[:,:,3]*100
        hazard=o[:,:,5]>.5;orb=o[:,:,7]>.5;portal=o[:,:,9]>.5;solid=o[:,:,4]>.5;ground=x[:,2]>.5;prev=x[:,7]>.5
        contact=(orb&(dx.abs()<=w/2+14)&(dy.abs()<=h/2+14)).any(1)
        spike=(hazard&(dx>=22)&(dx<=60)&(dy.abs()<25)).any(1)
        approach=(orb&(dx>=45)&(dx<=90)&(dy>=20)&(dy<=70)).any(1)
        prior=(contact&~prev | ground&(spike|approach)).long()
        extra=[]
        for mask in (hazard&(dy.abs()<25),hazard,orb,portal,solid):
            valid=mask&(dx>=-35);dist=torch.where(valid,dx,torch.full_like(dx,999.));i=dist.argmin(1);j=torch.arange(len(x),device=x.device);has=valid.any(1)
            extra.append(torch.stack([torch.where(has,dx[j,i]/200,torch.ones_like(x[:,0])*3),torch.where(has,dy[j,i]/150,torch.zeros_like(x[:,0])),torch.where(has,w[j,i]/100,torch.zeros_like(x[:,0])),torch.where(has,h[j,i]/100,torch.zeros_like(x[:,0])),torch.where(has,o[j,i,10],torch.zeros_like(x[:,0]))],1))
        ex=torch.cat(extra+[torch.stack([x[:,1]*sgn[:,0],contact.float(),approach.float()],1)],1)
        q=self.net(torch.cat([x,ex],1));return q+.35*torch.nn.functional.one_hot(prior,2).to(q.dtype)
def load_mechanics(path):
    d=torch.load(path,map_location='cpu',weights_only=True)
    if d['format']!='mechanics_v4':raise ValueError('Wrong mechanic checkpoint')
    m=MechanicNet();m.load_state_dict(d['model']);return m.eval()
def relevant(s):
    return bool(s.get('upside_down')) or any(int(o[4])==4 and -25<=o[0]<=180 or int(o[4])==6 and int(o[5]) in PORTAL_TYPES and -25<=o[0]<=150 for o in s.get('objects',[]))
def orb_near(s):
    return any(int(o[4])==4 and abs(o[0])<=max(35,o[2]/2+18) and abs(o[1])<=max(35,o[3]/2+18) for o in s.get('objects',[]))
def reflected(s,floor,ceiling):
    t=dict(s)
    if s.get('upside_down'):
        t['y']=floor+ceiling-float(s['y']);t['vy']=-float(s['vy']);t['upside_down']=False
        t['objects']=[(dx,-dy,w,h,k,sub) for dx,dy,w,h,k,sub in s.get('objects',[])]
    return t
