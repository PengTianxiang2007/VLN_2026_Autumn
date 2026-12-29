"""Do not give the self-observer any privileged fields. Compare with independent 3D rollback later."""
import argparse
from collections import Counter
from pathlib import Path
import math
from statistics import mean
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
def grp(i):
    d,=BASE.glob(f'run_20261226_{i}_*')
    return d
sys.path[:0]=[str(ROOT),str(BASE),str(grp('05'))]
from paired import read,dump,table,project
from partition import task_list
from geometry import Walker
from core.evo_turnback.revisit import observed


def analyze(w,ep,s,arm,v):
    t=s['steps']
    h=v['handback']
    a=v['actions']
    assert a[:t]==s['prefix_actions'] and 0<t<h<len(a)
    forecast=observed(a[t:h],a[h:h+32])
    signal=forecast.label()
    xyz=w.replay(ep,a,v)
    route=ep['reference_path']
    dt=project(xyz[t],route)[0]
    dh=project(xyz[h],route)[0]
    close=[q for q in xyz[h+1:h+33] if math.dist(q,xyz[t])<=1.]
    return dict(block=s['block'],eid=s['eid'],scene=v['scene'],seed=s['seed'],arm=arm,
            selected=int(arm==s['choice']),t=t,h=h,steps=forecast.n,
            observed=signal,when=forecast.first,actual=math.dist(xyz[t],xyz[h]),
            estimated=math.hypot(*forecast.handoff),eligible=int(dt>1. and dh<=1. and w.geodesic(xyz[h])>=3.),
            near=int(bool(close)),outside=int(any(project(q,route)[0]>1. for q in close)),
            success=v['success'],spl=v['spl'])


def metrics(rows):
    def confusion(label):
        tp=sum(q['observed']=='revisit' and q[label] for q in rows)
        positive=sum(q['observed']=='revisit' for q in rows)
        real=sum(q[label] for q in rows)
        return dict(tp=tp,fp=positive-tp,fn=real-tp,tn=len(rows)-positive-real+tp,
                   precision=tp/positive if positive else None,recall=tp/real if real else None,
                   unknown_positive=sum(q['observed']=='unknown' and q[label] for q in rows))
    return dict(n=len(rows),near=confusion('near'),outside=confusion('outside'),
        labels=Counter(q['observed'] for q in rows),
        outcomes=Counter(q['observed']+'_'+str(q['success']) for q in rows),
        selected=sum(q['selected'] for q in rows),
        mean_error=mean(abs(q['actual']-q['estimated']) for q in rows) if rows else None)


def collect(n,split):
    sys.path.insert(0,str(grp('12' if n=='22' else n)))
    from run import groups,path,checkpoint
    entries=[(k,e) for k,block in enumerate(groups()) for e in block if (k<2)==(split=='dev')]
    assert checkpoint(2).is_file()
    if n=='17':
        assert all((OUT/grp('18').name/f/'published.json').is_file() for f in ('local','terminal'))
    if n=='22':assert (grp('22')/(split+'.json')).exists()
    assert all((path(k,e)/'scored.json').is_file() for k,e in entries)
    db=task_list()[0]
    w=Walker(ROOT)
    rows=[]
    for k,e in entries:
        s=read(path(k,e)/'scored.json')
        if not s['anchor']:continue
        assert s['eid']==e and s['seed']==100
        for a in ('BV' if n=='22' else 'PH'):
            v=read(OUT/grp(n).name/split/'episodes'/('episode-'+e)/(a+'.json')) if n=='22' else s['outcomes'][a]
            rows.append(analyze(w,db[e],s,a,v))
    return rows


def main():
    p=argparse.ArgumentParser()
    p.add_argument('n',choices=['12','17','22'])
    p.add_argument('split',choices=['dev','eval'])
    args=p.parse_args()
    rows=collect(args.n,args.split)
    info={}
    for phase,blocks in [('dev',('first','second')),('open',('open',)),('transfer',('transfer','holdout'))]:
        rs=[r for r in rows if r['block'] in blocks]
        if not rs:continue
        data={}
        for a in sorted(set(r['arm'] for r in rs)):
            rr=[r for r in rs if r['arm']==a]
            data[a]=dict(all=metrics(rr),returned=metrics([r for r in rr if r['eligible']]),
                         selected=metrics([r for r in rr if r['selected']]))
            m=data[a]['all']
            print(phase,a,m['n'],m['near'],m['outcomes'])
        info[phase]=data
    stem=args.n+'_'+args.split
    dump(HERE/(stem+'.json'),info)
    table(HERE/(stem+'.csv'),rows)


if __name__=='__main__':main()
