"""Read-only DFHack snapshot transport. No game state is changed."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

BEGIN = 'DF_SIM_PROBE_BEGIN'
END = 'DF_SIM_PROBE_END'
TICKS_PER_YEAR = 403200

# These calls are documented in the installed 53.17-r1 Lua API; item and
# citizen calls were also checked against the running paused fortress.
LUA = (
    'local s={world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded(),'
    'fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState(),'
    'df_version=dfhack.getDFVersion(),dfhack_version=dfhack.getDFHackVersion(),'
    'unsupported={"path_accessibility","original_citizens_before_baseline",'
    '"ongoing_jobs","completed_job_history","job_start_finish_times",'
    '"workshop_subtypes","food_classification"}};'
    'if s.world and s.map and s.fort then '
      's.year=dfhack.world.ReadCurrentYear();s.year_tick=dfhack.world.ReadCurrentTick();'
      's.global_year_tick=df.global.cur_year_tick;'
      's.world_folder=dfhack.world.ReadWorldFolder();'
      's.citizens={};for _,u in ipairs(dfhack.units.getCitizens()) do '
        'table.insert(s.citizens,{id=u.id,alive=not dfhack.units.isDead(u)}) end;'
      's.unit_status={};for _,u in ipairs(df.global.world.units.all) do '
        'table.insert(s.unit_status,{id=u.id,alive=not dfhack.units.isDead(u)}) end;'
      's.items={};for _,i in ipairs(df.global.world.items.all) do '
        'local m=dfhack.matinfo.decode(i);local c=dfhack.items.getContainer(i);'
        'local n=#dfhack.items.getContainedItems(i);'
        'table.insert(s.items,{id=i.id,type=tostring(df.item_type[i:getType()]),'
          'subtype=i:getSubtype(),material=m and m:getToken() or "UNKNOWN",'
          'units=i:getStackSize(),forbidden=i.flags.forbid,in_job=i.flags.in_job,'
          'rotten=i.flags.rotten,container_id=c and c.id or nil,contained_stacks=n}) end;'
      's.orders={};for _,o in ipairs(df.global.world.manager_orders.all) do '
        'table.insert(s.orders,{id=o.id,job=tostring(df.job_type[o.job_type]),'
          'reaction=o.reaction_name,amount_left=o.amount_left,amount_total=o.amount_total}) end;'
      's.buildings={};for _,b in ipairs(df.global.world.buildings.all) do '
        'table.insert(s.buildings,{id=b.id,type=tostring(df.building_type[b:getType()]),'
          'build_stage=b:getBuildStage(),max_build_stage=b:getMaxBuildStage()}) end;'
    'end;'
    f'print[[{BEGIN}]];print(require[[json]].encode(s));print[[{END}]]'
)


def parse_probe(stdout, stderr='', returncode=0):
    combined = stdout + '\n' + stderr
    if returncode or 'stack traceback:' in combined or '(lua command):' in combined:
        raise RuntimeError('DFHack Lua error (read-only probe): ' + combined[-1500:])
    start = stdout.find(BEGIN)
    end = stdout.find(END, start + len(BEGIN)) if start >= 0 else -1
    if start < 0 or end < 0:
        raise ValueError('DFHack probe output lacks JSON markers: ' + stdout[-1000:])
    body = stdout[start + len(BEGIN):end].strip()
    obj, idx = json.JSONDecoder().raw_decode(body)
    if body[idx:].strip() or not isinstance(obj, dict):
        raise ValueError('Expected exactly one JSON object')
    for key in ('world', 'map', 'fort', 'paused'):
        if type(obj.get(key)) is not bool:
            raise ValueError('Probe schema mismatch: ' + key)
    if all(obj[k] for k in ('world', 'map', 'fort')):
        for key in ('year', 'year_tick', 'global_year_tick'):
            if type(obj.get(key)) is not int or obj[key] < 0:
                raise ValueError('Invalid game clock: ' + key)
        if obj['year_tick'] >= TICKS_PER_YEAR or obj['year_tick'] != obj['global_year_tick']:
            raise ValueError('Unverified year-relative game clock')
        if 'world_folder' in obj and not isinstance(obj['world_folder'], str):
            raise ValueError('Invalid world folder')
        if not isinstance(obj.get('citizens'), list) or not isinstance(obj.get('items'), list):
            raise ValueError('Missing citizen or item records')
        for group in ('orders', 'buildings'):
            if group in obj and not isinstance(obj[group], list):
                raise ValueError('Invalid ' + group)
        for group in ('citizens', 'unit_status'):
            if group in obj:
                seen = set()
                for unit in obj[group]:
                    if (type(unit.get('id')) is not int or unit['id'] in seen
                            or type(unit.get('alive')) is not bool):
                        raise ValueError('Invalid or duplicate unit status')
                    seen.add(unit['id'])
        ids = set()
        for item in obj['items']:
            if (type(item.get('id')) is not int or item['id'] in ids or
                    type(item.get('units')) is not int or item['units'] < 0 or
                    not isinstance(item.get('type'), str) or
                    not isinstance(item.get('material'), str) or
                    any(type(item.get(f)) is not bool for f in ('forbidden', 'in_job', 'rotten'))):
                raise ValueError('Invalid or duplicate item record')
            ids.add(item['id'])
            if item.get('container_id') is not None and type(item['container_id']) is not int:
                raise ValueError('Invalid container identifier')
            if type(item.get('contained_stacks', 0)) is not int or item.get('contained_stacks', 0) < 0:
                raise ValueError('Invalid container occupancy')
    return obj


def probe_game(df_root: str | Path, timeout=30):
    if not 0 < timeout <= 60:
        raise ValueError('timeout must be within (0, 60] seconds')
    root = Path(df_root).expanduser().resolve()
    exe = root / 'hack' / 'dfhack-run.exe'
    if not exe.is_file():
        raise FileNotFoundError(f'No DFHack executable found: {exe}')
    try:
        p = subprocess.run([str(exe), 'lua', LUA], cwd=root, capture_output=True,
                           text=True, encoding='utf-8', errors='replace',
                           timeout=timeout, check=False)
    except subprocess.TimeoutExpired as ex:
        raise TimeoutError(f'DFHack read-only probe timed out after {timeout}s') from ex
    return parse_probe(p.stdout, p.stderr, p.returncode)


def save_probe(df_root, out):
    x = probe_game(df_root)
    x.update(schema_version=1, source='real_dfhack_read_only',
             captured_at=datetime.now(timezone.utc).isoformat(),
             clock_basis='year_and_year_relative_tick')
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        raise FileExistsError(f'Snapshot already exists: {p}')
    p.write_text(json.dumps(x, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return x


def capture_named(df_root, name, out_dir='results/measurements'):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', name):
        raise ValueError('name must contain only letters, digits, _ or -')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = Path(out_dir) / f'{name}_{stamp}.json'
    return out, save_probe(df_root, out)
