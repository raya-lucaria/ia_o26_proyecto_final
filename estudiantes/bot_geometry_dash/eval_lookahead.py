"""Receding-horizon cube planner + learned cube/ship. Local editable offline levels only.
Same arguments as eval_multimode.py; pass --guard to activate planning.
"""
import math,time
from stereo_geometry_probe_v2 import Geometry,DX,GROUND
from cube_local_guard import guarded_action as legacy
import eval_multimode

class Lookahead:
    def __init__(self): self.cache=None; self.stats={}
    def build(self,s):
        x,y=float(s['x']),float(s['y']);raw=s.get('objects',[])
        horizon=420.
        if len(raw)>=24: horizon=min(horizon,max(float(o[0]) for o in raw)-35.)
        # No invented physics for pads/orbs/portals. Stop before their interaction area.
        for dx,dy,w,h,k,sub in raw:
            if int(k) not in (1,2) and not (int(k)==6 and int(sub)==20 and abs(dy)>90):
                if dx+w/2>=-15: horizon=min(horizon,dx-w/2-35.)
        if horizon<180 or not any(int(o[4]) in (1,2) and -20<o[0]<min(185,horizon) for o in raw):return None
        objs=[(x+dx,y+dy,w,h,int(k),int(sub)) for dx,dy,w,h,k,sub in raw if int(k) in (1,2) and x+dx>.1]
        if any(o[4]==2 and o[5]!=2 for o in objs):return None
        g=Geometry(objs,x,x+horizon);cost={};opts={};started=time.monotonic()
        for i in range(g.n-1,-1,-1):
            if time.monotonic()-started>1.5:return None
            for h in g.heights:
                if not g.supports(i,h) or not g.safe(i,h):continue
                cs=[]
                for a in (0,1):
                    e=g.edge(i,h,a)
                    cs.append(math.inf if e is None else a+(0 if e[0]==g.n else cost.get((e[0],e[1][-1][0]),math.inf)))
                m=min(cs)
                if math.isfinite(m):cost[i,h]=m;opts[i,h]=(cs[0]==m,cs[1]==m)
        # Keep the proposal within an interior part of an optimal jump window.
        windows={}
        for h in g.heights:
            i=0
            while i<g.n:
                if not opts.get((i,h),(False,False))[1]:i+=1;continue
                j=i+1
                while j<g.n and opts.get((j,h),(False,False))[1]:j+=1
                for k in range(i,j):windows[k,h]=(i,j)
                i=j
        return (s.get('attempt_id'),x,g,opts,windows)
    def __call__(self,s,proposal):
        if not s['on_ground']:return 0,'air'
        x,y=float(s['x']),float(s['y'])
        # Preserve previous verified experimental pad handling and skip close unsupported objects.
        if any(int(o[4]) in (3,4,5) and -35<o[0]<185 for o in s.get('objects',[])):
            self.cache=None;return legacy(s,proposal)
        c=self.cache
        if c is None or c[0]!=s.get('attempt_id') or not 0<=x-c[1]<=55 or abs((x-c[1])/DX-round((x-c[1])/DX))>.25:
            try:c=self.build(s)
            except (ValueError,OverflowError):c=None
            self.cache=c
        if c is None:return legacy(s,proposal)
        _,x0,g,opts,windows=c;i=round((x-x0)/DX);h=min(g.heights,key=lambda z:abs(z-y))
        if abs(h-y)>1.5 or (i,h) not in opts:
            self.cache=None;return legacy(s,proposal)
        wait,jump=opts[i,h];a=proposal
        if not jump:a=0
        elif not wait:a=1
        else:
            start,end=windows[i,h];span=end-start
            if span>=4:
                frac=(i-start)/max(1,span-1)
                if frac<.25:a=0
                elif frac>=.60:a=1
        # One-step original guard still checks immediate collision and pad logic.
        a,why=legacy(s,a)
        if a!=proposal:return a,'last_chance' if a else ('pad_veto' if why=='pad_veto' else 'veto')
        return a,'policy'

if __name__=='__main__':
    eval_multimode.guarded_action=Lookahead()
    eval_multimode.main()
