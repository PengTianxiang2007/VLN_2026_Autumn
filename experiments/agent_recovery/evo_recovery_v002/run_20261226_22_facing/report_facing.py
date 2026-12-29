"""Compare arrival view and reinstated view on trajectories with identical translated paths."""
import argparse
import math
from statistics import mean,median
import sys
from prefixes import HERE,ROOT,OUT,inputs,causal,read,digest,path
sys.path.insert(0,str(HERE.parent/'run_20261226_21_relapse'))
from relapse import one
from geometry import Walker
from partition import task_list
from paired import compact,describe,compare,dump,table

LABELS=('A','D','P','H','B','V')


def geom(w,ep,s,v):
    arms=s['outcomes']
    normal=one(w,ep,s)
    alternate=one(w,ep,dict(s,outcomes=dict(arms,P=dict(v['B'],feedback='NA'),H=dict(v['V'],feedback='NA'))))
    p=arms['P']
    b=v['B']
    h=p['handback']
    u=b['handback']
    assert b['actions'][:u]==p['actions'][:u] and set(p['actions'][u:h])<=set('LR')
    physical=w.trace(ep,p['actions'][:h])
    drift=max(math.dist(physical[j],physical[u]) for j in range(u,h+1))
    assert drift<1e-5 and math.dist(b['point']['xyz'],physical[u])<1e-5
    result=dict(drift=drift,pre_d=normal['dt'],post_d=normal['dh'],goal=normal['goal'],
                stationary=normal['eligible'],alternative=alternate['eligible'],
                angle_before=normal['angle'],angle_after=alternate['angle'],
                old_view_pass=int(p['gap']<=25),saved=h-u)
    for old,new in [('P','B'),('H','V')]:
        for tag in ('left','revisit','alarm','common','resume'):
            result[old+'_'+tag]=normal[old+'_'+tag]
            result[new+'_'+tag]=alternate[old+'_'+tag]
    return result


def collect(part):
    dest=OUT/part
    entries=inputs(part)
    index=dest/'prefixes.json'
    assert digest(index)==read(dest/'launch.json')['protocol']['manifest']
    selected={r['eid']:r for r in read(index)}
    def folder(e):return dest/'episodes'/('episode-'+e)
    assert all((folder(e)/'scored.json').exists() for e in selected),'results locked'
    results=[]
    w=Walker(ROOT)
    db=task_list()[0]
    for k,e in entries:
        s=read(path(k,e)/'scored.json')
        arms=s['outcomes']
        r=causal(s)
        assert r==selected.get(e)
        row=dict(eid=e,seed=100,scene=arms['A']['scene'],block=s['block'],
             alarm=int(bool(s['context'])),possible=int(r is not None),sol_full=None,
             sol_full_spl=None,sol_full_steps=None,sol_full_seconds=None)
        if r:
            record=read(folder(e)/'scored.json')
            assert (record['eid'],record['seed'])==(e,100)
            new={a:read(folder(e)/(a+'.json')) for a in ['B','V']}
            assert new['B']['point']==new['V']['point']
            for a,v in new.items():
                assert v['actions'].startswith(r['before']+r['correction'])
                assert v['success']==record['success'][a] and v['moves']==len(r['correction'])
            row.update(t=r['t'],b=r['b'],**geom(w,db[e],s,new))
            arms=dict(arms,**new)
        for a in LABELS:
            tag=a if a in arms else ('D' if 'D' in arms else 'A')
            q=arms[tag]
            assert q['episode_id']==e
            row.update({a:q['success'],a+'_spl':q['spl'],a+'_effective':tag,
                a+'_takeovers':int(tag!='A'),a+'_moves':q['moves'],a+'_elapsed':q['elapsed'] if tag!='A' else None,
                a+'_replayed':q.get('total_seconds'),a+'_capped':int(len(q['actions'])==500),
                a+'_first':q['actions'][q['handback']:q['handback']+4] if tag!='A' else None})
        results.append(row)
    return results


def summary(rr):
    if not rr:return {'n':0}
    stats=dict(n=len(rr),**{a:describe(rr,a) for a in LABELS})
    for a,b in [('P','B'),('B','V'),('H','V'),('P','H'),('A','B'),('D','B')]:
        stats[b+'_vs_'+a]=compare(rr,a,b,ci=(a=='P' and b=='B'))
    stats.update(interaction=mean((q['V']-q['B'])-(q['H']-q['P']) for q in rr),
           capped={a:sum(q[a+'_capped'] for q in rr) for a in LABELS},
           gained_budget=sum(q.get('saved',0) for q in rr),
           seconds={a:sum(q[a+'_elapsed'] or 0 for q in rr) for a in LABELS})
    sampled=[q for q in rr if q['possible']]
    if sampled:
        valid=[q for q in sampled if None not in (q['angle_before'],q['angle_after'])]
        stats['physical']=dict(n=len(sampled),angle_n=len(valid),
            angle_before=median(q['angle_before'] for q in valid) if valid else None,
            angle_after=median(q['angle_after'] for q in valid) if valid else None,
            fixed=sum(q['angle_after']<q['angle_before'] for q in valid),
            drift=max(q['drift'] for q in sampled),
            flipped=sum(q['stationary']!=q['alternative'] for q in sampled),
            **{a:dict(revisit=sum(q[a+'_revisit'] is not None for q in sampled),
                   alarm=sum(q[a+'_alarm'] is not None for q in sampled),
                   left=sum(q[a+'_left'] for q in sampled),resume=sum(q[a+'_resume'] for q in sampled))
               for a in ('P','H','B','V')})
    return stats


def main():
    p=argparse.ArgumentParser()
    p.add_argument('part',choices=('dev','eval'))
    args=p.parse_args()
    rows=collect(args.part)
    data={}
    for label,blocks in [('dev',('first','second')),('open',('open',)),('transfer',('transfer',))]:
        rr=[r for r in rows if r['block'] in blocks]
        if not rr:continue
        data[label]=dict(all=summary(rr),possible=summary([q for q in rr if q['possible']]),
             returned=summary([q for q in rr if q.get('stationary') and q['alternative']]))
        for tag,s in data[label].items():
            if not s['n']:continue
            print(label,tag,*(a+' '+compact(s[a]) for a in LABELS))
    table(HERE/(args.part+'.csv'),rows)
    dump(HERE/(args.part+'.json'),data)

if __name__=='__main__':main()
