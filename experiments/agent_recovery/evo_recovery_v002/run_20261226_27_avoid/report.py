"""Matched analysis only after the two result sets and the held decision file are sealed."""
from collections import Counter
import csv
from statistics import mean
from replay import (HERE,BASE,OLD,NEW,DEST,CONTROLS,hash_json,groups,read,observation,
                    control,digest,locked_sources,STAGES)
from paired import compare,describe,table,dump,compact,exact
from itertools import product

EVENTS=BASE/'run_20261226_23_odometry'
POLICIES=('native','orig12','clear')+CONTROLS


def load(p):
    with p.open() as f:return list(csv.DictReader(f))


def holm(p):
    order=sorted(p,key=p.get)
    level=0.
    result={}
    for i,k in enumerate(order):
        level=max(level,min(1.,(len(order)-i)*p[k]))
        result[k]=level
    return result


def data():
    locked_sources()
    assert digest(DEST/'held.json')==read(DEST/'held.stamp')['sha']
    choices=read(DEST/'held.json')
    model=read(DEST/'published.json')
    task={s['eid']:s for s in load(OLD/'paired.csv')}
    facing={s['eid']:s for s in load(NEW/'eval.csv')}
    local={(s['eid'],s['arm']):s for m in ('12','22') for s in load(EVENTS/(m+'_eval.csv'))}
    assert len(task)==297 and len(facing)==len(choices)==200 and set(facing)==set(choices)
    rows=[]
    for k in (2,3):
        for e in groups()[k]:
            seq=observation(k,e)
            v=choices[e]
            assert (STAGES[k],hash_json(seq),control(seq,model))==(v['stage'],v['prefix'],v['decisions'])
            r,s=task[e],facing[e]
            assert (s['scene'],s['seed'],s['block'])==(r['scene'],'100',STAGES[k]) and r['block']==s['block']
            feasible=int(s['possible'])
            assert feasible==int(seq not in ('A','D'))==int(r['possible'])
            row=dict(eid=e,scene=s['scene'],block=s['block'],seed=100,possible=feasible,
                eligible=int(feasible and int(s['stationary']) and int(s['alternative'])),
                alarm=int(r['alarm']),t=s['t'],b=s['b'],sol_full=None,sol_full_spl=None,
                sol_full_moves=None,sol_full_seconds=None)
            labels=dict(v['decisions'],native='A',orig12=r['choice'],clear=s['D_effective'])
            for tag in POLICIES:
                a=labels[tag]
                assert a in ('A','D','H','V') and a==s[a+'_effective']
                row[tag]=int(s[a])
                row[tag+'_spl']=float(s[a+'_spl'])
                row[tag+'_moves']=int(s[a+'_moves'])
                row[tag+'_arm']=a
                row[tag+'_takeovers']=int(a!='A')
                row[tag+'_seconds']=float(s[a+'_elapsed']) if a!='A' else None
                if a not in ('H','V'):continue
                q=local[e,a]
                assert q['success']==s[a] and q['scene']==s['scene']
                row[tag+'_event']=int(q['observed']=='revisit')
                row[tag+'_unknown']=int(q['observed']=='unknown')
                for f in ('outside','near'):row[tag+'_'+f]=int(q[f])
                row[tag+'_path']=int(bool(s[a+'_revisit']))
                row[tag+'_resume']=int(s[a+'_resume'])
            assert row['orig12']==int(r['online']) and row['native']==int(r['native'])
            rows.append(row)
    return rows


def event_diff(rr,x,y,name):
    from collections import defaultdict
    ss=defaultdict(int)
    diff=[]
    for r in rr:
        d=r[y+'_'+name]-r[x+'_'+name]
        diff.append(d)
        ss[r['scene']]+=d
    values=list(ss.values())
    net=sum(diff)
    n=len(rr)
    assert n>0
    p=sum(abs(sum(i*j for i,j in zip(values,sign)))>=abs(net) for sign in product((-1,1),repeat=len(values)))/2**len(values)
    inc,dec=diff.count(1),diff.count(-1)
    return dict(n=n,measure=name,before=sum(r[x+'_'+name] for r in rr),after=sum(r[y+'_'+name] for r in rr),
        rise=inc,drop=dec,delta=net/n,p_episode=exact(inc,dec),p_scene=p)


def summary(rows):
    assert len(rows)==100
    controls=('native','best_fixed','initial')
    feasible=[r for r in rows if r['possible']]
    away=[r for r in rows if r['eligible']]
    p={k:compare(rows,k,'adaptive',ci=k in controls) for k in POLICIES if k!='adaptive'}
    result=dict(n=len(rows),paired=p,holm={name:holm({k:p[k][name] for k in controls}) for name in ('p_episode','p_scene')})
    for k in POLICIES:
        v=describe(rows,k)
        v.update(arms=Counter(r[k+'_arm'] for r in rows),changes=sum(r[k+'_arm']!=r['adaptive_arm'] for r in rows),
                 moves=sum(r[k+'_moves'] for r in rows),interventions=sum(r[k+'_takeovers'] for r in rows),
                 original_arm_elapsed=sum(r[k+'_seconds'] or 0 for r in rows))
        result[k]=v
    for group,rr in [('feasible',feasible),('eligible',away)]:
        both=[r for r in rr if not r['adaptive_unknown'] and not r['initial_unknown']]
        v=dict(n=len(rr),paired_both_known=event_diff(both,'initial','adaptive','event') if both else None)
        if rr:
            v['change']={f:event_diff(rr,'initial','adaptive',f) for f in ('event','near','outside','path','resume','unknown')}
        for k in POLICIES:
            a=describe(rr,k)
            if k in CONTROLS:
                a.update({f:sum(r[k+'_'+f] for r in rr) for f in ('event','near','outside','path','resume','unknown')})
                a['events_recognized']=a['event']/(len(rr)-a['unknown']) if a['unknown']<len(rr) else None
            v[k]=a
        result[group]=v
    return result


def main():
    rows=data()
    table(HERE/'held.csv',rows)
    result={}
    for tag in STAGES[2:]:
        s=summary([r for r in rows if r['block']==tag])
        result[tag]=s
        print(tag,*(k+' '+compact(s[k]) for k in ('native','initial','best_fixed','adaptive')))
        print('event',s['feasible'].get('change',{}).get('event'),'arms',s['adaptive']['arms'],'Holm',s['holm'])
    dump(HERE/'held.json',result)


if __name__=='__main__':main()
