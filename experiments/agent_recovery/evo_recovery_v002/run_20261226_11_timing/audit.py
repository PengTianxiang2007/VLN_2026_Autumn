"""Censored prefix diagnostic. Build candidates before consulting the route."""
import gzip
import json
import math
import os
from pathlib import Path
from statistics import median,mean
import sys
import tarfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent/'run_20261226_02_reentry'))
from report import records,native,BASE
from geometry import Walker
from paired import read,table,dump,project,describe,compact
from core.evo_handoff.recovery import starts
from core.evo_recovery import ACTIONS
from core.evo_recovery.m192_memory import history as review_history
from core.evo_continuation.reentry import letters


class View:
    def __init__(self,eid,frame):
        self.frame,self.left=frame,500-frame
        self.folder=BASE/f'episode-{eid}/rgb'

    def image(self,i):
        assert 0<=i<=self.frame
        return self.folder/f'{i:04d}.png'


def select(mem,prefix,eid,i):
    history=review_history(mem)[:i+1]
    cur=history[-1]
    t=cur['end']
    frames=[x for row in history for x in row['forks']]
    progress=dict(instruction=mem['progress']['instruction'],goals=mem['progress']['goals'],proof=cur['proof'])
    assert t<=len(prefix) and all(0<=x['at']<=t for x in frames) and all(x<=t for x in cur['proof'])
    assert t==len(''.join(r['executed'] for r in history))
    actions=[ACTIONS['SFLR'.index(x)] for x in prefix[:t]]
    state=dict(spatiotemporal=history,progress=progress)
    ids,paths,metadata=starts(View(eid,t),state,actions)
    return paths


def one(record,task,w):
    path,s,_,_=record
    eid=s['eid']
    with tarfile.open(path.parent/s['archive'],'r:') as arc:
        mem=json.load(arc.extractfile('memory.json'))
    hist=review_history(mem)
    early=next((i for i,r in enumerate(hist) if r['verdict']=='off'),None)
    late=next((i for i,r in enumerate(hist) if r['alarm']),None)
    if late is not None:assert early is not None and early<=late
    # Capture the available plans *first*, using only the causally available records.
    offers={i:select(mem,s['prefix_actions'],eid,i) for i in {early,late} if i is not None}
    base=native(eid)
    assert base['actions'].startswith(s['prefix_actions']) and base['seed']==s['seed']==100
    xy=w.replay(task,base['actions'],base)
    road=task['reference_path']
    proj=[project(x,road) for x in xy]
    off=next((i for i,(d,_) in enumerate(proj) if d>1.),None)
    row=dict(eid=eid,seed=100,scene=base['scene'],block=s['block'],departure=off,
             native=base['success'],native_spl=base['spl'],first=int(early is not None),alarm=int(late is not None))
    options=[]
    for label,i in [('first',early),('alarm',late)]:
        if i is None:continue
        signal=hist[i]
        t=signal['end']
        d,u=proj[t]
        goal=w.geodesic(xy[t])
        candidates=[]
        for a,seq in offers[i].items():
            if a==t:continue
            trail=base['actions'][:t]+letters(seq)
            new=w.trace(task,trail)
            assert len(new)==len(trail)+1 and math.dist(xy[t],new[t])<1e-5
            after,arc=project(new[-1],road)
            error=math.dist(xy[a],new[-1])
            q=dict(eid=eid,seed=100,kind=label,t=t,anchor=a,dt=d,da=proj[a][0],dh=after,
                   goal_t=goal,goal_h=w.geodesic(new[-1]),moves=len(seq),anchor_error=error,
                   first_crossed=off,corrected=int(d>1. and after<=1.),away=int(after<=1. and w.geodesic(new[-1])>=3.),
                   advance=arc-u)
            candidates.append(q)
            options.append(q)
        valid=[q for q in candidates if q['corrected']]
        data=dict(t=t,stop=int(signal['stop']),d=d,goal=goal,off=int(d>1.),near=int(goal<3.),
                  relative=t-off if off is not None else None,
                  candidates=len(candidates),can_return=int(bool(valid)),
                  can_nonterminal=int(any(x['away'] for x in valid)),
                  last_available=max((q['anchor'] for q in valid),default=None),
                  best_distance=min([x['dh'] for x in candidates]+[d]),
                  recent_returns=int(bool(candidates) and max(candidates,key=lambda x:x['anchor'])['corrected']))
        row.update({label+'_'+k:v for k,v in data.items()})
    if row['alarm']:row['delay']=row['alarm_t']-row['first_t']
    return row,options


def describe_events(rows,label):
    events=[r for r in rows if r[label]]
    off=[r for r in events if r[label+'_off']]
    lag=[r[label+'_relative'] for r in events if r['departure'] is not None]
    return dict(n=len(events),native=describe(events,'native'),ever_departed=len(lag),
                on_or_after=sum(v>=0 for v in lag),before=sum(v<0 for v in lag),
                median_delta_steps=median(lag) if lag else None,
                stopped=sum(r[label+'_stop'] for r in events),
                near=sum(r[label+'_near'] for r in events),
                off=len(off),return_possible=sum(r[label+'_can_return'] for r in off),
                return_nonterminal=sum(r[label+'_can_nonterminal'] for r in off),
                recent_returns=sum(r[label+'_recent_returns'] for r in off),
                options=sum(r[label+'_candidates'] for r in events))


def group(rows):
    subset=[r for r in rows if r['alarm']]
    changed=[r for r in subset if r['delay']]
    both=[r for r in subset if r['first_off'] and r['alarm_off']]
    pos=[r for r in rows if r['first'] and not r['alarm']]
    return dict(n=len(rows),native=describe(rows,'native'),departure=sum(r['departure'] is not None for r in rows),
                first=describe_events(rows,'first'),alarm=describe_events(rows,'alarm'),
                extra=describe_events(pos,'first'),changed=len(changed),
                median_delay_changed=median(r['delay'] for r in changed) if changed else None,
                shared_off=len(both),early_only=sum(r['first_can_return'] and not r['alarm_can_return'] for r in both),
                late_only=sum(r['alarm_can_return'] and not r['first_can_return'] for r in both),
                early_reachable=sum(r['first_can_return'] for r in both),late_reachable=sum(r['alarm_can_return'] for r in both),
                both_delayed=sum(r['delay']>0 for r in both))


def main():
    path=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/opennav100/rand100.json.gz'
    tasks={str(x['episode_id']):x for x in json.load(gzip.open(path))['episodes']}
    w=Walker(ROOT)
    rows=[]
    options=[]
    for rec in records():
        a,b=one(rec,tasks[rec[1]['eid']],w)
        rows.append(a);options.extend(b)
    assert len(rows)==len({r['eid'] for r in rows})==100
    info={'all':group(rows),'development':group([r for r in rows if r['block']!='confirm']),
          'confirm':group([r for r in rows if r['block']=='confirm'])}
    table(HERE/'timing.csv',rows)
    table(HERE/'options.csv',options)
    dump(HERE/'summary.json',info)
    print(info['all'])


if __name__=='__main__':main()
