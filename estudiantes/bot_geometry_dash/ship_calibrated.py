"""Calibrated normal ship dynamics, geometry-based controller and learned policy.
No level IDs, absolute X or action replay. Local/offline use only.
"""
import numpy as np
import torch
from torch import nn
DX=1.29825; DT=.225; VMN=-6.4; VMX=8.; THRESH=1.9
OFF=np.array([0,15,30,50,75,105,145,190,250,330,430],np.float32)
HALF=15.; FEATURES=4+3*len(OFF)

def advance(y,v,a,scale=1.):
    dv=np.where(a,np.where(v>THRESH,.086,.108),np.where(v>THRESH,-.103,-.069))
    nv=np.clip(v+dv*scale,VMN,VMX)
    return y+DT*nv,nv

def profile(y,objects,floor,ceiling):
    # Bounds describe player's center, not physical walls. Objects are relative to player.
    lo=np.full(len(OFF),floor,dtype=np.float32);hi=np.full(len(OFF),ceiling,dtype=np.float32)
    for dx,dy,w,h,k,sub in objects:
        if int(k) not in (1,2):continue
        bottom=y+dy-h/2-HALF;top=y+dy+h/2+HALF
        mask=np.abs(OFF-dx)<=w/2+HALF+2
        # For floating objects choose the side with more clearance; this is a provisional corridor approximation.
        if bottom<=floor+3 or (top<ceiling-3 and (bottom-floor)<(ceiling-top)):
            lo[mask]=np.maximum(lo[mask],top)
        else:hi[mask]=np.minimum(hi[mask],bottom)
    return lo,hi

def features(y,v,prev,lo,hi,floor,ceiling):
    span=max(ceiling-floor,1.);return np.asarray([(y-floor)/span,v/8.,float(prev),span/300.,*np.stack(((lo-y)/150.,(hi-y)/150.,(hi-lo)/150.),axis=-1).ravel()],np.float32)

class ShipNet(nn.Module):
    def __init__(self):
        super().__init__();self.net=nn.Sequential(nn.Linear(FEATURES,128),nn.SiLU(),nn.Linear(128,128),nn.SiLU(),nn.Linear(128,1))
    def forward(self,x):return self.net(x)

def desired_velocity(y,lo,hi):
    # Receding-horizon bang-bang tracker. Estimate braking distance and anticipate upcoming corridor.
    centers=(lo+hi)/2
    # The nearest constraint determines feasible bounds; anticipate further constraints smoothly.
    target=float(np.dot(centers[:8],np.array([.07,.08,.10,.14,.19,.19,.15,.08])))
    target=float(np.clip(target,lo[0]+min(7,max(0,(hi[0]-lo[0])/2)),hi[0]-min(7,max(0,(hi[0]-lo[0])/2)))) if hi[0]>=lo[0] else float(centers[0])
    # Feedback law in raw GD velocity units. Slow down before reaching target.
    desired=float(np.clip((target-y)*.095,-5.6,6.5))
    return desired

def expert(y,v,lo,hi):return int(v<desired_velocity(y,lo,hi))

def action(model,obs,v):
    return int(v<float(model(torch.from_numpy(obs).unsqueeze(0)).item())*8.)

def load_ship(path):
    obj=torch.load(path,map_location='cpu',weights_only=True)
    if obj.get('format')!='calibrated_ship_v2':raise ValueError('Expected calibrated_ship_v2 checkpoint')
    model=ShipNet();model.load_state_dict(obj['model']);model.eval();return model
