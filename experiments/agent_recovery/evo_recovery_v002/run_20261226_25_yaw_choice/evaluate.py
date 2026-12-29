"""Treat two orientations of one trajectory as one paired experimental unit."""
from collections import Counter
import importlib.util
from statistics import mean
from learn import BASE,HERE,DEST,data,keys,STATES,OPTIONS,path,read,table,digest,once
from paired import describe,dump,compact
from core.evo_turnback.choice import prefer,pooled
spec=importlib.util.spec_from_file_location('cross',BASE/'run_20261226_04_crossed/report.py')
cross=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cross)
SCORES=(*OPTIONS,'fixed','pooled','chosen')


def evaluate():
    release=read(DEST/'published.json')
    assert release['bank']==digest(DEST/'G2.json') and release['controls']==digest(DEST/'controls.json')
    records=[r for r in data() if r['src']=='new']
    bank=read(DEST/'G2.json')
    ctrl=read(DEST/'controls.json')
    assert ctrl['policy']=={k:prefer(v) for k,v in bank.items()} and ctrl['pooled']==prefer(pooled(bank))
    commit=[]
    for r in records:
        for state in STATES:
            group,angle=keys(r,state)
            commit.append(dict(eid=r['eid'],state=state,angle=angle,sector=group,arm=prefer(bank[group])))
    once(DEST/'committed.json',commit)
    assert len(commit)==82 and len(set(q['eid'] for q in commit))==41
    if not all((path(q['eid'])/'scored.json').is_file() for q in commit):
        print('committed, no outcomes read');return
    paired=[]
    observed=[]
    for i,r in enumerate(records):
        eid=r['eid']
        base=dict(eid=eid,scene=r['scene'],seed=100,native=r['native'],native_spl=r['native_spl'])
        check=read(path(eid)/'scored.json')
        assert (check['eid'],check['seed'])==(eid,100)
        for j,state in enumerate(STATES):
            row=dict(base,**commit[2*i+j])
            sources={k:k for k in OPTIONS}
            sources.update(chosen=row['arm'],pooled=ctrl['pooled'],fixed=ctrl['fixed'])
            for label,key in sources.items():
                ref=state+'_'+key
                trial=read(path(eid)/(ref+'.json'))
                assert trial['success']==check['success'][ref] and trial['episode_id']==eid
                row[label]=trial['success']
                row[label+'_spl']=trial['spl']
            observed.append(row)
        pair=observed[-2:]
        for label in SCORES:
            for suffix in ('','_spl'):
                base[label+suffix]=mean(q[label+suffix] for q in pair)
        paired.append(base)
    stats=dict(control=ctrl,native=describe(paired,'native'),training_observations=41,
            chosen=Counter(q['arm'] for q in observed),changed_vs_fixed=sum(q['arm']!=ctrl['fixed'] for q in observed),
            states={k:{a:describe([q for q in observed if q['state']==k],a) for a in SCORES} for k in STATES},
            point_estimates={a:describe(observed,a) for a in SCORES},
            route_comparisons={a:cross.crossover(paired,'chosen',a) for a in SCORES if a!='chosen'})
    table(HERE/'per_orientation.csv',observed)
    table(HERE/'per_route.csv',paired)
    dump(HERE/'summary.json',stats)
    print('controlled',ctrl,stats['native'])
    print(*(label+' '+compact(stat) for label,stat in stats['point_estimates'].items()))
    print(stats['route_comparisons']['fixed'])

if __name__=='__main__':evaluate()
