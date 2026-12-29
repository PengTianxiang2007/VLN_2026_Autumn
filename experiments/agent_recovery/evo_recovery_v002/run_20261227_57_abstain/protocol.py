"""Freeze the assignment mask before native controls run. No policy logs are opened."""
import csv
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import read,dump
from core.evo_reconsider.policy import explore,greedy
from core import evo_abstain as rule


def study(n):
    p,=BASE.glob(f'run_*_{n}_*')
    return p


TRAIN=OUT/study(44).name
TEST=OUT/study(36).name
FIT=study(34)/'partition.csv'
HELD=study(36)/'partition.csv'
MASK=HERE/'mask.json'
MODEL=HERE/'G4.json'
PLAN=HERE/'decision.json'


def utc():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def rows(p):
    with p.open() as f:return list(csv.DictReader(f))


def once(p,d):
    if not p.exists():
        with p.open('x') as f:json.dump(d,f,indent=1,allow_nan=False)
    assert read(p)==d


def freeze():
    checks={p.name:sha(p) for p in (HERE/'design.md',Path(__file__),Path(rule.__file__),
        ROOT/'core/evo_reconsider/policy.py')}
    assert checks['design.md']=='91fc6e1284fdfc1cf145b25816fba559795579911c0b0126266366f02ff629d7'
    assert sha(FIT)=='a685f95b8f6d4e56ec8fefe4169a09e5d2e30a2a17fdbd978054628b61ce02b9'
    assert sha(HELD)=='0f543a0c4a0ad547c43786bf42dca575c93221f547d8d16868de09ced5fa743e'
    assigned=[]
    for row in rows(FIT)[1536:]:
        k=int(row['block'])-4
        draw=explore(k,row['scene'],row['eid'])
        assigned.append(dict(row,block=k,draw='V' if draw else 'A'))
    assert len(assigned)==len({r['route'] for r in assigned})==1536
    assert not {r['scene'] for r in assigned}&{r['scene'] for r in rows(HELD)}
    for k in range(4):
        assert {greedy(c) for c in read(TRAIN/f'G{k}.json').values()}=={'D'}
    if not MASK.exists():
        assert not (TRAIN/'G4.json').exists() and not (study(36)/'summary.json').exists()
    head=read(MASK)['utc'] if MASK.exists() else utc()
    result=dict(utc=head,files=checks,train=sha(FIT),test=sha(HELD),seed=100,rows=assigned)
    once(MASK,result)
    return result


if __name__=='__main__':
    a=freeze()
    print(a['utc'],sha(MASK),[sum(q['draw']=='V' and q['block']==k for q in a['rows']) for k in range(4)])
