"""Experimental cube-prefix geometry planner / calibration probe.
Reads a real baseline CSV; no ML, no repo edits, no official-level automation.
Run only on the editable local copy used for the baseline.
"""
import argparse, csv, json, math, time
from pathlib import Path
import numpy as np

DX=1.29825
GROUND=105.
GRAVITY=.216
JUMP_V=10.964
DT=.225
HALF=15.
# Provisional collision envelopes, not exact Geometry Dash collision code.
HAZARD_PAD=15.5
HAZARD_CLEAR_PAD=16.
def read_geometry(path):
    objects=set(); lengths=set(); coverage=0.
    with path.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            s=json.loads(row["state_json"])
            lengths.add(float(s["level_length"]))
            # Only use full, non-truncated lookahead records.
            if len(s["objects"])<24: coverage=max(coverage,float(s["x"])+600)
            for dx,dy,w,h,k,sub in s["objects"]:
                objects.add((round(float(s["x"])+dx,1),round(float(s["y"])+dy,1),round(w,1),round(h,1),int(k),int(sub)))
    if len(lengths)!=1: raise ValueError("Baseline contains multiple level lengths")
    return sorted(objects),lengths.pop(),coverage

class Geometry:
    def __init__(self,objects,x0,goal):
        self.x0=x0; self.goal=goal
        self.n=int(math.ceil((goal-x0)/DX))
        self.x=x0+DX*np.arange(self.n+250)
        self.haz=[];self.sol=[]
        for x,y,w,h,k,sub in objects:
            if x<.1 or x-HALF-w/2>goal+DX or x+HALF+w/2<x0: continue
            if k==2 and sub==2:
                self.haz.append((x,y,w,h))
            elif k==1:
                self.sol.append((x,y,w,h))
            elif k==6 and sub==20 and y-h/2>GROUND+65+HALF:
                # Observed high objects at x=135; no effect established.
                # If they affect live physics the probe records divergence.
                print("High portal/modifier ignored experimentally:",(x,y,w,h,k,sub))
            else: raise ValueError(f"Unsupported object in prefix: {(x,y,w,h,k,sub)}")
        self.haz_at=[[] for _ in self.x]
        self.sol_at=[[] for _ in self.x]
        for x,y,w,h in self.haz:
            for i in np.flatnonzero(np.abs(self.x-x)<=w/2+HAZARD_PAD):
                self.haz_at[i].append((y-h/2-HAZARD_CLEAR_PAD,y+h/2+HAZARD_CLEAR_PAD))
        for x,y,w,h in self.sol:
            for i in np.flatnonzero(np.abs(self.x-x)<w/2+HALF-1e-5):
                self.sol_at[i].append((y-h/2,y+h/2))
        self.heights=sorted({GROUND,*[y+h/2+HALF for x,y,w,h in self.sol]})
    def supports(self,i,y):
        return abs(y-GROUND)<1e-5 or any(abs(y-top-HALF)<1e-5 for _,top in self.sol_at[i])
    def safe(self,i,y):
        if any(lo<y<hi for lo,hi in self.haz_at[i]):return False
        if any(y+HALF>bottom+1e-4 and y-HALF<top-1e-4 for bottom,top in self.sol_at[i]):return False
        return True
    def advance(self,i,y,v,ground,a):
        """Discrete center-coordinate physics. Returns next y,v,ground or None (collision)."""
        if ground and a:
            v=JUMP_V; ny=y+DT*v
        elif ground:
            if self.supports(i+1,y):
                return (y,0.,True) if self.safe(i+1,y) else None
            # Fall on leaving a surface. Timing is provisional.
            v=-GRAVITY;ny=y+DT*v
        else:
            v-=GRAVITY;ny=y+DT*v
        if v<=0:
            tops=[GROUND]+[top+HALF for _,top in self.sol_at[i+1]]
            land=[t for t in tops if ny<=t+1e-7 and t<=y+1e-7]
            if land:
                ny=max(land);v=0.
                return (ny,v,True) if self.safe(i+1,ny) else None
        return (ny,v,False) if self.safe(i+1,ny) else None
    def edge(self,i,y,a):
        # A wait or jump followed by forced release until next decision on ground.
        states=[];v=0.;ground=True
        for j in range(i,self.n):
            nxt=self.advance(j,y,v,ground,a if j==i else 0)
            if nxt is None:return None
            y,v,ground=nxt;states.append((y,v,ground))
            if ground or j+1==self.n:return j+1,states
            if j-i>220:return None
        return None
    def plan(self,y0):
        if not self.supports(0,y0) or not self.safe(0,y0):return None
        # DP over (horizontal tick, supporting height), with airborne macro-edges.
        cost={}; choice={}
        for i in range(self.n-1,-1,-1):
            for y in self.heights:
                if not self.supports(i,y) or not self.safe(i,y):continue
                best=math.inf
                for a in (0,1):
                    edge=self.edge(i,y,a)
                    if edge is None:continue
                    j,states=edge;end_y=states[-1][0]
                    margins=[]
                    for k,(ny,_,_) in enumerate(states,1):
                        for lo,hi in self.haz_at[i+k]:
                            margins.append(max(lo-ny,ny-hi))
                    # Minimize jumps, then favor clearance rather than barely safe edges.
                    penalty=30./(1.+max(0.,min(margins))) if margins else 0.
                    c=(0. if j==self.n else cost.get((j,end_y),math.inf)) + 1000*a + penalty
                    if c<best:
                        best=c;choice[(i,y)]=(a,j,states)
                if math.isfinite(best):cost[(i,y)]=best
        i=0;y=min(self.heights,key=lambda h:abs(h-y0))
        if abs(y-y0)>1e-5 or (i,y) not in cost:return None
        out=[]
        while i<self.n:
            a,j,states=choice[(i,y)]
            for k,(ny,nv,ng) in enumerate(states):
                out.append((a if k==0 else 0,float(self.x[i+k+1]),ny,nv,ng))
            i=j;y=states[-1][0]
        return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--goal-x",type=float,default=1850.)
    p.add_argument("--output",type=Path)
    p.add_argument("--episodes",type=int,default=3)
    p.add_argument("--plan-only",action="store_true")
    p.add_argument("--port",type=int,default=5555)
    args=p.parse_args()
    objects,length,coverage=read_geometry(args.baseline)
    if not 10<args.goal_x<min(length,coverage-60):p.error(f"goal must lie within observed prefix (coverage estimate {coverage:.1f})")
    if args.episodes<1:p.error("episodes must be positive")
    geom=Geometry(objects,DX,args.goal_x);plan=geom.plan(GROUND)
    print(f"Baseline length={length:g}; approximate coverage={coverage:.1f}; goal={args.goal_x:g}")
    print(f"Geometry: {len(geom.haz)} hazards, {len(geom.sol)} solid objects")
    if plan is None:raise SystemExit("NO_PLAN: no path in approximate geometry; not evidence of impossibility in GD")
    print("Predicted jumps:",[round(x-DX,2) for a,x,y,v,g in plan if a])
    print("Predicted grounded heights:",sorted({y for a,x,y,v,g in plan if g}))
    if args.plan_only:return
    # Compute the entire plan before opening TCP. Never run the DP during a live attempt.
    if args.output is None:p.error("--output required for live probe")
    from gd_session import StrictSession
    args.output.parent.mkdir(parents=True,exist_ok=True)
    fields=["episode","step","x","y","action","next_x","next_y","pred_x","pred_y","pred_ground","next_ground","error_y","error_x","delta_x","step_elapsed_ms","outcome","state_json","next_state_json"]
    with args.output.open("x",encoding="utf-8",newline="") as f, StrictSession(port=args.port,timeout=10) as session:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for ep in range(1,args.episodes+1):
            s=session.reset()
            if abs(float(s["level_length"])-length)>1 or abs(float(s["x"]))>1:raise RuntimeError("Wrong level or start; use same local level")
            for _ in range(10):
                if s["on_ground"] and float(s["x"])>0:break
                s=session.step(0)
                if s["dead"] or s["won"]:raise RuntimeError("Unexpected terminal during start")
            if not s["on_ground"] or abs(float(s["y"])-GROUND)>.1:raise RuntimeError("Unexpected initial physics")
            x0=float(s["x"])
            if abs(x0-DX) > 0.05:
                raise RuntimeError(f"Unexpected start grid: x={x0:.6f}, expected {DX:.6f}; stop and inspect startup timing")
            # The precomputed grid is aligned to the first moving tick.
            # Do not replan, sleep or do heavy work while the bridge is waiting.
            print(f"EP {ep}: using precomputed plan, start x={x0:.6f}",flush=True)
            for idx,(a,px,py,pv,pg) in enumerate(plan):
                if s["mode"]!="cubo" or s["mini"] or s["dual"] or s["upside_down"] or abs(float(s["speed"])-.9)>.02:raise RuntimeError("Unexpected player mode/speed")
                started=time.perf_counter()
                nxt=session.step(a)
                elapsed_ms=1000*(time.perf_counter()-started)
                ex=float(nxt["x"])-px;ey=float(nxt["y"])-py
                outcome=("DEAD" if nxt["dead"] else "WIN" if nxt["won"] else
                         "DIVERGED" if abs(ex)>2 or abs(ey)>4 or (a and not s["on_ground"]) else
                         "PREFIX_OK" if float(nxt["x"])>=args.goal_x else
                         "PLAN_END" if idx==len(plan)-1 else "")
                writer.writerow(dict(episode=ep,step=s["step"],x=s["x"],y=s["y"],action=a,next_x=nxt["x"],next_y=nxt["y"],pred_x=px,pred_y=py,pred_ground=pg,next_ground=nxt["on_ground"],error_y=ey,error_x=ex,delta_x=float(nxt["x"])-float(s["x"]),step_elapsed_ms=round(elapsed_ms,3),outcome=outcome,state_json=json.dumps(s,separators=(",",":")),next_state_json=json.dumps(nxt,separators=(",",":"))))
                s=nxt
                if outcome:
                    print(f"EP {ep}: {outcome} x={float(s['x']):.2f} y={float(s['y']):.2f} predicted_y={py:.2f} error_x={ex:.3f} error_y={ey:.3f}",flush=True)
                    break
            else: print(f"EP {ep}: plan ended x={float(s['x']):.2f}",flush=True)
            f.flush()
    print("CSV:",args.output)
if __name__=="__main__":main()
