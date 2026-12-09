"""Export loaded object geometry over localhost from a local editable GD level."""
import argparse, json, math
from pathlib import Path
from collections import Counter
from gd_session import StrictSession


def export(session):
    start=session.reset()
    # Use the existing connection, which has one outstanding state. No extra step.
    session.client._sock.sendall(b'{"export_map":1}\n')
    head=session.client.recv_state()
    if head.get('message')!='map_begin' or head.get('schema')!=1:
        raise RuntimeError('Map export not available: rebuild the patched mod.')
    if head.get('attempt_id')!=start['attempt_id'] or head.get('step')!=start['step']:
        raise RuntimeError('Map snapshot not aligned to reset.')
    objects=[]
    while True:
        msg=session.client.recv_state()
        if msg.get('message')=='map_end':
            if msg.get('count')!=len(objects): raise RuntimeError('Incomplete map')
            break
        if msg.get('message')!='map_objects' or not isinstance(msg.get('objects'),list):
            raise RuntimeError('Unexpected map response')
        objects.extend(msg['objects'])
    if not objects or not math.isfinite(float(head['level_length'])) or head['level_length']<=0:
        raise RuntimeError('Empty/invalid map')
    return dict(schema=1,level_length=head['level_length'],initial_state=start,objects=objects)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--port',type=int,default=5555);a=p.parse_args()
    if a.output.exists():p.error('Output exists; choose a new filename')
    with StrictSession(port=a.port,timeout=30) as session: data=export(session)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=True,separators=(',',':'))
    objs=data['objects']; print('Level length:',data['level_length']);print('Loaded objects:',len(objs));print('Object x range:',min(o['x'] for o in objs),max(o['x'] for o in objs));print('Counts by bridge kind:',dict(sorted(Counter(o['kind'] for o in objs).items())));print('JSON:',a.output)
if __name__=='__main__':main()
