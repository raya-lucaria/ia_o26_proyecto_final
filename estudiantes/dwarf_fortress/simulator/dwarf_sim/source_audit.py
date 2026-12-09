"""Read-only inspection of user-supplied DFHack archives; never executes binaries.

Does not extract or copy any DLL or executable into the simulator distribution.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import struct
import zipfile

DOC_FILES = (
    'hack/docs/docs/changelogs/news.txt',
    'hack/docs/docs/tools/workorder.txt',
    'hack/docs/docs/dev/Lua API.txt',
    'hack/scripts/workorder.lua',
)


def inspect_executable_metadata(exe: str | Path) -> dict:
    with Path(exe).open('rb') as f:
        header = f.read(64)
        if len(header) != 64 or header[:2] != b'MZ':
            raise ValueError('Not a Windows PE executable (MZ missing)')
        offset = struct.unpack('<I', header[60:64])[0]
        if offset > 10_000_000:
            raise ValueError('Invalid PE offset')
        f.seek(offset)
        pe = f.read(24)
        if len(pe) != 24 or pe[:4] != b'PE\0\0':
            raise ValueError('Invalid PE signature')
    arch = {0x8664:'x86-64', 0x14c:'x86-32', 0xaa64:'ARM64'}.get(struct.unpack('<H',pe[4:6])[0], 'other')
    return {'format':'PE','arch':arch,'executed':False,'note':'Binary headers alone do not establish gameplay mechanics or the live DFHack version.'}


def inspect_archive(path: str | Path, exe: str | Path | None=None) -> dict:
    with zipfile.ZipFile(path) as z:
        names=set(z.namelist())
        missing=[p for p in DOC_FILES if p not in names]
        if missing:raise ValueError(f'Missing expected DFHack documentation: {missing}')
        news=z.read(DOC_FILES[0]).decode('utf-8',errors='replace')
        workdoc=z.read(DOC_FILES[1]).decode('utf-8',errors='replace')
        api=z.read(DOC_FILES[2]).decode('utf-8',errors='replace')
        script=z.read(DOC_FILES[3]).decode('utf-8',errors='replace')
        head=news.splitlines()[0].strip()
        result={
            'archive_version_label':head,
            'is_expected_version':head=='DFHack 53.17-r1',
            'has_dfhack_run_windows': 'hack/dfhack-run.exe' in names,
            'documented_apis':{
                'read_pause':'dfhack.world.ReadPauseState()' in api,
                'set_pause':'dfhack.world.SetPauseState(paused)' in api,
                'get_citizens':'dfhack.units.getCitizens(' in api,
                'year_relative_tick':'dfhack.world.ReadCurrentTick()' in api,
                'bounded_timeout':'dfhack.timeout(time,mode,callback)' in api,
                'workorder_simple':'workorder <jobtype> [<amount>]' in workdoc,
                'workorder_json':'workorder <json>' in workdoc,
                'custom_reaction':'order.reaction_name = it["reaction"]' in script,
            },
            'source_sha256':{p:hashlib.sha256(z.read(p)).hexdigest() for p in DOC_FILES},
            'full_game_data_raws_present':any(n.startswith('data/vanilla/') for n in names),
            'binary_or_game_executed':False,
            'caveat':'These verify API documentation, not actual game behavior, item dynamics, mortality or reproducibility.',
        }
    if exe is not None:result['game_executable_metadata']=inspect_executable_metadata(exe)
    return result


def write_audit(archive, out, exe=None):
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True)
    result=inspect_archive(archive,exe=exe)
    p.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
