"""Partition by text and unoriented route. Do not read outcomes."""
import csv
import hashlib
import json
import io
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE=HERE.parent/'run_20261226_05_transfer'
sys.path.insert(0,str(SOURCE))
from partition import task_list,stable,key,normalize,write


def main():
    db,small,extra=task_list()
    with (SOURCE/'partition.csv').open() as f:prior=list(csv.DictReader(f))
    dev=[q['eid'] for q in prior if q['split']=='development']
    crossed={r['eid'] for r in json.loads((OUT.parent/'run_20261226_04_crossed/anchors.json').read_bytes())}
    existing=small|crossed|{r['eid'] for r in prior}
    paths={key(db[e]) for e in existing}
    seen={normalize(db[e]) for e in existing}
    sample=[]
    for eid in sorted(extra,key=lambda e:stable('evonav-12-unseen-v1',e)):
        p=key(db[eid])
        t=normalize(db[eid])
        if p in paths or t in seen:continue
        sample.append(eid);paths.add(p);seen.add(t)
        if len(sample)==100:break
    assert len(sample)==100 and len(dev)==97
    phases={'first':dev[:48],'second':dev[48:],'open':small,'transfer':sample}
    rows=[]
    for phase,ids in phases.items():
        for eid in sorted(ids,key=lambda e:(db[e]['scene_id'],int(e))):
            rows.append(dict(stage=phase,eid=eid,scene=key(db[eid])[0],
                      path=stable('evo-path-v1',key(db[eid])),text=stable('evonav-12-text-v1',normalize(db[eid]))))
    assert len({r['eid'] for r in rows})==len(rows)==297
    for field in ('path','text'):
        for i,a in enumerate(phases):
            s={r[field] for r in rows if r['stage']==a}
            print(field,a,len(s))
            for b in list(phases)[:i]:assert not (s&{r[field] for r in rows if r['stage']==b})
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,rows[0].keys(),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    write(HERE/'partition.csv',buf.getvalue())
    print(hashlib.sha256(buf.getvalue().encode()).hexdigest())


if __name__=='__main__':main()
