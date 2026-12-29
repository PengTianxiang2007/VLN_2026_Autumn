"""Replay delayed single-arm feedback using the already executed alternatives of study 55."""
from collections import Counter,defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
from pathlib import Path
import json
from statistics import mean,median
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
ANGLES=BASE/'run_20261226_36_frozen'
ONLINE=BASE/'run_20261227_55_handoff_online'
TRAIN=BASE/'reproductions/interface_G4.json'
STAGES=('r2r','open','rxr')
sys.path[:0]=[str(HERE),str(ROOT),str(BASE)]
from sequential import Learner, METHODS,losses_to_switch,prefer,sector,COLD,WARM
from paired import table,dump,describe,read


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def rows(p):
    with p.open() as f:return list(csv.DictReader(f))


def design():
    assert sha(TRAIN)=='63c3f410b0b129c9bf19736f74212feb6b7e76187c42d60b96a3f106e57516c7'
    assert sha(ONLINE/'decision.json')=='90a2cdade08feebf33564f1ccd2bf150101651f53b481f0ff9933d0ca1bcde10'
    assert sha(ANGLES/'partition.csv')=='0f543a0c4a0ad547c43786bf42dca575c93221f547d8d16868de09ced5fa743e'
    sources=[Path(__file__),HERE/'sequential.py',BASE/'paired.py',ROOT/'core/evo_turnback/choice.py',
             TRAIN,ONLINE/'decision.json',ONLINE/'score_online.py',ANGLES/'partition.csv',ANGLES/'paired.csv']
    prior=read(TRAIN)
    assert {z:prefer(c) for z,c in prior.items()}==read(ONLINE/'decision.json')['choices']
    bound={z:losses_to_switch(cell) for z,cell in prior.items()}
    # Only study 36's already scored actions and the immutable partition are used.
    counts={s:Counter() for s in STAGES}
    for r in rows(ANGLES/'paired.csv'):
        if int(r['physical']):counts[r['block']][sector(r['ninety_plan'])[0]]+=1
    order={}
    for s in STAGES:
        group=defaultdict(list)
        for r in rows(ANGLES/'partition.csv'):
            if r['block']==s:group[r['scene']].append(r['eid'])
        assert sum(map(len,group.values()))==100 and len(set(e for g in group.values() for e in g))==100
        order[s]=[dict(scene=k,ids=v) for k,v in group.items()]
    return dict(methods=list(METHODS),source={str(f.relative_to(ROOT)):sha(f) for f in sources},
                initial=prior,minimum=bound,projected=counts,order=order)


def seal():
    cfg=design()
    target=HERE/'design.json'
    if not target.exists():
        assert not any((ONLINE/f).exists() for f in ('summary.json','paired.csv','arms.csv'))
        dump(target,cfg)
    assert read(target)==cfg
    print('Locks',cfg['minimum'],cfg['projected'])
    print('Protocol',sha(target))


def observations(stage,order):
    data={r['eid']:r for r in rows(ONLINE/'paired.csv') if r['block']==stage}
    assert len(data)==100
    log={}
    for r in rows(ONLINE/'arms.csv'):
        if r['block']!=stage:continue
        key=(r['eid'],r['role'])
        assert key not in log
        log[key]=r
    blocks=[]
    outcomes={}
    for group in order:
        block=[]
        for e in group['ids']:
            r=data[e]
            assert r['seed']=='100' and r['scene']==group['scene']
            assert int(r['physical'])==bool(r['plan'])
            fallback=r['choice'] if not r['plan'] else None
            if not r['plan']:assert fallback in ('A','D')
            else:assert sector(r['plan'])==(r['sector'],int(r['net_after_forward']))
            block.append((e,r['plan'],fallback))
            for arm in ((COLD,WARM) if r['plan'] else (fallback,)):
                a=log[e,arm]
                actual=arm if r['plan'] else 'live'
                assert a['scene']==group['scene'] and a['seed']=='100'
                assert int(a['success'])==int(r[actual]) and float(a['spl'])==float(r[actual+'_spl'])
                assert a['moves']==r['moves'] and a['takeovers']==r['takeovers']
                outcomes[e,arm]=a
        blocks.append((group['scene'],block))
    return data,blocks,outcomes


def simulate(initial,method,order,feed,trace=False):
    learner=Learner(initial,method)
    decided={}
    snapshots=[]
    for k,(name,items) in enumerate(order):
        batch=[]
        pending=[]
        before=learner.current.copy()
        for e,ctrl,fallback in items:
            if ctrl:
                q=learner.choose(ctrl)
                pending.append((e,q['sector'],q['chosen']))
            else:q=dict(sector='',angle=None,preferred='',rank=None,probe=0,chosen=fallback)
            decided[e]=dict(index=k,**q)
        assert before==learner.current
        for e,z,a in pending:
            bit=feed(e,a)
            assert type(bit) is int and bit in (0,1)
            batch.append((z,a,bit))
            decided[e]['bit']=bit
        learner.end_batch(batch)
        if trace:
            snapshots.append(dict(batch=k,scene=name,before=before,n=len(batch),after=learner.current.copy(),
                                  counts=deepcopy(learner.counts),locked=sorted(learner.locked)))
    return decided,snapshots


def evaluate(stage,initial,blocks,data,observed,trace=False):
    schedules={}
    snapshots={}
    for method in METHODS:
        def reveal(e,a):
            return int(observed[e,a]['success'])
        schedules[method],snapshots[method]=simulate(initial,method,blocks,reveal,trace)
    metrics=[]
    detail=[]
    for k,(scene,items) in enumerate(blocks):
        for e,ctrl,_ in items:
            q=data[e]
            r=dict(block=stage,eid=e,seed=100,scene=scene,batch=k,physical=int(bool(ctrl)),
                   sector=q['sector'],plan=ctrl,native=int(q['native']),native_spl=float(q['native_spl']))
            for method in METHODS:
                v=schedules[method][e]
                a=v['chosen']
                rec=observed[e,a]
                r[method]=int(rec['success'])
                r[method+'_spl']=float(rec['spl'])
                r[method+'_arm']=a
                if trace:
                    detail.append(dict(block=stage,eid=e,seed=100,scene=scene,method=method,
                        batch=k,plan=ctrl,sector=v['sector'],angle=v['angle'],rank=v['rank'],probe=v['probe'],
                        preferred=v['preferred'],choice=a,bit=v.get('bit'),success=int(rec['success']),spl=float(rec['spl']),
                        native=r['native'],native_spl=r['native_spl'],steps=rec['steps'],takeovers=rec['takeovers'],
                        moves=rec['moves'],total_moves=rec['total_moves'],since_takeover=rec['seconds_since_takeover'],
                        source=taken(rec),sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None))
            assert r['frozen_arm']==q['choice'] and r['frozen']==int(q['live']) and r['frozen_spl']==float(q['live_spl'])
            assert len({schedules[m][e]['probe'] for m in METHODS[2:]})==1
            metrics.append(r)
    assert len(metrics)==100
    return metrics,detail,snapshots


def taken(record):
    return '55-chosen' if int(record['chosen']) else '55-control'


def stats(g):
    out={m:describe(g,m) for m in ('native',*METHODS)}
    for m in METHODS:
        def changed(base):
            q=[r for r in g if r[m+'_arm']!=r[base+'_arm']]
            return dict(count=len(q),first=q[0]['eid'] if q else None)
        out[m].update(gains=sum(r[m]>r['native'] for r in g),losses=sum(r[m]<r['native'] for r in g),
                      vs_frozen=changed('frozen'),vs_fixed_probe=changed('fixed_probe'))
        if m=='refresh':continue
        out[m]['refresh_vs_this']=dict(change=changed_from(g,m,'refresh'),
            gains=sum(r['refresh']>r[m] for r in g),losses=sum(r['refresh']<r[m] for r in g),
            delta_spl=mean(r['refresh_spl']-r[m+'_spl'] for r in g))
    return out


def changed_from(data,a,b):
    g=[r for r in data if r[a+'_arm']!=r[b+'_arm']]
    return dict(n=len(g),first=g[0]['eid'] if g else None)


def exposures(detail,method,trace):
    rows=[r for r in detail if r['method']==method]
    assert len(rows)==100
    flips=[dict(after_batch=q['batch'],scene=q['scene'],sector=z,preferred=v)
           for q in trace for z,v in q['after'].items() if q['before'][z]!=v]
    costs={}
    for source in ('55-chosen','55-control'):
        group=[q for q in rows if q['source']==source and int(q['takeovers'])]
        costs[source]=dict(takeovers=len(group),moves=sum(int(q['moves']) for q in group),
                           recorded_seconds=sum(float(q['since_takeover']) for q in group))
    total=sum(int(q['takeovers']) for q in rows)
    assert total==sum(q['takeovers'] for q in costs.values())
    return dict(flips=flips,probes=sum(q['probe'] for q in rows),cost_source=costs)


def rotations(blocks):
    for name,base in [('forward',blocks),('reverse',blocks[::-1])]:
        for i in range(len(base)):
            yield name,i,base[i:]+base[:i]


def run(checksum):
    assert sha(HERE/'design.json')==checksum and read(HERE/'design.json')==design()
    assert (ONLINE/'summary.json').is_file()
    cfg=read(HERE/'design.json')
    out={}
    details=[]
    lines=[]
    schedules=[]
    counts=cfg['initial']
    for stage in STAGES:
        data,blocks,logged=observations(stage,cfg['order'][stage])
        cases,detail,trace=evaluate(stage,counts,blocks,data,logged,True)
        n=Counter(r['sector'] for r in cases if r['physical'])
        if all(n[k]<=v for k,v in cfg['minimum'].items()):
            assert all(r['greedy_arm']==r['frozen_arm'] for r in cases)
        dd=stats(cases)
        for m in METHODS:dd[m].update(exposures(detail,m,trace[m]))
        runs=[]
        for name,i,order in rotations(blocks):
            g=evaluate(stage,counts,order,data,logged)[0]
            totals={m:sum(r[m] for r in g) for m in METHODS}
            runs.append(dict(stage=stage,direction=name,shift=i,**totals))
        sensitivity={}
        for method in METHODS:
            diffs=[q['refresh']-q[method] for q in runs]
            sensitivity[method]=dict(n=len(runs),min=min(diffs),median=median(diffs),
                  max=max(diffs),positive=sum(v>0 for v in diffs))
        assert all(dd[m]['success']==runs[0][m] for m in METHODS)
        out[stage]=dict(summary=dd,exposures=n,orders=sensitivity,trace=trace)
        schedules.extend(runs)
        details.extend(detail)
        lines.extend(cases)
        print(stage,n,{m:q['success'] for m,q in dd.items()})
        print('sensitivity',[sensitivity[m] for m in ['fixed_probe','once','frozen']])
    for name,records in [('paired',lines),('updates',details),('orders',schedules)]:
        table(HERE/(name+'.csv'),records)
    dump(HERE/'summary.json',out)


if __name__=='__main__':
    if sys.argv[1:]==['seal']:seal()
    elif len(sys.argv)==3 and sys.argv[1]=='audit':run(sys.argv[2])
    else:raise ValueError('seal | audit SHA256')
