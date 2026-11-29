"""Run the shared C# MiniZero core with .NET 8 or the installed Unity compiler/Mono."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def main():
    dotnet = shutil.which('dotnet')
    if dotnet:
        return subprocess.call([dotnet, 'run', '--project', str(Path(__file__).with_name('MiniZero.csproj')), '--', *sys.argv[1:]], cwd=ROOT)
    candidates = [Path(os.environ['UNITY_EDITOR']).resolve().parents[1] / 'Resources/Scripting'] if 'UNITY_EDITOR' in os.environ else []
    candidates += [Path('/Applications/Unity/Unity-6000.3.18f1/Unity.app/Contents/Resources/Scripting'), Path('/Applications/Unity/Hub/Editor/6000.3.18f1/Unity.app/Contents/Resources/Scripting')]
    scripting = next((p for p in candidates if (p / 'DotNetSdkRoslyn/csc.dll').is_file()), None)
    if scripting is None:
        raise SystemExit('Install .NET 8 or set UNITY_EDITOR to the Unity executable (Contents/MacOS/Unity).')
    refs = scripting / 'MonoBleedingEdge/lib/mono/unityjit-macos'
    sources = [ROOT / 'Assets/GangFight/Runtime/FighterCommand.cs']
    sources += [ROOT / 'Assets/GangFight/Runtime/MiniZero' / f'{name}.cs' for name in ('DuelModel', 'PolicyValueNetwork', 'SimultaneousSearch', 'JointActionSearch', 'TemperatureNetwork', 'AlbatrossModel')]
    sources += [Path(__file__).with_name('MiniZeroRunner.cs')]
    with tempfile.TemporaryDirectory(prefix='gangfight-minizero-') as folder:
        target = Path(folder) / 'MiniZero.exe'
        subprocess.run([str(scripting / 'NetCoreRuntime/dotnet'), str(scripting / 'DotNetSdkRoslyn/csc.dll'), '-nologo', '-noconfig', '-nostdlib', '-optimize+', f'-out:{target}',
                        *[f'-r:{refs / dll}' for dll in ('mscorlib.dll', 'System.dll', 'System.Core.dll', 'Facades/netstandard.dll')], *map(str, sources)], check=True, cwd=ROOT)
        return subprocess.call([str(scripting / 'MonoBleedingEdge/bin/mono'), str(target), *sys.argv[1:]], cwd=ROOT)


if __name__ == '__main__':
    raise SystemExit(main())
