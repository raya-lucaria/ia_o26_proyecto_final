"""Strict subset of the DFHack *command vocabulary*, not a Lua interpreter.

The outer executable differs: `python -m dwarf_sim dfhack-run <command>`.
Within the subset, existing `lua 'print(...)'` and `workorder MakeBarrel 1`
expressions work against a persisted *simulator* state, not a real game.
"""
import json
import os
from pathlib import Path
import re
from .config import make_config
from .engine import SurvivalSimulator
from .constants import TICKS_PER_DAY

SUPPORTED = [
    'help', 'start', 'status', 'tick N (whole days: N multiple of 1200)',
    'workorder MakeBarrel N',
    'workorder CustomReaction BREW_DRINK_FROM_PLANT N',
    'lua "print(2+2)"',
    'lua "print(#dfhack.units.getCitizens())"',
    'lua "print(dfhack.isWorldLoaded(), dfhack.isMapLoaded(), dfhack.world.isFortressMode())"',
    'lua "dfhack.world.SetPauseState(true|false)"',
    'lua "print(dfhack.world.ReadPauseState())"',
    'lua "print(#df.global.world.manager_orders.all)"',
    'lua "print(dfhack.world.ReadCurrentTick())"',
    'lua "print(dfhack.world.ReadCurrentYear())"',
    'lua "dfhack.run_script(\"workorder\",\"MakeBarrel\",\"1\")"',
    'lua "print(df.global.cur_year, df.global.cur_year_tick)"',
    'lua "print(df.global.world.frame_counter)"',
    'lua "print(require[[json]].encode(dfhack_sim_observe()))"',
]


def _save_or_finish(sim,state):
    sim.save(state)
    if sim.terminated or sim.truncated:
        from .runner import export_run
        out=state.parent / "session_reports" / state.stem
        export_run(sim,out,policy_name="manual_dfhack_compat")
        print(f"FINAL REPORT: {out / 'report.json'}")

def run_compat(argv,*,state_path=None):
    state=Path(state_path or os.environ.get("DWARF_SIM_STATE",".dwarf_sim_session.json"))
    if not argv or argv[0] in ("help","--help","-h"):
        print("SIMULATOR COMMAND SUBSET (not real DFHack; no arbitrary Lua):")
        for line in SUPPORTED:print("  "+line)
        print(f"STATE: {state}")
        return 0
    verb=argv[0].lower()
    if verb=="start":
        if len(argv)>2:raise ValueError("usage: dfhack-run start [scenario]")
        sim=SurvivalSimulator(make_config(argv[1] if len(argv)>1 else "convenient"))
        sim.save(state)
        print(json.dumps({"state":str(state),"time":sim.observe()["time"],"population":sim.observe()["population"]["alive"]}))
        return 0
    if not state.exists():raise FileNotFoundError(f"No simulator session. Run 'dfhack-run start convenient' first (state: {state}).")
    sim=SurvivalSimulator.load(state)
    if verb=="status":
        print(json.dumps(sim.observe(),indent=2));return 0
    if verb=="tick":
        if len(argv)!=2:raise ValueError("usage: dfhack-run tick N")
        n=int(argv[1]);sim.advance_ticks(n);_save_or_finish(sim,state)
        print(json.dumps({"advanced_days":n//TICKS_PER_DAY,"day":sim.day,"ticks":sim.ticks,
                          "terminated":sim.terminated,"truncated":sim.truncated}))
        return 0
    if verb=="workorder":
        if len(argv)==3 and argv[1].lower()=="makebarrel":
            res=sim.apply_action({"type":"MAKE_BARREL","quantity":int(argv[2])})
        elif len(argv)==4 and argv[1].lower()=="customreaction" and argv[2]=="BREW_DRINK_FROM_PLANT":
            res=sim.apply_action({"type":"BREW","quantity":int(argv[3])})
        elif len(argv)==2 and argv[1].lstrip().startswith('{'):
            order=json.loads(argv[1])
            if not isinstance(order,dict):raise ValueError('Expected JSON workorder object')
            job=order.get('job')
            qty=int(order.get('amount_total',1))
            if job=='MakeBarrel':kind='MAKE_BARREL'
            elif job=='CustomReaction' and order.get('reaction')=='BREW_DRINK_FROM_PLANT':kind='BREW'
            else:raise ValueError('Unsupported JSON workorder job/reaction')
            res=sim.apply_action({'type':kind,'quantity':qty})
        else:raise ValueError("Unsupported workorder; run 'dfhack-run help'")
        sim.save(state);print(json.dumps(res));return 0 if res["accepted"] else 2
    if verb=="lua":
        if len(argv)!=2:raise ValueError("lua accepts exactly one supported expression")
        s=argv[1].strip()
        # A deliberate allow-list: no evaluation or execution of arbitrary Lua or Python.
        patterns={
            "print(2+2)":lambda:print(4),
            "print(#dfhack.units.getCitizens())":lambda:print(sim.observe()["population"]["alive"]),
            "print(dfhack.isWorldLoaded())":lambda:print('true'),
            "print(dfhack.isMapLoaded())":lambda:print('true'),
            "print(dfhack.world.isFortressMode())":lambda:print('true'),
            "print(dfhack.isWorldLoaded(), dfhack.isMapLoaded(), dfhack.world.isFortressMode())":lambda:print("true true true"),
            "print(dfhack.world.ReadPauseState())":lambda:print(str(sim.paused).lower()),
            "print(#df.global.world.manager_orders.all)":lambda:print(len(sim._queued_jobs())+len(sim._running_jobs())),
            "print(df.global.cur_year, df.global.cur_year_tick)":lambda:print(sim.observe()["time"]["year"],sim.observe()["time"]["year_tick"]),
            "print(df.global.world.frame_counter)":lambda:print(sim.observe()["time"]["year_tick"]),
            "print(dfhack.world.ReadCurrentTick())":lambda:print(sim.observe()["time"]["year_tick"]),
            "print(dfhack.world.ReadCurrentYear())":lambda:print(sim.observe()["time"]["year"]),
            "print(require[[json]].encode(dfhack_sim_observe()))":lambda:print(json.dumps(sim.observe()))
        }
        if s in patterns:patterns[s]();return 0
        # Match a narrowly specified DFHack command, without evaluating Lua code.
        m_order=re.fullmatch(r'dfhack\.run_script\(\s*[\"\']workorder[\"\']\s*,\s*[\"\']MakeBarrel[\"\']\s*,\s*[\"\'](\d+)[\"\']\s*\)',s)
        if m_order:
            res=sim.apply_action({'type':'MAKE_BARREL','quantity':int(m_order.group(1))})
            sim.save(state);print(json.dumps(res))
            return 0 if res['accepted'] else 2
        m=re.fullmatch(r"dfhack\.world\.SetPauseState\((true|false)\)",s)
        if m:
            sim.paused=m.group(1)=="true"
            sim.save(state)
            print(str(sim.paused).lower())
            return 0
        raise ValueError("Only allow-listed simulator Lua expressions are supported; arbitrary Lua cannot be emulated.")
    raise ValueError(f"Unsupported simulator dfhack-run command: {verb}")
