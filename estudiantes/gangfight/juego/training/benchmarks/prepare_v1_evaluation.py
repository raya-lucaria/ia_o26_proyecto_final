"""Locate the saved checkpoint nearest the middle of the timed V1 run."""
import json
from pathlib import Path
import onnx
import torch

root=Path('results/v1-512x3-25min-2026-11-25-s41').resolve()
timing=json.loads((root/'timing.json').read_text())
assert timing['stop_reason']=='wall_clock_budget'
assert 1500 <= timing['learning_seconds'] < 1510
folder=root/'v1-512x3/GangFightFighterV4'
state=torch.load(folder/'checkpoint.pt',map_location='cpu')
step=int(state['global_step']['_GlobalSteps__global_step'].item())
assert step==timing['steps']['GangFightFighterV4']
assert state['Policy']['network_body._body_endoder.seq_layers.0.weight'].shape==(512,526)
assert state['Policy']['network_body._body_endoder.seq_layers.4.weight'].shape==(512,512)
initial=torch.load(root/'initial/GangFightFighterV4.pt',map_location='cpu')
assert int(initial['global_step']['_GlobalSteps__global_step'].item())==0
onnx.checker.check_model(onnx.load(str(root/'v1-512x3/GangFightFighterV4.onnx')))
records=[json.loads(line) for line in (root/'checkpoints.jsonl').read_text().splitlines()]
periodic=[r for r in records if r['kind']=='periodic']
midpoint=min(periodic,key=lambda r:abs(r['elapsed_seconds']-750))
midpoint_step=midpoint['steps']['GangFightFighterV4']
midpoint_path=folder/f'GangFightFighterV4-{midpoint_step}.pt'
assert midpoint_path.is_file(),midpoint_path
(root/'midpoint-path.txt').write_text(str(midpoint_path)+'\n')
summary=dict(timing=timing,steps=step,periodic_checkpoints=len(periodic),midpoint=midpoint,midpoint_path=str(midpoint_path),onnx_valid=True,initial_step=0)
(root/'training-summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
