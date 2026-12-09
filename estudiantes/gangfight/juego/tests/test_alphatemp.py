import json
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
SDK=Path('/Applications/Unity/Unity-6000.3.18f1/Unity.app/Contents/Resources/Scripting')
class AlphaTempTests(unittest.TestCase):
    @unittest.skipUnless((SDK/'NetCoreRuntime/dotnet').exists(),'Unity bundled C# compiler unavailable')
    def test_actual_parser_and_selected_weight_contract(self):
        core=SDK/'NetCoreRuntime/shared/Microsoft.NETCore.App/6.0.21'
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);source=tmp/'Check.cs';source.write_text((ROOT/'tests/fixtures/AlphaTempChecks.cs.txt').read_text())
            sources=['RunOptions.cs','ModelRoles.cs','FighterCommand.cs','MiniZero/DuelModel.cs','MiniZero/PolicyValueNetwork.cs','MiniZero/FinishingControl.cs','MiniZero/MacroEvidence.cs']
            args=['-nologo','-target:exe','-out:'+str(tmp/'Check.dll')]+['-r:'+str(p) for p in core.glob('*.dll')]+[str(source)]+[str(ROOT/'Assets/GangFight/Runtime'/p) for p in sources]
            rsp=tmp/'Check.rsp';rsp.write_text('\n'.join('"'+s+'"' if s.startswith('/') else s for s in args))
            compile=subprocess.run([str(SDK/'NetCoreRuntime/dotnet'),str(SDK/'DotNetSdkRoslyn/csc.dll'),'@'+str(rsp)],capture_output=True,text=True)
            self.assertEqual(compile.returncode,0,compile.stdout+compile.stderr)
            (tmp/'Check.runtimeconfig.json').write_text(json.dumps({'runtimeOptions':{'tfm':'net6.0','framework':{'name':'Microsoft.NETCore.App','version':'6.0.21'}}}))
            run=subprocess.run([str(SDK/'NetCoreRuntime/dotnet'),str(tmp/'Check.dll'),str(ROOT/'Assets/GangFight/Resources/Policies/AlphaTemp/Response.txt'),str(ROOT/'Assets/GangFight/Resources/Policies/AlphaTemp/Proxy.txt')],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
