"""Optional READ-ONLY data probe for a real, running DFHack fortress.

Not an automated game controller. Requires explicit `--df-root` and a user-run
DFHack 53.17-r1 game. Does not unpause, queue orders, or modify saves.
"""
from __future__ import annotations
import json
from pathlib import Path
import subprocess
import os

BEGIN='DF_SIM_PROBE_BEGIN'
END='DF_SIM_PROBE_END'
LUA=(
    'local s={world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded(),'
    'fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState()};'
    'if s.world and s.map and s.fort then '
      's.year=dfhack.world.ReadCurrentYear();'
      's.year_tick=dfhack.world.ReadCurrentTick();'
      's.citizens=#dfhack.units.getCitizens();'
      's.inventory={};'
      'for _,i in ipairs(df.global.world.items.all) do '
        'local t=tostring(df.item_type[i:getType()]);'
        'local x=s.inventory[t] or {stacks=0,total_units=0,unreserved_flag_units=0};'
        'local n=i:getStackSize();'
        'x.stacks=x.stacks+1;x.total_units=x.total_units+n;'
        'if not (i.flags.forbid or i.flags.in_job or i.flags.rotten) then '
          'x.unreserved_flag_units=x.unreserved_flag_units+n;'
        'end;'
        's.inventory[t]=x;'
      'end;'
    'end;'
    f'print[[{BEGIN}]]; print(require[[json]].encode(s)); print[[{END}]]'
)


def parse_probe(stdout, stderr='', returncode=0):
    combined=stdout+'\n'+stderr
    if returncode or 'stack traceback:' in combined or '(lua command):' in combined:
        raise RuntimeError('DFHack Lua error (read-only probe): '+combined[-1500:])
    start=stdout.find(BEGIN)
    end=stdout.find(END, start+len(BEGIN)) if start>=0 else -1
    if start<0 or end<0:raise ValueError('DFHack probe output lacks JSON markers: '+stdout[-1000:])
    body=stdout[start+len(BEGIN):end].strip()
    obj, idx=json.JSONDecoder().raw_decode(body)
    if body[idx:].strip() or not isinstance(obj,dict):raise ValueError('Expected exactly one JSON object')
    for key in ('world','map','fort','paused'):
        if not isinstance(obj.get(key),bool):raise ValueError('Probe schema mismatch: '+key)
    return obj


def probe_game(df_root: str | Path, timeout=30):
    root=Path(df_root).expanduser().resolve()
    exe=root/'hack'/'dfhack-run.exe'
    if not exe.is_file():raise FileNotFoundError(f'No DFHack executable found: {exe}')
    p=subprocess.run([str(exe),'lua',LUA],cwd=root,capture_output=True,text=True,
                     encoding='utf-8',errors='replace',timeout=timeout,check=False)
    return parse_probe(p.stdout,p.stderr,p.returncode)


def save_probe(df_root, out):
    x=probe_game(df_root)
    x['source']='real_dfhack_read_only';x['host']='local machine';x['reachability_verified']=False
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return x
