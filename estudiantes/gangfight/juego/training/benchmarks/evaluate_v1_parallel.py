"""Evaluate three frozen checkpoints; run independent bot matchups concurrently."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path('results/v1-512x3-25min-2026-11-25-s41').resolve()
PLAYER=Path('builds/training-runs/v1-25min-2026-11-25/GangFight.app').resolve()
BOTS=['passive','random','chase','edge']


def run_bot(stage,checkpoint,rounds,index,base_port):
    folder=ROOT/'evaluation-parts'/stage/BOTS[index]
    folder.mkdir(parents=True,exist_ok=False)
    output=folder/'evaluation.json'
    args=[sys.executable,'training/evaluation/evaluate_policy.py','--player',str(PLAYER),'--checkpoint',str(checkpoint),'--units','512','--layers','3','--opponents',BOTS[index],'--rounds',str(rounds),'--seed','9001','--base-port',str(base_port+index*10),'--output',str(output)]
    with (folder/'evaluation.log').open('w') as log:
        subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1200)
    result=json.loads(output.read_text())[0]
    source=folder/f'evaluation-{BOTS[index]}.jsonl'
    shutil.copy2(source,ROOT/f'evaluation-{stage}-{BOTS[index]}.jsonl')
    return result


def main():
    subprocess.run([sys.executable,'training/benchmarks/prepare_v1_evaluation.py'],check=True)
    stages=[('initial',ROOT/'initial/GangFightFighterV4.pt',100,63400),('midpoint',Path((ROOT/'midpoint-path.txt').read_text().strip()),20,63500),('final',ROOT/'v1-512x3/GangFightFighterV4/checkpoint.pt',100,63600)]
    for stage,checkpoint,rounds,port in stages:
        output=ROOT/f'evaluation-{stage}.json'
        if output.exists():
            raise FileExistsError(output)
        records=[]
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures=[pool.submit(run_bot,stage,checkpoint,rounds,i,port) for i in range(4)]
            for future in as_completed(futures):
                result=future.result();records.append(result)
                print(json.dumps(dict(stage=stage,opponent=result['opponent'],outcomes=result['outcomes'],rounds=result['rounds'])),flush=True)
        records.sort(key=lambda r:BOTS.index(r['opponent']))
        output.write_text(json.dumps(records,indent=2))
    subprocess.run([sys.executable,'training/benchmarks/analyze_v1_25min.py'],check=True)
    subprocess.run(['.bootstrap/plot-env/bin/python','training/benchmarks/plot_v1_25min.py'],check=True)


if __name__=='__main__':
    main()
