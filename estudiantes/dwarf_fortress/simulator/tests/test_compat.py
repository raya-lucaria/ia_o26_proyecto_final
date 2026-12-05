import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from dwarf_sim.compat import run_compat
from dwarf_sim.engine import SurvivalSimulator

class TestCompat(unittest.TestCase):
    def test_known_commands_and_persistence(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"sim.json"
            def call(*a):
                s=io.StringIO()
                with redirect_stdout(s): code=run_compat(list(a),state_path=file)
                return code,s.getvalue()
            self.assertEqual(call("start","convenient")[0],0)
            self.assertIn("7",call("lua","print(#dfhack.units.getCitizens())")[1])
            self.assertIn("4",call("lua","print(2+2)")[1])
            self.assertIn("true true true",call("lua","print(dfhack.isWorldLoaded(), dfhack.isMapLoaded(), dfhack.world.isFortressMode())")[1])
            self.assertIn("false",call("lua","dfhack.world.SetPauseState(false)")[1])
            self.assertIn("false",call("lua","print(dfhack.world.ReadPauseState())")[1])
            self.assertEqual(call("workorder","MakeBarrel","1")[0],0)
            self.assertIn("1200",call("tick","1200")[1])
            loaded=SurvivalSimulator.load(file)
            self.assertEqual(loaded.day,1)
            self.assertFalse(loaded.paused)

    def test_unknown_lua_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"sim.json"
            run_compat(["start"],state_path=f)
            with self.assertRaises(ValueError):run_compat(["lua","os.execute('bad')"],state_path=f)

if __name__=="__main__":unittest.main()
