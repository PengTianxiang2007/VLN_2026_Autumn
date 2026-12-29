"""Recreate the actually proposed/executed action histories independently of the score model."""
from collections import Counter
import gzip
import json
import math
from statistics import mean
from report import load,ASSET,HERE,ROOT,OUT,STAGES
from paired import project,compare,table,dump
from geometry import Walker


def analyze(w,task,s):
    road=task['reference_path']
    a=s['outcomes']['A']
    native=w.replay(task,a['actions'],a)
    ref=[project(x,road) for x in native]
    t=s['steps']
    chosen=s['outcomes'][s['choice']]
    off=next((i for i,(d,u) in enumerate(ref) if d>1.),None)
    row=dict(eid=s['eid'],seed=s['seed'],scene=a['scene'],block=s['block'],context=s['context'],
             native=a['success'],native_spl=a['spl'],online=chosen['success'],online_spl=chosen['spl'],
             departure=off,alarm=int(bool(s['context'])),choice=s['choice'],moves=chosen['moves'])
    if not s['context']:return row,[]
    d,u=ref[t]
    b=(s['anchor'] or {}).get('frame')
    row.update(t=t,dt=d,st=u,goal_t=w.geodesic(native[t]),anchor=b,anchor_d=ref[b][0] if b is not None else None,
               delay=t-off if off is not None else None,off=int(d>1.))
    trials=[]
    for arm,v in s['outcomes'].items():
        xyz=native if arm=='A' else w.replay(task,v['actions'],v)
        h=v['handback']
        assert h==t+v['moves'] and h<len(xyz)-1
        dh,sh=project(xyz[h],road)
        gh=w.geodesic(xyz[h])
        follow=[project(p,road) for p in xyz[h+1:h+17]]
        ok16=int(v['success'] and len(v['actions'])-h<=16)
        advance=int(any(d1<=1. and s1-sh>=1. for d1,s1 in follow))
        q=dict(eid=s['eid'],seed=s['seed'],scene=a['scene'],block=s['block'],context=s['context'],arm=arm,
               selected=int(s['choice']==arm),t=t,h=h,anchor=b,dt=d,dh=dh,goal_t=row['goal_t'],goal_h=gh,
               error=math.dist(native[b],xyz[h]) if v['moves'] else None,returned=int(d>1. and dh<=1.),
               gain=sh-u,adv16=advance,ok16=ok16,resume16=int(advance or ok16),
               was_near=int(gh<3.),feedback=v['feedback'],moves=v['moves'],success=v['success'],spl=v['spl'],
               first=''.join(x[0].upper() for x in v['initial']),gap=v['gap'])
        trials.append(q)
        if arm==s['choice']:
            row.update({k:q[k] for k in ('h','dh','goal_h','error','returned','gain','adv16','ok16','resume16','was_near','feedback','gap')})
    return row,trials


def count(trials):
    physical=[x for x in trials if x['moves']]
    returned=[x for x in physical if x['returned']]
    moving=[x for x in returned if not x['was_near']]
    return dict(n=len(trials),physical=len(physical),started_off=sum(x['dt']>1 for x in physical),
                at_anchor=sum(x['error']<=.5 for x in physical),verified=sum(x['gap']<=25 for x in physical),
                actual_return=len(returned),return_not_near=len(moving),resume=sum(x['resume16'] for x in moving),
                success_on_away=sum(x['success'] for x in moving),
                mean_arc_gain=mean(x['gain'] for x in physical) if physical else None,
                judge_vs_final=Counter(x['feedback']+'_'+str(x['success']) for x in trials),
                judge_vs_local=Counter(x['feedback']+'_'+str(x['resume16']) for x in trials))


def main():
    items,_=load()
    db={str(e['episode_id']):e for e in json.load(gzip.open(ASSET/'r2r/val_unseen/val_unseen.json.gz'))['episodes']}
    w=Walker(ROOT)
    rows=[]
    trials=[]
    for _,s in items:
        a,b=analyze(w,db[s['eid']],s)
        rows.append(a)
        trials.extend(b)
    info={}
    for name in ('development','open','transfer','holdout','paired_transfer'):
        phases=STAGES[:2] if name=='development' else STAGES[3:] if name=='paired_transfer' else (name,)
        group=[r for r in rows if r['block'] in phases]
        if not group:continue
        accepted=[r for r in group if r['alarm']]
        sample=[r for r in trials if r['block'] in phases]
        result=dict(n=len(group),primary=compare(group,'native','online'),
                    native_departures=sum(r['departure'] is not None for r in group),
                    alarms=len(accepted),off=sum(r['off'] for r in accepted),
                    native_failed_alerts=sum(not r['native'] for r in accepted),
                    alerted_after=sum(r['delay'] is not None and r['delay']>=0 for r in accepted),
                    deployed=count([r for r in sample if r['selected']]),
                    by_arm={a:count([r for r in sample if r['arm']==a]) for a in ('A','D','C','W','P','H')})
        info[name]=result
        print(name,result['deployed'])
    if rows:
        dest=HERE if len(rows)==397 else OUT
        dump(dest/'geometry.json',info)
        table(dest/'geometry.csv',rows)
        if trials:table(dest/'branches.csv',trials)


if __name__=='__main__':main()
