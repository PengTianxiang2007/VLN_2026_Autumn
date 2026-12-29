"""Describe the first progress beyond everything already reached at handback."""
import csv
import json
import math
import sys
from pathlib import Path
from statistics import mean,median

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
STUDY=BASE/'run_20261227_55_handoff_online'
OUT=ROOT/'outputs'/STUDY.relative_to(ROOT/'experiments')
sys.path[:0]=[str(BASE),str(BASE/'run_20261226_19_subgoal'),str(BASE/'run_20261226_24_rxr')]
from connectivity import connected
from paired import read,dump,table,project,describe
from geometry import Walker
import subgoal
from split import db as rxr
ARMS={'C':'original','H':'history','R':'repeat'}


def metadata(ep,fg,series,pts,h):
    assert series[h][0]<=1
    floor=series[h][1]
    far=max(s for d,s in series[:h+1] if d<=1)
    track=ep['reference_path']
    length=sum(math.dist(a,b) for a,b in zip(track,track[1:]))
    out=dict(at_h=float(floor),furthest=float(far),backlog=float(far-floor),
        length=length,tail_short=int(far+1>length),marker=None,mark_kind='not_annotated')
    assert out['backlog']>=0
    if fg is None:return out
    info=subgoal.marks(ep,fg)
    if not info:return dict(out,mark_kind='invalid')
    ends,arcs=info
    for k in ends:
        if arcs[k]>far+1 and all(math.dist(track[k],p)>1 for p in pts[:h+1]):
            return dict(out,marker=k,mark_kind='last' if k+1==len(track) else 'internal')
    return dict(out,mark_kind='none_left')


def movement(ep,common,stats,xyz,h,success):
    stops=len(xyz)-h-1
    assert 0<stops<=500-h
    def first(key):
        threshold=common[key]+1
        return next((i for i,(d,p) in enumerate(stats[h+1:],1) if d<=1 and p>=threshold),None)
    here,beyond=first('at_h'),first('furthest')
    if beyond is not None:
        assert here is not None and here<=beyond and not common['tail_short']
    def hit(i,n):return int(i is not None and i<=n)
    result=dict(local_at=here,new_at=beyond,
                 local16=hit(here,16),new16=hit(beyond,16),local32=hit(here,32),new32=hit(beyond,32),
                 resume16=int(bool(hit(here,16) or (success and stops<=16))),
                 mark32=None,mark_at=None)
    if common['marker'] is not None:
        target=ep['reference_path'][common['marker']]
        tick=next((i for i,p in enumerate(xyz[h+1:],1) if math.dist(p,target)<=1),None)
        result.update(mark32=hit(tick,32),mark_at=tick)
    return result


def trial(w,ep,fg,r,refs):
    e=r['eid']
    block=r['block']
    s=read(OUT/block/'episodes'/('episode-'+e)/'scored.json')
    live=s['live']
    h,t=live['handback'],s['t']
    assert h==int(r['h']) and h-t==len(s['plan'])==int(r['moves']) and s['plan']
    chosen=live['selected']
    assert chosen in ('original','history')
    shared=None
    data=[]
    for key,arm in ARMS.items():
        curr=arm==chosen
        q=live if curr else s['controls'][arm]
        ref=refs[block,e,arm]
        assert ref['chosen']==str(int(curr))
        assert q['success']==int(ref['success']) and q['spl']==float(ref['spl'])
        assert q['episode_id']==e and live['start_hash']==q['start_hash'] and q['handback']==h
        assert q['actions'][:h]==s['prefix_actions']+s['plan']
        xyz=w.replay(ep,q['actions'],q)
        pos=[p.tolist() for p in xyz[:h+1]]
        coords=[project(p,ep['reference_path']) for p in xyz]
        assert coords[t][0]>1 and coords[h][0]<=1 and w.geodesic(xyz[h])>=3
        if shared is None:
            shared=pos
            common=metadata(ep,fg,coords,xyz,h)
        assert pos==shared
        step=movement(ep,common,coords,xyz,h,q['success'])
        assert step['resume16']==int(ref['resume16'])
        one=dict(block=block,eid=e,scene=r['scene'],seed=100,role=key,selected=int(curr),t=t,h=h,
           native=int(r['native']),native_spl=float(r['native_spl']),success=q['success'],spl=q['spl'],
           steps=q['steps'],takeovers=1,moves=h-t,total_moves=h-t,
           seconds=float(ref['seconds_since_takeover']),time_from='alarm' if curr else 'reverse',
           sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None,**common,**step)
        data.append(one)
    return data


def summary(rows):
    if not rows:return dict(n=0)
    def count(k):return sum(r[k] or 0 for r in rows)
    final=[r for r in rows if r['mark_kind']=='last']
    ans=dict(n=len(rows),score=dict(success=count('success'),sr=mean(r['success'] for r in rows),
           spl=mean(r['spl'] for r in rows)),native=describe(rows,'native'),markers=sum(r['marker'] is not None for r in rows),
           final_markers=len(final),last_hits=sum(v['mark32'] for v in final),
           mean_backlog=mean(v['backlog'] for v in rows),median_backlog=median(v['backlog'] for v in rows),
           behind1=sum(v['backlog']>=1 for v in rows),
           **{k:count(k) for k in ('tail_short','mark32','local16','new16','local32','new32','resume16')})
    for n in (16,32):
        key='new'+str(n)
        ans[key+'_table']={'progress'+str(i)+'_success'+str(j):sum(v[key]==i and v['success']==j for v in rows)
                             for i in (0,1) for j in (0,1)}
    return ans


def load(name):
    with (STUDY/(name+'.csv')).open() as f:return list(csv.DictReader(f))


def main():
    assert (STUDY/'summary.json').exists() and (BASE/'run_20261227_60_learn_boundary/decisions.json').exists()
    data=load('paired')
    refs={(v['block'],v['eid'],v['role']):v for v in load('arms')}
    tasks,fg=subgoal.source()
    guides=rxr()
    w=Walker(ROOT)
    all_records,report=[],{}
    for g in ('r2r','open','rxr'):
        cases=[r for r in data if r['block']==g]
        assert len(cases)==len({r['eid'] for r in cases})==100
        known=[q for q in cases if connected(q)]
        physical=[q for q in known if int(q['physical'])]
        outside=[q for q in physical if float(q['dt'])>1.]
        back=[q for q in outside if int(q['returned'])]
        valid=[q for q in back if int(q['eligible'])]
        assert len(valid)==sum(int(r['eligible']) for r in known)
        rows=[]
        for r in valid:
            ep=(guides if g=='rxr' else tasks)[r['eid']]
            rows+=trial(w,ep,None if g=='rxr' else fg,r,refs)
        all_records+=rows
        assert len(rows)==3*len(valid)
        ans=dict(n=len(cases),disconnected=len(cases)-len(known),
                 alarm=sum(int(q['alarm']) for q in known),physical=len(physical),
                 alarm_off=len(outside),returned=len(back),eligible=len(valid),
                 stats={k:summary([q for q in rows if q['role']==k]) for k in ARMS},
                 selected=summary([q for q in rows if q['selected']]))
        report[g]=ans
        print(g,[ans[k] for k in ('disconnected','alarm','physical','alarm_off','returned','eligible')],ans['selected'])
    table(HERE/'beyond.csv',all_records)
    dump(HERE/'beyond.json',report)


if __name__=='__main__':main()
