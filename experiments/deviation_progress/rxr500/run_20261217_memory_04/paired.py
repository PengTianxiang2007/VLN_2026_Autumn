"""Offline estimates with the two experts for a route kept together."""
from report import *
import hashlib,random
from collections import defaultdict
import cohorts

def blocks(rows):
    # Multiple OpenNav instructions can share a path. Group reversed paths as well.
    groups=set(r['group'] for r in rows)
    assert len(groups)==1
    if groups=={'open'}:
        eps=cohorts.zipped(cohorts.RES/'opennav100/rand100.json.gz')
        lookup={str(x['episode_id']):cohorts.tokens(x)[1] for x in eps}
    else:
        # F was already de-duplicated by reference path and undirected endpoints.
        assert groups=={'F'}
        lookup={r['episode']:r['episode'] for r in rows}
    return [lookup[r['episode']] for r in rows]

def explicit(rows):
    result=aggregate(rows)
    result['recall']=round(100*result['alarm_fail']/result['fail'],3) if result['fail'] else ''
    result['success_alert']=round(100*result['alarm_success']/result['success'],3) if result['success'] else ''
    result['precision']=round(100*result['alarm_fail']/(result['alarm_fail']+result['alarm_success']),3) if result['alarm_fail']+result['alarm_success'] else ''
    for col in ['calls','tokens','forks','choices']:
        result['mean_'+col]=round(result[col]/len(rows),3)
    result['mean_until_first']=round(mean(r['through'] for r in rows),3)
    result['mean_first_remaining']=round(mean([r['actions']-int(r['first']) for r in rows if r['early'] and not r['success']] or [0]),3)
    return result

def paired_effects(rows,base,blocks,v,ref,rng):
    assert len(rows)==len(base)==len(blocks)
    for y,kind in enumerate(('fail','success')):
        delta=defaultdict(lambda:[0,0])
        counts=Counter()
        for r,b,p in zip(rows,base,blocks):
            assert all(r[k]==b[k] for k in ('episode','group','key','success','spl'))
            rec=delta[p]
            if r['success']!=y:continue
            rec[0]+=1;rec[1]+=r['alarm']-b['alarm']
            counts[b['alarm'],r['alarm']]+=1
        scores=list(delta.values())
        boot=[]
        for _ in range(4000):
            n,d=0,0
            for sample in rng.choices(scores,k=len(scores)):
                n+=sample[0];d+=sample[1]
            if n:boot.append(100*d/n)
        boot.sort()
        total=counts.total()
        if not total:continue
        yield dict(version=v,reference=ref,outcome=kind,blocks=len(scores),n=total,added=counts[0,1],
                   removed=counts[1,0],both=counts[1,1],neither=counts[0,0],
                   difference_pp=round(100*(counts[0,1]-counts[1,0])/total,3),
                   low_pp=round(boot[int(.025*len(boot))],3),high_pp=round(boot[int(.975*len(boot))],3))

def make(title,phases,versions):
    rng=random.Random(20261217)
    details=[];summary=[];comparisons=[]
    b={v:[x for p in phases for x in score(p,v)] for v in versions}
    jobs=[t for p in phases for t in panel(p)]
    a=next(iter(b.values()))
    physical=blocks(a)
    for v,rows in b.items():
        for (g,k,c),r in zip(jobs,rows):
            assert (r['group'],r['key'])==(g,k)
            ends=[z[1] for z in schedule(v,c['actions'])]
            # The only allowed additional question(s) occur at the final proposed STOP.
            r['through']=ends.index(r['first'])+1 if r['early'] else r['calls']
            details.append(r)
        for exp in ('all','asena','streamvln'):
            summary.append(dict(version=v,expert=exp,**explicit([r for r in rows if exp in ('all',r['expert'])])))
        refs=versions[:2]+(['M39'] if 'M39' in versions[:versions.index(v)] else [])
        # M181 vs M190 and M189 vs M191 differ only in how prior progress is read.
        if v in ('M190','M191','M192'):
            refs.extend(r for r in ('M181','M189','M190') if r in versions[:versions.index(v)])
        if v==versions[-1] and len(versions)>2:
            refs.append(versions[-2])
        for ref in dict.fromkeys(refs):
            if v==ref or v==versions[0]:continue
            comparisons.extend(paired_effects(rows,b[ref],physical,v,ref,rng))
    joined=[]
    for i,r in enumerate(a):
        x={k:r[k] for k in ['phase','group','key','episode','scene','expert','success','spl','actions','calls','stop']}
        for v in versions:
            for col in ['alarm','early','first','terminal','calls','through','tokens','goals','forks','choices','proof']:
                x[v+'_'+col]=b[v][i][col]
        joined.append(x)
    save(HERE/(title+'_pairs.csv'),joined)
    save(HERE/(title+'_metrics.csv'),summary)
    if comparisons:save(HERE/(title+'_effects.csv'),comparisons)
    if 'M190' in b:
        # All new STOP alternatives have exactly the same transit decisions.
        current=versions[-1]
        assert all(x['early']==y['early'] for name in ('M190','M191','M192') if name in b
                   for x,y in zip(b[current],b[name],strict=True))
        def transit(v):
            return [dict(r,alarm=r['early']) for r in b[v]]
        early=[]
        for other in ('M13-simple','M39','M181'):
            if other in b:
                early.extend(paired_effects(transit(current),transit(other),physical,
                                           current,other,random.Random(20261217)))
        if early:save(HERE/(title+'_early_effects.csv'),early)
    for r in summary:
        print(r['version'],r['expert'],str(r['alarm_fail'])+'/'+str(r['fail']),
              str(r['alarm_success'])+'/'+str(r['success']),'early',r['early_fail'],r['early_success'],
              'requests',r['mean_calls'],r['mean_until_first'])
    return summary
if __name__=='__main__':
    make(sys.argv[1],sys.argv[2].split('+'),sys.argv[3:])
