"""Select aligned start poses without looking at any navigation responses."""
from pathlib import Path
import gzip
import json
import math
import sys
import hashlib
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent))
from geometry import Walker
from paired import table


def forward(q):
    x,y,z,w=q['start_rotation']
    return -2*(x*z+w*y),2*(x*x+y*y)-1


def aligned(q):
    a,c=q['reference_path'][:2]
    dx,dz=c[0]-a[0],c[2]-a[2]
    ax,az=forward(q)
    value=(dx*ax+dz*az)/(math.hypot(dx,dz)*math.hypot(ax,az))
    return math.degrees(math.acos(max(-1,min(1,value))))


def main():
    source=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    with gzip.open(source) as f:episodes=json.load(f)['episodes']
    all_routes=set()
    poses=set()
    records=[]
    walker=Walker(ROOT)
    for q in sorted(episodes,key=lambda e:int(e['episode_id'])):
        if q['trajectory_id'] in all_routes:continue
        all_routes.add(q['trajectory_id'])
        key=q['scene_id'],tuple(q['start_position'])
        angle=aligned(q)
        row=dict(eid=str(q['episode_id']),scene=Path(q['scene_id']).stem,
                 trajectory=q['trajectory_id'],degrees=angle,advance=None)
        if angle>15:row['status']='heading'
        elif key in poses:row['status']='duplicate'
        else:
            poses.add(key)
            left,right=walker.trace(q,'F')
            x,z=forward(q)
            row['advance']=float((right[0]-left[0])*x+(right[2]-left[2])*z)
            row['status']='ready' if row['advance']>=.24 else 'obstructed'
        records.append(row)
    assert len(records)==613 and len(poses)==51
    table(HERE/'sites.csv',records)
    print('source',hashlib.sha256(source.read_bytes()).hexdigest())
    print('sites',hashlib.sha256((HERE/'sites.csv').read_bytes()).hexdigest())
    print(Counter(k['status'] for k in records),
          len(set(q['scene'] for q in records if q['status']=='ready')))


if __name__=='__main__':main()
