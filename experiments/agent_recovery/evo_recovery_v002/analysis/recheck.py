"""After a locked study, decompose a rescored proposal and inspect image addresses."""
import argparse
from collections import Counter
import csv
import math
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
Y=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import read,dump,table
from core.evo_handoff.stream import sample_before

TAU=2.54


def replace(prior,new):
    recent=prior[-3:]
    x=recent[-1]
    m=len(recent)
    r=sum(recent)/m
    threshold=m*(r-TAU)
    raw=x-new
    updated=(sum(recent[:-1])+new)/m
    assert r>TAU and math.isclose(r-raw/m,updated,abs_tol=1e-7)
    if abs(raw-threshold)>1e-6:assert (raw<threshold)==(updated>TAU)
    return dict(window=m,raw=x,risk=r,raw_new=new,risk_new=updated,drop=raw,needed=threshold,
             raw_after_ok=int(new<=TAU),raw_before_ok=int(x<=TAU),
             equal_score=int(x==new),unchanged_1e6=int(abs(x-new)<=1e-6),lower=int(new<x),
             held_by_window=int(new<=TAU<updated),rescued_by_window=int(updated<=TAU<new),
             clear_by_score=int(updated<=TAU))


def inspect(meta,s):
    e,b,t=meta['eid'],s['b'],s['t']
    assert e==s['eid'] and s['seed']==100 and s['alarm'] and s['checks'][-1]['t']==t
    reason=s['reason']
    row=dict(eid=e,seed=100,scene=meta['scene'],block=str(meta['block']),b=b,t=t,
         feasible=int(b is not None),reason=reason,context=s['context'],chosen=s['choice'],
         pending_first=s['pending'][0],probe_first=s['probe'][0],
         first_changed=int(s['probe'][0]!=s['pending'][0]),monitor_seconds=s['monitor_seconds'],
         probe_seconds=s['probe_seconds'],counter_seconds=s['counter_seconds'])
    if b is not None:
        k,=[v for v in s['checks'] if v['t']==b]
        slots=sample_before(b)
        assert k['risk']<=0 and 0<t-b<=64 and set(slots)<=set(k['frames'])
        if s['choice']=='V':assert s['outcomes']['live']['slots']==slots
        old=set(slots)-set(range(max(t-64,0),t+1))
        row.update(unique=len(set(slots)),age=t-b,old=len(old),old_slots=sum(j in old for j in slots),
                   times=' '.join(map(str,slots)))
    if reason=='scored':
        d=replace([v['score'] for v in s['checks']],s['counter']['score'])
        assert d['risk']==s['checks'][-1]['risk'] and d['risk_new']==s['counter']['risk']
        assert d['clear_by_score']==int(s['context']=='cleared') and s['probe']!=s['pending']
        row.update(d)
    else:
        assert reason in ('identical','stop') and s['counter'] is None
    return row


def summarize(rows):
    actual=[r for r in rows if r['reason']=='scored']
    feasible=[r for r in rows if r['feasible']]
    stats=dict(n=len(rows),reasons=Counter(q['reason'] for q in rows),
          contexts=Counter(q['context'] for q in rows),rescored=len(actual),
          extra_judge_seconds=sum(q['counter_seconds'] for q in actual),
          scored_first_changed=sum(q['first_changed'] for q in actual),
          unique_frames=Counter(q['unique'] for q in feasible),would_need_past64=sum(bool(r['old']) for r in feasible))
    if not actual:return stats
    keys=('raw_after_ok','raw_before_ok','equal_score','unchanged_1e6','lower','held_by_window',
          'rescued_by_window','clear_by_score')
    stats.update({k:sum(r[k] for r in actual) for k in keys})
    for k in ('raw','risk','raw_new','risk_new','drop','needed'):
        x=[v[k] for v in actual]
        stats[k]=dict(min=min(x),median=median(x),max=max(x))
    return stats


def main(number):
    study,=BASE.glob('run_*_'+str(number)+'_*')
    assert (study/'summary.json').is_file(),'Run only after the original report is complete'
    with (study/'paired.csv').open() as stream:records=list(csv.DictReader(stream))
    assert len(records)==(1536 if number==44 else 300)
    rows=[]
    for meta in records:
        if not int(meta['takeovers']):continue
        stage=meta['block']
        sub='round'+stage if number==44 else stage+'/episodes'
        q=read(Y/study.name/sub/('episode-'+meta['eid'])/'scored.json')
        rows.append(inspect(meta,q))
    report={}
    for key in ['all']+sorted(set(v['block'] for v in rows)):
        data=[r for r in rows if key=='all' or r['block']==key]
        q=summarize([r for r in data if r['feasible']])
        report[key]=dict(alarms=summarize(data),feasible=q)
        print(key,len(data),q['n'],q['rescored'],q.get('lower'),q.get('raw_after_ok'),
              q.get('clear_by_score'),q['unique_frames'],q['would_need_past64'])
    table(HERE/f'recheck{number}.csv',rows)
    dump(HERE/f'recheck{number}.json',report)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('number',type=int,choices=[44,45])
    main(p.parse_args().number)
