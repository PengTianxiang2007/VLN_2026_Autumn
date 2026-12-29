"""Reconstruct the development decision from identical requests, without a new model run."""
import io,json,sys
from report import OUT,HERE,read,score,panel,save,aggregate
from cohort_night import structured
from interval_replay import apply,runtime
from reuse import previous

def build(phases,method):
    samples=[]
    for phase in phases:
        assert phase in ('dev','screen','larger','confirm')
        for (g,k,c),row in zip(panel(phase),score(phase,runtime.BASE),strict=True):
            assert g=='open' and k==row['key']
            def earlier(parent):
                return previous(parent,phase if parent==runtime.BASE else 'confirm',g,k)
            m=structured.new_memory(c['instruction'])
            log=io.StringIO()
            steps=list(apply('confirm',None,g,k,c,log,m,earlier,runtime.BASE))
            requests=[json.loads(q) for q in log.getvalue().splitlines()]
            assert len(requests)==len(steps)==row['calls']
            charged=[y for q in requests for y in q.get('parts',[q])]
            n=sum(t.get('requests',1) for t in steps)
            assert n==len(charged)
            end=m['progress'].get('arrival',{})
            last=steps[-1];t=steps[:-1] if last['stop'] else steps
            assert int(any(t1['alarm'] for t1 in t))==row['early']
            first=next((t1['end'] for t1 in steps if t1['alarm']),'')
            samples.append(dict(row,version=method,first=first,alarm=int(first!=''),
                terminal=int(last['stop'] and last['alarm']),calls=n,seconds=0.,live=0,
                tokens=sum(q.get('usage',{'completion_tokens':1})['completion_tokens'] for q in charged),
                stop_kind=end.get('stage') or ('pending' if 'whole' in end else 'none'),
                until_first=next((i+1 for i,x in enumerate(t) if x['alarm']),n)))
    return samples

def report(confirmed=False):
    v=runtime.VERSION
    samples=build(['dev','screen','larger'],v)
    name=HERE/(v+'_development')
    save(name.with_suffix('.csv'),samples)
    stats=[]
    for exp in ('all','asena','streamvln'):
        group=[row for row in samples if exp in ('all',row['expert'])]
        r=dict(version=v,expert=exp,**aggregate(group))
        print(v,exp,r['alarm_fail'],r['alarm_success'],'early',r['early_fail'],r['early_success'],'calls',r['calls'])
        stats.append(r)
    save(HERE/(v+'_development_metrics.csv'),stats)
    if confirmed:
        c=score('confirm',v)
        changes=[]
        for x,y in zip(samples,c,strict=True):
            assert all(x[k]==y[k] for k in ('key','success','spl','expert','actions'))
            fields=['alarm','terminal','early','first','calls']
            changes.append(dict(key=x['key'],expert=x['expert'],success=x['success'],spl=x['spl'],
                          **{k:int(x[k]!=y[k]) for k in fields}))
        save(HERE/(v+'_rerun.csv'),changes)
        print('repeated 200, differences',{k:sum(x[k] for x in changes) for k in fields})

if __name__=='__main__':report(sys.argv[1:]==['confirmed'])
