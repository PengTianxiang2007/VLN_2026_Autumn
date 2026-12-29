"""Deterministic disjoint R2R path split. Reads only episode metadata, never inference logs."""
import csv
import gzip
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from collections import defaultdict,Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
EXTRA=HERE.parent.parent/'evo_recovery_v001/run_20261220_memory300/extra300.txt'
ASSET=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN'


def key(e):
    p=tuple(tuple(v) for v in e['reference_path'])
    return Path(e['scene_id']).stem,min(p,p[::-1])


def stable(salt,item):
    data=json.dumps(item,ensure_ascii=False,separators=(',',':'))
    return sha256((salt+'\n'+data).encode()).hexdigest()


def write(dst,data):
    if dst.is_file():
        assert dst.read_text()==data
    else:
        with dst.open('x') as f:f.write(data)


def task_list():
    data,small=[json.load(gzip.open(ASSET/f))['episodes'] for f in [
        'r2r/val_unseen/val_unseen.json.gz','opennav100/rand100.json.gz']]
    db={str(x['episode_id']):x for x in data}
    assert len(db)==len(data)==1839 and len(small)==100
    active={str(e['episode_id']) for e in small}
    for e in small:
        g=db[str(e['episode_id'])]
        assert e['instruction']['instruction_text']==g['instruction']['instruction_text']
        assert {**e,'instruction':None}=={**g,'instruction':None}
    old=set(EXTRA.read_text().split())
    assert len(old)==300 and not active&old and old<=db.keys()
    return db,active,old


def normalize(e):
    return ' '.join(e['instruction']['instruction_text'].lower().split())


def main():
    db,active,old=task_list()
    prior=active|old
    seen={key(db[e]) for e in prior}
    words={normalize(db[e]) for e in prior}
    buckets=defaultdict(list)
    for eid,e in db.items():
        if key(e) not in seen and normalize(e) not in words:
            buckets[key(e)].append(eid)
    order=sorted(buckets,key=lambda v:stable('evo-path-v1',v))
    rows=[]
    for p in order:
        ids=sorted(buckets[p],key=lambda e:stable('evo-text-v1',e))
        valid=[e for e in ids if normalize(db[e]) not in words]
        if not valid:continue
        eid=valid[0]
        words.add(normalize(db[eid]))
        rows.append(dict(split='holdout' if len(rows)<100 else 'development',eid=eid,scene=p[0],
                         path=stable('evo-path-v1',p),text=stable('evo-text-v1',eid)))
    assert len(rows)>100 and len({x['path'] for x in rows})==len(rows)
    for split in ['development','holdout']:
        group=sorted((x for x in rows if x['split']==split),key=lambda x:(x['scene'],int(x['eid'])))
        record=''.join(x['eid']+'\n' for x in group)
        write(HERE/(split+'.txt'),record)
        print(split,len(group),sha256(record.encode()).hexdigest(),dict(Counter(x['scene'] for x in group)))
    buf=io.StringIO()
    w=csv.DictWriter(buf,rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    write(HERE/'partition.csv',buf.getvalue())
    print('routes',len(seen),len(rows),'overlap',len(seen&{key(db[x['eid']]) for x in rows}))


if __name__=='__main__':main()
