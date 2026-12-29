"""Separate the best two-cell policy, fitting error and lost information.

All upper bounds use held-out labels. This file never writes a deployable choice.
"""
import argparse
from collections import defaultdict
import csv
from itertools import product
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE))
from paired import compare,describe,dump,table
from connectivity import connected


def rows(n,file):
    d,=BASE.glob('run_*_'+str(n)+'_*')
    assert (d/'summary.json').exists(),'Score and unblind the actual study first'
    with (d/file).open() as f: return list(csv.DictReader(f))


def solve(g):
    """g contains only binary realized rewards, the prescribed input and a discrete cell."""
    assert g
    group=defaultdict(list)
    for r in g:
        group[r['sector']].append(r)
        assert r['live']==r[r['choice']]
    c,h,t,y=[sum(r[k] for r in g) for k in ('C','H','R','live')]
    hi=sum(max(r['C'],r['H']) for r in g)
    fixed=max(c,h)
    best3=max(fixed,t)
    details=[]
    for z,a in sorted(group.items()):
        choice,={v['choice'] for v in a}
        up=sum(r['H']>r['C'] for r in a)
        down=sum(r['C']>r['H'] for r in a)
        delta=sum(r['H']-r['C'] for r in a)
        lost=max(0,delta if choice=='C' else -delta)
        assert delta==up-down
        details.append(dict(cell=z,choice=choice,n=len(a),H_wins=up,C_wins=down,net=delta,
                            fitting_gap=lost,within=min(up,down)))
    score=lambda p:sum(r[p[r['sector']]] for r in g)
    # Exhaustive enumeration checks the formula. No map is saved.
    best=max(score(dict(zip(group,arms))) for arms in product(('C','H'),repeat=len(group)))
    room=best-fixed
    assert 2*room==sum(abs(q['net']) for q in details)-abs(h-c)
    fit=sum(q['fitting_gap'] for q in details)
    remain=sum(q['within'] for q in details)
    assert best-y==fit and hi-best==remain and hi>=best>=fixed and y<=best
    assert y-best3==room-fit-(best3-fixed)
    assert hi-fixed==min(sum(r['C']>r['H'] for r in g),sum(r['C']<r['H'] for r in g))
    return dict(n=len(g),C=c,H=h,R=t,selected=y,F=fixed,F3=best3,B=best,O=hi,
                disagreements=sum(r['C']!=r['H'] for r in g),room=room,within=remain,
                fitting_gap=fit,repeat_advantage=best3-fixed,net_vs_three=y-best3),details


def transform(n,r):
    physical=n!=55 or r['physical']=='1'
    active=r['choice' if n==55 else ('arm' if n==25 else 'policy')]
    cell=r['sector'] if physical else 'fixed'
    if physical:
        assert cell in ('turned','straight') and active in ('original','history')
    y='live' if n==55 else 'chosen'
    q=dict(eid=r['eid'],scene=r['scene'],seed=r['seed'],state=r.get('state','online'),sector=cell,
           choice='H' if active=='history' else 'C')
    for tag,key in [('C','original'),('H','history'),('R','repeat'),('live',y)]:
        q[tag]=int(r[key])
        q[tag+'_spl']=float(r[key+'_spl'])
        assert q[tag] in (0,1) and 0<=q[tag+'_spl']<=q[tag]+1e-6
    if not physical:
        assert len({(q[k],q[k+'_spl']) for k in ('C','H','R','live')})==1
        q['choice']='C'
    assert q['live_spl']==q[q['choice']+'_spl']
    return q


def subsets(n):
    if n==25:yield 'pilot',rows(n,'per_orientation.csv')
    if n==43:yield 'replica',rows(n,'choices.csv')
    if n==52:
        for s in ('r2r','rxr'):yield s,rows(n,s+'_choices.csv')
    if n in (53,54):
        data=rows(n,'conditions.csv')
        yield 'middle',[q for q in data if q['state'] in ('deg30','deg60')]
        if n==54:
            yield 'ends',[q for q in data if q['state'] in ('aligned','side')]
            yield 'all',data
    if n==55:
        data=rows(n,'paired.csv')
        for s in ('open','r2r','rxr'):
            g=[q for q in data if q['block']==s]
            assert len(g)==100
            yield s,g
            for f in ('physical','eligible'):
                yield s+'/'+f,[q for q in g if q[f]=='1' and (f!='eligible' or connected(q))]


def drift56():
    src=rows(56,'paired.csv')
    report={}
    records=[]
    for stage in ('r2r','open','rxr'):
        group=[v for v in src if v['block']==stage]
        assert len(group)==100
        cooked=[]
        for r in group:
            r=dict(r,drift=int(r['drift']),live=int(r['live']),explore=int(r['explore']),
                   live_spl=float(r['live_spl']),explore_spl=float(r['explore_spl']))
            before=r['allocated']!=r['live_plan']
            after=r['explore_plan']!=r['live_plan']
            assert r['drift'] or before==after
            cooked.append(r)
            records.append(dict(eid=r['eid'],seed=r['seed'],block=stage,source=r['source'],scene=r['scene'],
                assigned_change=int(before),executed_change=int(after),drift=r['drift'],
                gain=r['explore']-r['live'],delta_spl=r['explore_spl']-r['live_spl']))
        vs=lambda a:compare(a,'live','explore',ci=True)
        report[stage]=dict(all=vs(cooked),exact=vs([q for q in cooked if not q['drift']]),
                           drift=vs([q for q in cooked if q['drift']]),
                           assigned=sum(r['allocated']!=r['live_plan'] for r in cooked),
                           actual=sum(r['explore_plan']!=r['live_plan'] for r in cooked))
        print(stage,'assigned',report[stage]['assigned'],'actual',report[stage]['actual'],'drift',report[stage]['drift']['n'])
    table(HERE/'drift56.csv',records)
    dump(HERE/'drift56.json',report)


def main(n):
    if n==56:return drift56()
    groups=[]
    cells=[]
    events=[]
    for key,g in subsets(n):
        if not g:continue
        terms=[transform(n,r) for r in g]
        assert len(terms)==len({(a['eid'],a['seed'],a['state']) for a in terms})
        summary,detail=solve(terms)
        k=str(n)+'/'+key
        base=dict(split=k,tasks=len({r['eid'] for r in terms}),buildings=len({r['scene'] for r in terms}))
        scores={s+'_spl':describe(terms,s)['spl'] for s in ('C','H','R','live')}
        groups.append(dict(base,**summary,**scores))
        cells.extend(dict(split=k,**v) for v in detail)
        events.extend(dict(split=k,**v) for v in terms)
        print(k,summary)
    for name,data in [('room',groups),('room_cells',cells),('room_rows',events)]:
        table(HERE/(name+str(n)+'.csv'),data)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('n',nargs='+',type=int,choices=[25,43,52,53,54,55,56])
    for n in parser.parse_args().n:main(n)
