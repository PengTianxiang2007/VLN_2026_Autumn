"""How much of the measured motion in a judge score can change the actual decision?"""
import argparse
from collections import Counter
import csv
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from paired import table,dump


def data(n,name):
    with (HERE/(name+str(n)+'.csv')).open() as f:return list(csv.DictReader(f))


def records(n):
    def key(r):return (r['block'],r['eid'],r['seed'])
    by={key(r):r for r in data(n,'proposals')}
    for r in data(n,'recheck'):
        if not int(r['feasible']) or r['reason']!='scored':continue
        t=by[key(r)]
        assert t['a_sha']!=t['b_sha'] and t['first']==r['first_changed'] and t['equal_score']==r['equal_score']
        assert t['feasible']==r['feasible'] and float(t['delta'])==-float(r['drop'])
        assert t['clear']==r['clear_by_score']
        x,y=float(r['needed']),float(r['drop'])
        assert x>0 and int(y>=x)==int(t['clear'])
        yield dict(eid=r['eid'],seed=100,block=r['block'],scene=r['scene'],m=int(r['window']),
                   need=x,drop=y,clear=int(t['clear']),new_single_below=int(r['raw_after_ok']),
                   first_changed=int(t['first']),tokens_before=int(t['before']),tokens_after=int(t['after']))


def aggregate(rows,bound):
    if not rows:return dict(n=0)
    ok=[r for r in rows if r['need']<=bound]
    over=[r for r in rows if r['need']>bound]
    def details(items):
        return dict(n=len(items),fixed=sum(r['drop']==0 for r in items),
                    lower=sum(r['drop']>0 for r in items),clears=sum(r['clear'] for r in items),
                    single=sum(r['new_single_below'] for r in items))
    return dict(all=details(rows),within=details(ok),above=details(over),n=len(rows),
                needed_median=median(r['need'] for r in rows),need_min=min(r['need'] for r in rows),
                need_max=max(r['need'] for r in rows),max_drop=max(r['drop'] for r in rows),
                windows=Counter(r['m'] for r in rows),
                drops_rounded=Counter(round(r['drop'],5) for r in rows),training_max=bound)


def main(n):
    base=list(records(44))
    assert len(base)==141
    bound=max(r['drop'] for r in base)
    rows=base if n==44 else list(records(n))
    out={'all':aggregate(rows,bound)}
    for k in sorted(set(r['block'] for r in rows)):
        out[k]=aggregate([r for r in rows if r['block']==k],bound)
    for r in rows:r['within_training_max']=int(r['need']<=bound)
    print(out['all'])
    table(HERE/f'leverage{n}.csv',rows)
    dump(HERE/f'leverage{n}.json',out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('number',choices=[44,45],type=int)
    main(p.parse_args().number)
