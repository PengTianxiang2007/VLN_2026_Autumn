"""Measure conditional one-feedback learning with no read of the new group."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
PROBE=BASE/'run_20261226_13_heading'
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
YAW=OUT/PROBE.name
DEST=OUT/HERE.name
sys.path[:0]=[str(ROOT),str(BASE),str(PROBE),str(BASE/'run_20261226_05_transfer')]
from run import extra
from core.evo_turnback.choice import COLD,WARM,sector,empty,pooled,prefer,update
from partition import stable
from paired import read,table
from scripts.evo_workers import save,digest,utc

OPTIONS=(COLD,WARM,'repeat')
STATES=('aligned','side')


def data():
    assert digest(YAW/'heading.json')=='f3c489bd08d9987656ac0c9f5d51985d30579ecf019e9202dea0de937fc13a34'
    rows=read(YAW/'heading.json')
    assert Counter(x['src'] for x in rows)=={'open':41,'new':41}
    return rows


def keys(r,st):
    moves=r['actions'][r['t']:]+extra(r,st)
    return sector(''.join('SFLR'[m] for m in moves))


def assignments(part,stage,bank):
    local=Counter()
    for row in part:
        ctx=row['sector']
        local[ctx]+=1
        if stage==0:arm=COLD if local[ctx]%2 else WARM
        else:
            arm=prefer(bank[ctx])
            if local[ctx]%3==0:arm=COLD if arm==WARM else WARM
        yield dict(row,stage=stage,arm=arm)


def order():
    group=[r for r in data() if r['src']=='open']
    out=[]
    for i,r in enumerate(sorted(group,key=lambda q:stable('evonav-yaw-once-v1',q['eid']))):
        st=STATES[i%2]
        ctx,angle=keys(r,st)
        out.append(dict(i=i,eid=r['eid'],state=st,sector=ctx,angle=angle))
    return out


def once(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():assert read(p)==v
    else:save(p,v)


def path(e):return YAW/'episodes'/('episode-'+e)


def main():
    DEST.mkdir(exist_ok=True,parents=True)
    files=[HERE/'learn.py',HERE/'evaluate.py',ROOT/'core/evo_turnback/choice.py',PROBE/'run.py',PROBE/'prepare_heading.py']
    once(DEST/'source.json',{str(f.relative_to(ROOT)):digest(f) for f in files})
    dev=order()
    once(DEST/'order.json',dev)
    bank=empty()
    once(DEST/'G0.json',bank)
    ledger=[]
    for k,rr in enumerate((dev[:20],dev[20:])):
        choices=list(assignments(rr,k,bank))
        once(DEST/f'choices{k}.json',choices)
        print('assigned',k,Counter((q['sector'],q['arm']) for q in choices))
        if not all((path(q['eid'])/'scored.json').is_file() for q in choices):
            print('waiting for development outcomes')
            return
        reveal=[]
        for row in choices:
            eid,st,arm=[row[k] for k in ('eid','state','arm')]
            label=read(path(eid)/f'{st}_{arm}.json')['success']
            reveal.append((row['sector'],arm,label))
            ledger.append(dict(row,success=label))
        update(bank,reveal)
        once(DEST/f'G{k+1}.json',bank)
        print('generation',k+1,bank)
    assert len(ledger)==41 and sum(c[1] for c in pooled(bank).values())==41
    table(HERE/'revealed.csv',ledger)
    # Only after the learner is frozen may the stronger global baseline read all training outcomes.
    total=Counter()
    for q in dev:
        results=read(path(q['eid'])/'scored.json')['success']
        for arm in OPTIONS:total[arm]+=sum(results[st+'_'+arm] for st in STATES)
    control=max(OPTIONS,key=lambda a:total[a])
    once(DEST/'controls.json',dict(counts=dict(total),fixed=control,pooled=prefer(pooled(bank)),
                 policy={key:prefer(v) for key,v in bank.items()}))
    mark=DEST/'published.json'
    if not mark.exists():save(mark,dict(utc=utc(),bank=digest(DEST/'G2.json'),controls=digest(DEST/'controls.json')))


if __name__=='__main__':main()
