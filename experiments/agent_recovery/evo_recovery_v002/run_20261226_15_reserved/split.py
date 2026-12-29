"""Reserve unseen-in-this-study routes before later development. Metadata only."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from collections import defaultdict,Counter
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=HERE.parent/'run_20261226_05_transfer'
sys.path.insert(0,str(OLD))
from partition import task_list,key,normalize,stable,write


def main():
    db,small,extra=task_list()
    seen=set(small)
    for location in [OLD,HERE.parent/'run_20261226_12_resume']:
        with (location/'partition.csv').open() as f:
            seen.update(v['eid'] for v in csv.DictReader(f))
    anchors=OUT.parent/'run_20261226_04_crossed/anchors.json'
    seen.update(v['eid'] for v in json.loads(anchors.read_bytes()))
    paths={key(db[eid]) for eid in seen}
    text={normalize(db[eid]) for eid in seen|extra}
    allowed=defaultdict(list)
    for eid,r in db.items():
        if key(r) not in paths and normalize(r) not in text:allowed[key(r)].append(eid)
    selection=[]
    for path in sorted(allowed,key=lambda k:stable('evonav-15-route-v1',k)):
        for eid in sorted(allowed[path],key=lambda e:stable('evonav-15-wording-v1',e)):
            phrase=normalize(db[eid])
            if phrase in text:continue
            selection.append(eid)
            text.add(phrase)
            break
        if len(selection)==100:break
    assert len({key(db[e]) for e in selection})==100 and not set(selection)&(seen|extra)
    assert len({normalize(db[e]) for e in selection})==100
    rows=[dict(eid=e,scene=key(db[e])[0],path=stable('evo-path-v1',key(db[e])),
               text=stable('evonav-15-text-v1',normalize(db[e]))) for e in selection]
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,rows[0].keys(),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    write(HERE/'partition.csv',buf.getvalue())
    extra_keys={key(db[e]) for e in extra}
    print('available',sum(map(len,allowed.values())),len(allowed),'chosen',len(rows))
    print('historical paths shared',sum(key(db[e]) in extra_keys for e in selection))
    print('sha256',sha256(buf.getvalue().encode()).hexdigest())
    print(Counter(v['scene'] for v in rows))


if __name__=='__main__':main()
