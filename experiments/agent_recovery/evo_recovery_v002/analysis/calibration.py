"""A privileged calibration diagnostic. One scalar trained on BOTH outcomes, no online updates."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
Y=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path.insert(0,str(BASE))
from paired import compare,describe,table,dump,compact
TAU=2.54
CAL=HERE/'calibration.json'


def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()


def study(n):
    p,=BASE.glob(f'run_*_{n}_*')
    return p


def rows(n):
    assert (study(n)/'summary.json').exists(),'Do not open incomplete evaluations'
    with (study(n)/'paired.csv').open() as f:records=list(csv.DictReader(f))
    assert len(records)==(1536 if n==35 else 300)
    return records


def feature(n,r):
    """The threshold sees just the first alarm. No rescoring and no delayed takeover."""
    e=r['eid']
    k=r['block']
    assert n in (35,36) and r['theta']=='60' and r['seed']=='100'
    root=Y/study(n).name
    if not int(r['alarm']):return None
    path=root/(f'round{k}' if n==35 else f'{k}/episodes')/('episode-'+e)
    a=json.loads((path/'scored.json').read_bytes())
    c=json.loads((path/'commit.json').read_bytes())
    assert a['eid']==e and a['seed']==100 and a['alarm'] and a['t']==int(r['t'])
    assert a['prefix']==c['prefix'] and a['pending']==c['pending']
    assert a['checks'][-1]['t']==a['t'] and all(not x['alarm'] for x in a['checks'][:-1])
    z=a['checks'][-3:]
    risk=sum(x['score'] for x in z)/len(z)
    assert risk==z[-1]['risk'] and risk>TAU
    return risk


def decision(n,r,c,score):
    used=score is not None and score>c
    a='live' if used else 'native'
    arm='' if n==35 else 'live_'
    moves=int(r[arm+'moves'])
    cost=r['handback_seconds' if n==35 else 'live_elapsed']
    row=dict(block=r['block'],eid=r['eid'],seed=100,scene=r['scene'],threshold=c,risk=score,
        admitted=int(used),takeovers=int(used),moves=moves if used else 0,elapsed=cost if used else None,
        previous_moves=moves,previous_elapsed=cost,admission=a,
        native=int(r['native']),native_spl=float(r['native_spl']),live=int(r['live']),live_spl=float(r['live_spl']),
        admitted_score=int(r[a]),admitted_score_spl=float(r[a+'_spl']),
        sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    assert (score is not None)==bool(cost) and int(r['alarm'])==int(score is not None)
    if score is None:assert row['native']==row['live'] and row['native_spl']==row['live_spl']
    return row


def score(rows,eval_mode):
    def wins(a,b):
        return dict(win=sum(r[a]>r[b] for r in rows),loss=sum(r[a]<r[b] for r in rows))
    pos=[r['risk'] for r in rows if r['live']>r['native']]
    neg=[r['risk'] for r in rows if r['live']<r['native']]
    pairs=[(a>b)+.5*(a==b) for a in pos for b in neg]
    stats=dict(n=len(rows),alarms=sum(r['risk'] is not None for r in rows),
        retained=sum(r['admitted'] for r in rows),moves=sum(r['moves'] for r in rows),
        ordered=mean(pairs) if pairs else None,positive=len(pos),negative=len(neg),
        legs={a:describe(rows,a) for a in ('native','live','admitted_score')},
        vs={a:(compare(rows,a,'admitted_score',ci=True) if eval_mode else wins('admitted_score',a))
            for a in ('live','native')})
    return stats


def fit(samples):
    # Maximization covers all assignments of observations tied at one risk value.
    rewards=defaultdict(list)
    for score,diff in samples:
        assert score>TAU and diff in (-1,0,1)
        rewards[score].append(diff)
    total=sum(d for _,d in samples)
    left=len(samples)
    best=(total,-left,-TAU)
    for value,group in sorted(rewards.items()):
        total-=sum(group)
        left-=len(group)
        best=max(best,(total,-left,-value))
    assert total==left==0 and best[0]>=0
    return -best[2]

def audit(protocol):
    assert protocol['program']==digest(Path(__file__))
    assert protocol['source']==digest(study(35)/'paired.csv')
    assert protocol['dest']==digest(study(36)/'partition.csv')
    assert protocol['tau']==TAU


def main(phase):
    learning=phase=='fit'
    if learning:
        if not CAL.exists():assert not (study(36)/'summary.json').exists()
        train=[r for r in rows(35) if r['block']!='0']
        assert len(train)==1152 and all(r['matched']=='1' for r in train)
        data=[(r,feature(35,r)) for r in train]
        c=fit([(x,int(r['live'])-int(r['native'])) for r,x in data if x is not None])
        ctl=dict(program=digest(Path(__file__)),source=digest(study(35)/'paired.csv'),tau=TAU,
                 dest=digest(study(36)/'partition.csv'),veto_through=c)
        if not CAL.exists():
            with CAL.open('x') as f:
                json.dump(dict(ctl,utc=time.strftime('%FT%TZ',time.gmtime())),f,indent=1)
        record=json.loads(CAL.read_bytes())
        assert record==dict(ctl,utc=record['utc'])
        audit(record)
        print('LOCK',record['utc'],c,digest(CAL))
    else:
        record=json.loads(CAL.read_bytes())
        audit(record)
        c=record['veto_through']
        tests=rows(36)
        data=[(r,feature(36,r)) for r in tests]
    outcomes=[decision(35 if learning else 36,r,c,v) for r,v in data]
    batches=['all','1','2','3'] if learning else ['r2r','open','rxr']
    report={}
    for b in batches:
        part=[r for r in outcomes if b=='all' or r['block']==b]
        assert len(part)==(1152 if b=='all' else 384 if learning else 100)
        out=report[b]=score(part,not learning)
        print(b,'keep',out['retained'],'of',out['alarms'],'order',out['ordered'],
              *(k+' '+compact(s) for k,s in out['legs'].items()))
    table(HERE/f'calibration_{phase}.csv',outcomes)
    dump(HERE/f'calibration_{phase}.json',report)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['fit','evaluate'])
    main(p.parse_args().phase)
