"""Inventory exported object geometry offline. No assumptions about unclassified trigger effects."""
import argparse,json
from pathlib import Path
from collections import Counter

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('map',type=Path);a=p.parse_args();data=json.loads(a.map.read_text(encoding='utf-8-sig'));objs=data['objects'];length=data['level_length']
    print(f'Length={length}; loaded objects={len(objs)}')
    for k,n in sorted(Counter(o['kind'] for o in objs).items()):print(f'Kind {k}: {n}')
    print('\nPortal / modifier / orb / pad / slope candidates (first 60 by x):')
    for o in sorted((o for o in objs if o['kind'] in (3,4,5,6)),key=lambda o:o['x'])[:60]:print(f"x={o['x']:.2f} y={o['y']:.2f} id={o['id']} type={o['type']} kind={o['kind']} rot={o['rotation']:.1f}")
    print('\nMost common unclassified object IDs (not necessarily decorative):',Counter(o['id'] for o in objs if o['kind']==0).most_common(25))
    print('Snapshot only: moving geometry and trigger effects require separate modeling.')
if __name__=='__main__':main()
