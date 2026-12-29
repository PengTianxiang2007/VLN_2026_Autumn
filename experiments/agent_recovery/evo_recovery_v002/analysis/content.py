"""Replace history only where the committed policy requested it. No policy export."""
import csv
from collections import Counter,defaultdict
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP))
from paired import describe,table,dump

SPLITS={43:['replica'],52:['r2r','rxr'],53:['middle'],54:['ends','middle'],55:['r2r','open','rxr']}
PAIRS={'total':('live','C'),'repeat':('P','C'),'content':('live','P')}


def replace(r):
    key='R' if r['choice']=='H' else 'C'
    assert r['choice'] in ('H','C') and str(r['seed'])=='100'
    out={k:r[k] for k in ['split','eid','scene','seed','state','sector','choice']}
    for suffix,fn in [('',int),('_spl',float)]:
        for a in ('C','H','R','live'):
            out[a+suffix]=fn(r[a+suffix])
        assert out['live'+suffix]==out[r['choice']+suffix]
        out['P'+suffix]=out[key+suffix]
        for name,(a,b) in PAIRS.items():
            out[name+suffix]=out[a+suffix]-out[b+suffix]
        assert abs(out['total'+suffix]-out['repeat'+suffix]-out['content'+suffix])<1e-8
    return out


def summary(data,views):
    n=len(data)
    tasks=defaultdict(list)
    for r in data:
        tasks[r['scene'],r['eid']].append(r)
    assert n and all(len(set(r['state'] for r in group))==len(group)==views for group in tasks.values())
    assert len(set(e for _,e in tasks))==len(tasks)
    out=dict(tasks=len(tasks),n=n,requested=sum(r['choice']=='H' for r in data),
             scores={a:describe(data,a) for a in ('C','P','live','R','H')})
    changes={}
    for name in PAIRS:
        per_building=defaultdict(Counter)
        for (b,_),group in tasks.items():
            per_building[b].update({'n':1,'d':sum(q[name] for q in group)})
        blocks=[(v['n'],v['d']) for b,v in sorted(per_building.items())]
        def effect(sample):
            return sum(t[1] for t in sample)/(views*sum(t[0] for t in sample))
        rng=random.Random(26012)
        draws=sorted(effect(rng.choices(blocks,k=len(blocks))) for _ in range(10000))
        plus=sum(r[name]==1 for r in data)
        minus=sum(r[name]==-1 for r in data)
        assert effect(blocks)==(plus-minus)/n
        changes[name]=dict(win=plus,loss=minus,delta_sr=effect(blocks),
                           delta_spl=sum(r[name+'_spl'] for r in data)/n,
                           scene_bootstrap95=[draws[249],draws[9749]] if len(blocks)>1 else None)
    assert changes['content']['win']+changes['content']['loss']<=out['requested']
    return dict(out,buildings=len(blocks),changes=changes)


def study(n):
    folder,=EXP.glob('run_*_'+str(n)+'_*')
    assert (folder/'summary.json').is_file()
    with (HERE/f'room_rows{n}.csv').open() as f:
        src=list(csv.DictReader(f))
    rows=[]
    outputs={}
    for split in SPLITS[n]:
        key=str(n)+'/'+split
        data=[replace(r) for r in src if r['split']==key]
        rows.extend(data)
        q=outputs[key]=summary(data,1 if n==55 else 2)
        print(key,q['requested'],'history out of',q['n'],'C,P,L',
              [q['scores'][a]['success'] for a in ('C','P','live')],q['changes']['content'])
    dump(HERE/f'content{n}.json',outputs)
    table(HERE/f'content{n}.csv',rows)


if __name__=='__main__':
    assert sys.argv[1:]
    for arg in sys.argv[1:]:study(int(arg))
