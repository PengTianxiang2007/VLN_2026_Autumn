"""Reserve long-instruction transfer tasks before final method choice. Dataset metadata only."""
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from collections import Counter
from statistics import median

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OLD=ROOT/'experiments/deviation_progress/rxr500/run_20261215_moon_mia_01/paired.csv'
sys.path.insert(0,str(HERE.parent/'run_20261226_05_transfer'))
from partition import task_list,key,normalize,stable,write,ASSET


def coordinates(v,prec):return tuple(round(x,prec) for x in v)


def trajectory(ep):
    origin=key(ep)
    points=tuple(coordinates(v,3) for v in origin[1])
    return origin[0],min(points,points[::-1])


def terminals(ep):
    scene,path=key(ep)
    return scene,tuple(sorted((coordinates(path[0],2),coordinates(path[-1],2))))


def db():
    raw=json.load(gzip.open(ASSET/'rxr/val_unseen/val_unseen_guide.json.gz'))['episodes']
    items={str(ep['episode_id']):ep for ep in raw if ep['info']['role']=='guide'
            and ep['instruction']['language'] in ('en-US','en-IN')}
    assert len(items)==3669
    return items


def main():
    items=db()
    with OLD.open(encoding='utf-8-sig') as f:
        reader=csv.reader(f)
        idx=next(reader).index('episode_id')
        excluded={row[idx] for row in reader}
    assert len(excluded)==500 and excluded<=items.keys()
    r2r,op,_=task_list()
    seen=list(r2r.values())+[items[e] for e in excluded]
    paths=set(map(trajectory,seen))
    ends=set(map(terminals,seen))
    text=set(map(normalize,seen))
    track={items[e]['trajectory_id'] for e in excluded}
    def available(ep):
        return (ep['trajectory_id'] not in track and trajectory(ep) not in paths and
                terminals(ep) not in ends and normalize(ep) not in text)
    cases=[e for e,q in items.items() if available(q)]
    print('candidates',len(cases),'tracks',len(set(items[e]['trajectory_id'] for e in cases)))
    accepted=[]
    for e in sorted(cases,key=lambda eid:stable('evonav-24-long-v1',eid)):
        ep=items[e]
        if not available(ep):continue
        accepted.append(e)
        paths.add(trajectory(ep));ends.add(terminals(ep));text.add(normalize(ep));track.add(ep['trajectory_id'])
        if len(accepted)==100:break
    assert len(accepted)==100 and not set(accepted)&excluded
    rows=[]
    for e in sorted(accepted,key=lambda eid:(key(items[eid])[0],int(eid))):
        ep=items[e]
        rows.append(dict(eid=e,scene=key(ep)[0],language=ep['instruction']['language'],
            path=stable('evonav-24-path',trajectory(ep)),text=stable('evonav-24-text',normalize(ep))))
    output=io.StringIO(newline='')
    w=csv.DictWriter(output,rows[0].keys(),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    write(HERE/'partition.csv',output.getvalue())
    print('sha256',sha256(output.getvalue().encode()).hexdigest())
    print('scenes',len(set(q['scene'] for q in rows)),Counter(r['language'] for r in rows))
    for name,group in [('OpenNav',[r2r[e] for e in op]),('RxR',[items[e] for e in accepted])]:
        print(name,'median_words',median(len(ep['instruction']['instruction_text'].split()) for ep in group))


if __name__=='__main__':main()
