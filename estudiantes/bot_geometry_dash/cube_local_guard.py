"""Optional local model-based veto/last-chance guard for the learned normal-cube policy.
No absolute-level lookup; only current bridge lookahead. Not a guarantee of safety.
"""
from stereo_geometry_probe_v2 import Geometry,DX,GROUND
import numpy as np

def guarded_action(s,proposal):
    if not s['on_ground']:return 0,'air'
    x=float(s['x']);y=float(s['y']);raw=s.get('objects',[])
    # Only use static geometry and enough visible range for an entire normal jump.
    if len(raw)>=24 and max(float(o[0]) for o in raw)<185:return proposal,'limited_view'
    near=[o for o in raw if -45<=float(o[0])<=185]
    # Observed normal yellow pad subtype 8 gives v=16 with no press. When a pad on the
    # current surface is immediately ahead, let it activate instead of jumping over it.
    pads=[o for o in near if int(o[4])==5 and int(o[5])==8 and 0<float(o[0])<=70 and abs(float(o[1])+13)<3]
    if pads:
        pad=min(pads,key=lambda o:o[0]);trigger=max(0,float(pad[0])-float(pad[2])/2-15)
        blocked=any(int(o[4]) in (1,2) and float(o[0])+float(o[2])/2>0 and float(o[0])-float(o[2])/2-15<=trigger+3 and abs(float(o[1]))<20 for o in near)
        if not blocked and proposal:return 0,'pad_veto'
        if not blocked:return 0,'pad_wait'
    if any(int(o[4]) in (3,4,5) or (int(o[4])==6 and int(o[5])!=20) for o in near):return proposal,'unsupported_geometry' 
    if not any(int(o[4]) in (1,2) and 0<float(o[0])<165 and abs(float(o[1]))<85 for o in near):return proposal,'clear'
    objs=[(x+dx,y+dy,w,h,int(k),int(sub)) for dx,dy,w,h,k,sub in raw if int(k) in (1,2) and x+dx>.1]
    try:g=Geometry(objs,x,x+185)
    except ValueError:return proposal,'unsupported_geometry'
    sy=min(g.heights,key=lambda h:abs(h-y))
    if abs(sy-y)>1.5 or not g.supports(0,sy) or not g.safe(0,sy):return proposal,'state_mismatch'
    jump=g.edge(0,sy,1);wait=g.edge(0,sy,0)
    if jump is None and wait is not None and proposal:return 0,'veto'
    if jump is not None and wait is None and not proposal:return 1,'last_chance'
    # If waiting one tick would remove the viable jump and walking into a collision is unavoidable
    # on the same supporting surface, use the current viable jump. Never force an unsafe jump.
    if jump is not None and wait is not None and not proposal and wait[0]==1 and wait[1][-1][2]:
        ny=wait[1][-1][0]
        if g.edge(1,ny,1) is None:
            # Inspect subsequent ground states; a later valid jump or safe drop defeats the claim.
            j=1;safe_later=False;blocked=False
            while j<min(g.n,125):
                if g.edge(j,ny,1) is not None:safe_later=True;break
                w=g.edge(j,ny,0)
                if w is None:blocked=True;break
                if w[0]!=j+1 or abs(w[1][-1][0]-ny)>1e-5:safe_later=True;break
                j=w[0]
            if blocked and not safe_later:return 1,'last_chance'
    return proposal,'policy'
