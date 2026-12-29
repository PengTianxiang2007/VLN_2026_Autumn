"""Check the cost, local signal, physical return and eventual success of every frozen choice."""
from collections import Counter
from statistics import mean
import sys
import math
from allocate import (HERE,BASE,ROOT,OUT,OUTPUT,OLD,FACE,ARMS,entries,allocate,prefix,policy,read,digest,
                      STAGES,path,sample_before,source,hash_json)
sys.path.insert(0,str(BASE/'run_20261226_27_avoid'))
from report import holm,event_diff
sys.path.insert(0,str(BASE/'run_20261226_05_transfer'))
from partition import task_list
from paired import describe,compare,table,dump,project,compact
from geometry import Walker
from core.evo_turnback.arc import bearing
from core.evo_turnback.revisit import observed

LABELS=('native','clear','old_h','orig12')+ARMS
REFERENCE=('native','initial','ninety','arrival')


def resolve(row,name,results):
    e=row['eid']
    if name.startswith('12_'):
        kind=name.split('_')[1]
        arm=results['outcomes'][kind]
    elif name=='22_V':
        place=OUTPUT/FACE.name/'eval/episodes'/('episode-'+e)
        arm=read(place/'V.json')
        assert read(place/'scored.json')['success']['V']==arm['success']
    else:
        place=OUT/'episodes'/('episode-'+e)
        arm=read(place/(name+'.json'))
        assert read(place/'scored.json')['success'][name]==arm['success']
    assert arm['episode_id']==e and arm['actions'].startswith(row['before'])
    cost=arm['elapsed']-arm.get('verify_seconds',0.)
    return arm,cost


def trajectories(w,ep,r,v):
    t=r['t']
    b=r['b']
    h=v['handback']
    seq=v['actions']
    pos=w.replay(ep,seq,v)
    route=ep['reference_path']
    dh,sh=project(pos[h],route)
    dt=project(pos[t],route)[0]
    actual=w.geodesic(pos[h])
    assert h==t+v['moves'] and h<len(seq)<=500 and seq[t:h]==r['rewind'][:h-t]
    assert set(r['rewind'][h-t:])<=set('LR')
    z=observed(seq[t:h],seq[h:h+32])
    label=z.label()
    bad=[p for p in pos[b:t+1] if project(p,route)[0]>1.]
    u=pos[h+1:h+33]
    off=[p for p in u if project(p,route)[0]>1.]
    forward=any(d<=1 and s-sh>=1 for d,s in (project(p,route) for p in u[:16]))
    facts=dict(event=int(label=='revisit'),unknown=int(label=='unknown'),near=int(any(math.dist(q,pos[t])<=1 for q in u)),
           outside=int(any(math.dist(q,pos[t])<=1 for q in off)),
           path=int(any(math.dist(q,p)<=.5 for p in bad for q in off)),
           resume=int(forward or (len(seq)-h<=16 and v['success'])),returned=int(dt>1 and dh<=1),
           eligible=int(dt>1 and dh<=1 and actual>=3),angle=bearing(seq[t:h]),d=dh,goal=actual,dt=dt)
    return facts,pos[h]


def collect():
    angles=policy()
    test=entries()
    assert all(digest(OUT/(k+'.json'))==read(OUT/(k+'.stamp'))['sha'] for k in ['jobs','decisions','sources'])
    assert all((OUT/'episodes'/('episode-'+r['eid'])/'scored.json').is_file() for r in read(OUT/'jobs.json'))
    assert (FACE/'eval.json').exists()
    jobs={q['eid']:q for q in read(OUT/'decisions.json')['choices']}
    allocation={q['eid']:q for q in read(OUT/'sources.json')}
    assert len(jobs)==len(allocation)==len(test)
    w=Walker(ROOT)
    db,_,_=task_list()
    rows=[]
    for k,e in test:
        s=read(path(k,e)/'scored.json')
        r=prefix(k,e)
        d=jobs[e]
        assert allocate(r,angles)==d
        refs=dict(allocation[e]['source'])
        assert source(k,r,d)==refs
        base='12_D' if r['alarm'] else '12_A'
        refs.update(native='12_A',orig12='12_'+s['choice'],clear=base,old_h='12_H' if r['rewind'] else base)
        row=dict(block=STAGES[k],eid=e,scene=s['outcomes']['A']['scene'],seed=100,t=r['t'],b=r['b'],
             possible=int(bool(r['rewind'])),alarm=int(r['alarm']),sol_full=None,sol_full_spl=None,
             sol_full_moves=None,sol_full_seconds=None,monitor_seconds=s['monitor_seconds'],monitor=len(s['checks']))
        for i,seq in enumerate(d['g']):row[f'g{i}_moves']=len(seq) if r['rewind'] else 0
        cached={}
        for tag in LABELS:
            ref=refs[tag]
            raw,cost=resolve(r,ref,s)
            if tag in ARMS and r['rewind']:
                assert raw['actions'][r['t']:raw['handback']]==d['arms'][tag]
                assert raw['slots']==sample_before(r['b'])
                assert ref=='22_V' or ref.startswith('new_')
                existing=read(OUTPUT/FACE.name/'eval/episodes'/('episode-'+e)/'V.json')
                assert raw['point']['rng']==existing['point']['rng']
            row.update({tag:raw['success'],tag+'_spl':raw['spl'],tag+'_source':ref,tag+'_moves':raw['moves'],
                tag+'_takeovers':int(ref!='12_A'),tag+'_elapsed':cost if ref!='12_A' else None,
                tag+'_capped':int(len(raw['actions'])==500)})
            if not raw['moves']:continue
            if ref not in cached:cached[ref]=trajectories(w,db[e],r,raw)
            for key,val in cached[ref][0].items():row[tag+'_'+key]=val
        if cached:
            xyz=[z[1] for z in cached.values()]
            row['drift']=max(math.dist(x,y) for x in xyz for y in xyz)
            assert row['drift']<1e-5
            val=[q[0]['eligible'] for q in cached.values()]
            row['eligible']=min(val)
            row['boundary']=max(val)-min(val)
            row['changed']=int(d['arms']['final']!=d['arms']['initial'])
        rows.append(row)
    return rows


def summarize(rows):
    assert len(rows)==100
    eligible=[q for q in rows if q['possible']]
    verified=[r for r in eligible if r['eligible']]
    stats=dict(n=len(rows),paired={k:compare(rows,k,'final',ci=k in REFERENCE) for k in LABELS if k!='final'},
           drift=max((r['drift'] for r in eligible),default=None),
           boundary=sum(r['boundary'] for r in eligible),changed=sum(r['changed'] for r in eligible))
    stats['holm']={m:holm({k:stats['paired'][k][m] for k in REFERENCE}) for m in ('p_episode','p_scene')}
    for k in LABELS:
        st=describe(rows,k)
        st.update(takeovers=sum(q[k+'_takeovers'] for q in rows),moves=sum(q[k+'_moves'] for q in rows),
            total_takeover_seconds=sum(q[k+'_elapsed'] or 0. for q in rows),capped=sum(q[k+'_capped'] for q in rows),
            differs_from_final=sum(q[k+'_source']!=q['final_source'] for q in rows),
            sources=Counter(q[k+'_source'] for q in rows))
        stats[k]=st
    terms=('event','unknown','near','outside','path','resume','returned')
    for tag,rr in [('possible',eligible),('verified',verified)]:
        v=dict(n=len(rr))
        for k in LABELS:
            arm=describe(rr,k)
            if k in ARMS or k=='old_h':
                arm.update({j:sum(q[k+'_'+j] for q in rr) for j in terms})
                a=len(rr)-arm['unknown']
                arm['events_per_known']=arm['event']/a if a else None
            v[k]=arm
        if rr:
            v['local']={t:event_diff(rr,'initial','final',t) for t in terms}
            both=[r for r in rr if not r['initial_unknown'] and not r['final_unknown']]
            v['known']=event_diff(both,'initial','final','event') if both else None
            v['paired']=compare(rr,'initial','final',ci=True)
        stats[tag]=v
    return stats


def main():
    data=collect()
    report={}
    for tag in STAGES[2:]:
        v=summarize([r for r in data if r['block']==tag])
        report[tag]=v
        print(tag,*(k+' '+compact(v[k]) for k in ('native','initial','ninety','arrival','final')))
        print(v['possible'].get('local',{}).get('event'),v['changed'],v['holm'])
    table(HERE/'paired.csv',data)
    dump(HERE/'summary.json',report)


if __name__=='__main__':main()
