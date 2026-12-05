import io
import json
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from dwarf_sim.real_probe import BEGIN, END, parse_probe
from dwarf_sim.source_audit import inspect_archive, inspect_executable_metadata
from dwarf_sim.compat import run_compat
from dwarf_sim.engine import SurvivalSimulator
from contextlib import redirect_stdout


class SourceAuditTests(unittest.TestCase):
    def test_architecture_headers_without_execution(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'game.exe'
            header=bytearray(64);header[:2]=b'MZ';header[60:64]=struct.pack('<I',128)
            p.write_bytes(bytes(header)+b'\x00'*64+b'PE\x00\x00'+struct.pack('<H',0x8664)+b'\x00'*18)
            result=inspect_executable_metadata(p)
            self.assertEqual(result['arch'],'x86-64')
            self.assertFalse(result['executed'])

    def test_audit_uses_archive_contents_not_file_name(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'anything.zip'
            docs={
                'hack/docs/docs/changelogs/news.txt':'DFHack 53.17-r1\n',
                'hack/docs/docs/tools/workorder.txt':'workorder <jobtype> [<amount>] workorder <json>',
                'hack/docs/docs/dev/Lua API.txt':('dfhack.world.ReadPauseState() dfhack.world.SetPauseState(paused) '
                      'dfhack.world.ReadCurrentTick() dfhack.units.getCitizens() dfhack.timeout(time,mode,callback)'),
                'hack/scripts/workorder.lua':'order.reaction_name = it["reaction"]',
                'hack/dfhack-run.exe':'NOT-EXECUTED',
            }
            with zipfile.ZipFile(p,'w') as z:
                for name,txt in docs.items():z.writestr(name,txt)
            x=inspect_archive(p)
            self.assertEqual(x['archive_version_label'],'DFHack 53.17-r1')
            self.assertTrue(all(x['documented_apis'].values()))
            self.assertFalse(x['binary_or_game_executed'])


class ProbeTests(unittest.TestCase):
    def test_multiline_output_noise_and_shape(self):
        sample={'world':True,'map':True,'fort':True,'paused':True,'year':5,
                'year_tick':1280,'citizens':7,'inventory':{'DRINK':{'stacks':2,'total_units':10,'unreserved_flag_units':10}}}
        blob='preamble\n'+BEGIN+'\n'+json.dumps(sample,indent=2)+'\n'+END+'\n'
        self.assertEqual(parse_probe(blob),sample)

    def test_lua_error_even_success_exit(self):
        with self.assertRaises(RuntimeError):parse_probe('stack traceback:\n',returncode=0)

    def test_reject_missing_markers(self):
        with self.assertRaises(ValueError):parse_probe('nothing useful')


class RealCommandVocabularyTests(unittest.TestCase):
    def test_workorder_json_and_run_script_alias(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'session.json'
            def call(*args):
                with redirect_stdout(io.StringIO()):return run_compat(list(args),state_path=p)
            self.assertEqual(call('start','convenient'),0)
            self.assertEqual(call('lua','dfhack.run_script("workorder","MakeBarrel","2")'),0)
            self.assertEqual(call('workorder','{"job":"CustomReaction","reaction":"BREW_DRINK_FROM_PLANT","amount_total":1}'),0)
            s=SurvivalSimulator.load(p)
            self.assertEqual(len(s.jobs),3)
            self.assertEqual(call('lua','print(dfhack.world.ReadCurrentTick())'),0)
            self.assertEqual(call('lua','print(dfhack.world.ReadCurrentYear())'),0)

    def test_denies_code_injection(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'session.json'
            with redirect_stdout(io.StringIO()):run_compat(['start'],state_path=p)
            with self.assertRaises(ValueError):
                run_compat(['lua','dfhack.run_script("workorder","MakeBarrel","1");os.execute("malware")'],state_path=p)

if __name__=='__main__':unittest.main()
