"""Deterministic, outcome-blind partition of prior task manifests for a new learning stream."""
import csv
import io
import hashlib
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
D=BASE/'run_20261226_05_transfer'
sys.path.insert(0,str(D))
from partition import key,stable,normalize,write,task_list


def verify(p,sha):
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    return p.read_text().splitlines()


def main():
    db=task_list()[0]
    a=verify(BASE/'run_20261226_04_crossed/manifest.csv','0d8caf8adeff5eef1f45faf6aeaaf869cd9cffe29fdb871550aae46272d05a19')
    b=verify(D/'holdout.txt','2b3805688d75658611eecde8419e5762c769e2894ceb49214118e5dba7a5cafe')
    t=verify(BASE/'run_20261226_12_resume/partition.csv','64d0f7ea82ef66515fa42fff1e8003836a7f2d7e36452ac249d629ed7c27e464')
    z=verify(BASE/'run_20261226_15_reserved/partition.csv','d0c1056eee3bd5d6f12adb586cc23ace47d4de86579cfa3dac793d2ef8949dee')
    ids=[s['eid'] for s in csv.DictReader(a) if s['src']=='extra' and s['status']=='ready']+b
    held=[s['eid'] for f in (t,z) for s in csv.DictReader(f)]
    assert len(ids)==184 and len(held)==397
    paths={key(db[e]) for e in held}
    words={normalize(db[e]) for e in held}
    valid=[e for e in ids if key(db[e]) not in paths and normalize(db[e]) not in words]
    assert set(ids)-set(valid)=={'1680'}
    assert len(valid)==len({key(db[e]) for e in valid})==len({normalize(db[e]) for e in valid})==183
    ordered=sorted(valid,key=lambda e:stable('evonav-arc-v1',e))
    rows=[]
    for i in range(4):
        part=ordered[46*i:46*i+46]
        for e in sorted(part,key=lambda e:(key(db[e])[0],int(e))):
            rows.append(dict(eid=e,block=i,scene=key(db[e])[0],origin='05' if e in b else '04',
                        route=stable('evo-path-v1',key(db[e])),rank=ordered.index(e)))
    f=io.StringIO()
    out=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    write(HERE/'partition.csv',f.getvalue())
    print(len(rows),hashlib.sha256(f.getvalue().encode()).hexdigest())


if __name__=='__main__':main()
