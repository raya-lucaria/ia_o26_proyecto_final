"""Predictive expert for flat, normal-size cube, normal speed (local levels only).
Discrete dynamic programming over wait (1 tick) or complete jump (103 ticks).
Physics fitted to level_D.csv; collision envelope is provisional, not GD's exact hitbox.
"""
from functools import lru_cache
import numpy as np

DX = 1.29825
JUMP_TICKS = 103
GROUND_Y = 105.0
GROUND_TOL = 2.0  # observed drift up to 1.10101 in flat-spike level F
HAZARD_Y_TOL = 1.0  # check world center, not relative to drifting player
# Measured: dy(1)=2.4669, dy(2)=4.8852, apex=63.8469.
PROFILE = np.maximum(0., 2.4912*np.arange(JUMP_TICKS+1)-.0243*np.arange(JUMP_TICKS+1)**2)
PROFILE[-1]=0.

class NoPlan(RuntimeError):
    pass

def plan_jumps(x, centers, *, half_width=18.5, clearance=22., dx=DX):
    """Return ground takeoff positions for a finite list of static ground spikes.
    A path is valid only in this approximate collision model. None = no path.
    Waiting and jumping are edges of a directed acyclic graph; solve backwards.
    """
    centers = np.asarray(sorted(set(centers)), dtype=float)
    centers = centers[centers >= x-half_width]
    if not len(centers): return []
    n = max(JUMP_TICKS, int(np.ceil((centers[-1]+half_width+2*dx-x)/dx))+1)
    xs=x+dx*np.arange(n+JUMP_TICKS+1)
    risk=(np.abs(xs[:,None]-centers[None,:]) <= half_width).any(axis=1)
    windows=np.lib.stride_tricks.sliding_window_view(risk,JUMP_TICKS+1)[:n+1]
    safe_jump=~(windows & (PROFILE[None,:]<clearance)).any(axis=1)
    # A jump crossing no spike is not useful in this restricted flat model.
    safe_jump &= windows.any(axis=1)
    # Choose fewest jumps; then prefer trajectories with more clearance.
    margin=np.where(windows, PROFILE[None,:]-clearance, np.inf).min(axis=1)
    cost=np.full(n+JUMP_TICKS+1,np.inf); cost[n:]=0.
    choice=np.zeros(n,dtype=np.int8)
    for i in range(n-1,-1,-1):
        if not risk[i] and not risk[i+1]: cost[i]=cost[i+1]
        if safe_jump[i]:
            v=1000.+ 30./(1.+max(0.,margin[i])) + cost[i+JUMP_TICKS]
            if v < cost[i]-1e-9: cost[i]=v; choice[i]=1
    if not np.isfinite(cost[0]): return None
    out=[]; i=0
    while i<n:
        if choice[i]: out.append(float(xs[i])); i+=JUMP_TICKS
        else: i+=1
    return out

class PredictiveExpert:
    def __init__(self, half_width=18.5, clearance=22.):
        self.half_width=half_width; self.clearance=clearance
        self.key=None; self.target=None; self.last_plan=[]
    def action(self,s):
        if s['mode']!='cubo' or s.get('mini') or s.get('dual') or s.get('upside_down') or abs(float(s['speed'])-.9)>.02:
            raise NoPlan('Only normal cube, normal speed, non-dual, normal gravity supported')
        if not s['on_ground']:
            self.key=None; return 0
        x=float(s['x']); y=float(s['y'])
        if abs(y-GROUND_Y)>GROUND_TOL: raise NoPlan(f'Non-flat ground: y={y}')
        centers=[]
        for ox,oy,w,h,k,sub in s.get('objects',[]):
            if k!=2:
                raise NoPlan(f'Unsupported object kind {k}; use spike-only levels')
            if abs(y+oy-GROUND_Y)>HAZARD_Y_TOL or abs(w-6)>1 or abs(h-12)>1 or sub!=2:
                raise NoPlan(f'Unsupported hazard geometry: {(ox,oy,w,h,k,sub)}')
            world=round(x+ox,2)
            # Origin object appears in all traces, without collision at x=0.
            if abs(world)<.1: continue
            if world>=x-self.half_width: centers.append(world)
        key=tuple(sorted(set(centers)))
        if key!=self.key or (self.target is not None and x>self.target+DX*.6):
            plan=plan_jumps(x,key,half_width=self.half_width,clearance=self.clearance)
            if plan is None: raise NoPlan(f'No feasible approximate path at x={x:.2f}; spikes={key}')
            self.key=key; self.last_plan=plan; self.target=plan[0] if plan else None
        if self.target is not None and x>=self.target-DX*.35:
            self.key=None; return 1
        return 0
