"""Verify published weights, source snapshot, datasets and validation-only selection."""
import gzip
import hashlib
import json
from pathlib import Path
import zipfile


def audit(root=None):
    root=Path(root) if root else Path(__file__).resolve().parents[3]
    folder=root/'training/minizero/alphatemp-v1'
    selected=json.loads((folder/'selection.json').read_text())
    if selected['selection_split']!='validation' or selected['test_used_for_selection']:
        raise ValueError('Invalid selection split')
    for name,digest in selected['artifacts_sha256'].items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=digest:raise ValueError('Artifact hash mismatch: '+name)
    for key,pathkey in [('response_sha256','active_response'),('proxy_sha256','active_proxy')]:
        if hashlib.sha256((root/selected[pathkey]).read_bytes()).hexdigest()!=selected[key]:raise ValueError('Active weights differ from selected artifact')
    original=json.loads((folder/'run-original.json').read_text())
    with zipfile.ZipFile(folder/'frozen-source.zip') as z:
        for source in original['source']:
            if hashlib.sha256(z.read(source['path'])).hexdigest()!=source['sha256']:raise ValueError('Frozen source mismatch')
    count=0
    with gzip.open(folder/'train-examples.jsonl.gz','rt') as f:
        for line in f:
            row=json.loads(line)
            if not 16000000<=row['seed']<17000000 or len(row['features'])!=348 or len(row['policy'])!=16:raise ValueError('Training split/shape mismatch')
            if abs(sum(row['policy'])-1)>1e-5 or row['root_visits']!=16:raise ValueError('Invalid search target')
            count+=1
    if count!=selected['training_examples']:raise ValueError('Missing training examples')
    groups={}
    with gzip.open(folder/'validation.jsonl.gz','rt') as f:
        for line in f:
            x=json.loads(line)
            if not 17000000<=x['seed']<18000000:raise ValueError('Validation split mismatch')
            groups.setdefault(x['checkpoint'],[]).append(x)
    def cell(rows,mode):
        rows=[x for x in rows if x['mode']==mode]
        if len(rows)!=48:raise ValueError('Incomplete validation cell')
        score=sum(1 if x['winner']==0 else .5 if x['winner']<0 else 0 for x in rows)/48
        return score,sum(x['self_falls'] for x in rows)
    base_cpu,base_cfalls=cell(groups['parent'],'parent-cpu');base_proxy,base_pfalls=cell(groups['parent'],'parent-proxy')
    base=(base_cpu+base_proxy)/2-4*(base_cfalls+base_pfalls)/96
    best=-100;choice=-1
    for name in sorted(x for x in groups if x!='parent'):
        rows=groups[name];cpu,cfalls=cell(rows,'fixed-cpu');adaptive,afalls=cell(rows,'adaptive');fixed,_=cell(rows,'fixed')
        safety=(cpu+adaptive)/2-4*(cfalls+afalls)/96
        if cpu>=base_cpu and adaptive>=base_proxy and adaptive>=fixed and cfalls<=base_cfalls and afalls<=base_pfalls and safety>base and safety>best:
            best=safety;choice=int(name.split('-')[1])
    if choice!=selected['selected_game']:raise ValueError('Selected checkpoint does not match validation')
    test=[json.loads(x) for x in (folder/'release-test.jsonl').read_text().splitlines()]
    if len(test)!=96 or any(not 18001000<=x['seed']<=18001005 for x in test):raise ValueError('Incomplete or overlapping test split')
    if (root/'Assets/GangFight/Resources/Policies/MiniZero/V3EdgeSafe.txt').exists():raise ValueError('Obsolete playable Alpha resource remains')
    return dict(audit='passed',training_examples=count,selected_game=choice,selection_split='validation',test_cases=len(test))

if __name__=='__main__':print(json.dumps(audit(),indent=2))
