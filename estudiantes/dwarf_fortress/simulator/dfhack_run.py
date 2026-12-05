"""Convenience launcher for the *simulator* allow-listed DFHack-style commands.
Example: py dfhack_run.py lua 'print(#dfhack.units.getCitizens())'
This does NOT run or replace dfhack-run.exe.
"""
import sys
from dwarf_sim.__main__ import main
if __name__=="__main__":sys.exit(main(["dfhack-run",*sys.argv[1:]]))
