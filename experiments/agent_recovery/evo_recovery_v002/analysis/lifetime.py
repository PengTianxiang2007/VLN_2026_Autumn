"""Check the opt-in per-episode PNG eviction without using task outcomes."""
import csv
import hashlib
import importlib.util
from pathlib import Path
import sys
import argparse

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import read,dump,table
from core.paths import resource_root
from core.evo_expiry import expiry
from core.evo_handoff.stream import sample_before


def load_judge():
    src=resource_root()/'software/opennav-judges/moon/harness/history.py'
    spec=importlib.util.spec_from_file_location('evo_indices',src)
    judge=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(judge)
    return judge.sample_history_indices,hashlib.sha256(src.read_bytes()).hexdigest()


def audit():
    judge,sha=load_judge()
    drop=expiry()
    live=set()
    series=[]
    addresses=[]
    graph=[]
    for t in range(501):
        assert set(drop[t])<=live
        live.difference_update(drop[t])
        live.add(t)
        series.append(len(live))
        if t==500:
            assert live=={500}
            continue
        ids=judge(t)
        addresses.append(ids)
        assert set(ids)<=live
        assert set(range(max(0,t-64),t+1))<=live
        # The last-use test is exhaustive even for physically infeasible plans.
        for h in range(t+1,500):
            assert all(i>t or i in live for i in sample_before(h))
        graph.append(dict(t=t,full=t+1,retained=len(live),peak=max(series),released=len(drop[t])))
    assert max(series)==286
    table(HERE/'png_lifetime.csv',graph)
    return series,addresses,sha


def check(n,series,addresses):
    d,=BASE.glob(f'run_*_{n}_*')
    if not (d/'summary.json').exists():raise RuntimeError('Only for completed reports')
    with open(d/'paired.csv') as f:rows=list(csv.DictReader(f))
    assert len(rows)==(1536 if n==35 else 300)
    times=[]
    for r in rows:
        e=r['eid']
        head=OUT/d.name
        path=(head/('round'+r['block']) if n==35 else head/r['block']/'episodes')/('episode-'+e)
        s=read(path/'scored.json')
        t=s['t']
        assert t==int(r['t'])
        for q in s['checks']:
            assert q['frames']==addresses[q['t']]
        times.append(dict(block=r['block'],eid=e,seed=100,checks=len(s['checks']),full=t+1,
                          retained=max(series[:t+1]),end_before_discard=series[t],
                          full_sum=(t+1)*(t+2)//2,retained_sum=sum(series[:t+1])))
    table(HERE/f'png_lifetime_{n}.csv',times)
    def total(k):return sum(q[k] for q in times)
    return dict(episodes=len(times),checks=total('checks'),
                smaller=sum(q['retained']<q['full'] for q in times),
                peak=max(series),max_prefix=max(q['full'] for q in times),
                mean_before=total('full')/len(times),mean_after=total('retained')/len(times),
                delta_peak=1-total('retained')/total('full'),
                delta_duration=1-total('retained_sum')/total('full_sum'))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('study',choices=['35','55'])
    n=int(p.parse_args().study)
    series,addresses,sha=audit()
    u=check(n,series,addresses)
    u.update(judge=sha,peak_first_seen=series.index(max(series)))
    dump(HERE/f'png_lifetime_{n}.json',u)
    print(u)
