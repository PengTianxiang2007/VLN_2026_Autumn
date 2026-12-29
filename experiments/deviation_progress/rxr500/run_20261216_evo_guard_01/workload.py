"""Equivalent logical workload from identical question blocks, excluding research ablations."""
from collections import Counter
from statistics import mean,median
from plan import HERE,OUT,read
from inputs import sp
from lazy import LazyTrail
from meter import loaded
from policies import flow
from operating import risk
import json

def needed(group):
    """Get exact query keys and check every window against the full evaluation."""
    needed_jobs={}
    for info,h,c,e in loaded(group,['repeat','end','trail']):
        key=info['key']
        log=OUT/'trail'/group/(key+'.jsonl')
        valid={}
        if log.exists():
            valid={(r['end'],r['job']):r for r in map(json.loads,log.read_text().splitlines()) if 'error' not in r}
        def ask(ids,t,name,prompt,context):
            row=valid[t,name]
            assert row['ids']==ids and row['context']==context and t<=x['t']
            return round(row['lp'].get('No',row['floor'])-row['lp'].get('Yes',row['floor']),5)
        view=LazyTrail(ask)
        for x in flow(h,c,e):
            if not x['stop']:view.review(c['actions'][:x['t']],x['t'],x['base']>0 and not x['stalled'])
            deferred=dict(x,trail=view.observations())
            for v in (72,74,82):
                assert risk(deferred,v)==risk(x,v),(group,key,x['t'],v)
        ids={(r['end'],r['job']) for r in view.requests}
        assert len(ids)==len(view.requests)
        needed_jobs[key]=ids
    return needed_jobs
from meter import save_csv

def measure(features):
    values=[]
    for group,prev in [('a',sp.OUT),('b',sp.TARGET)]:
        deferred=needed(group) if 'lazy_trail' in features else None
        if 'stage_stop' in features:
            stop_ends={i['key']:h[-1]['end'] for i,h,c,e in loaded(group) if h[-1]['stop']}
        for line in sp.rows((sp.FIRST if group=='a' else sp.HERE)/'test_time.csv'):
            key=line['case']
            paths={'end':set(features)&{'global','near','far','local'}}
            if 'trail' in features or deferred is not None:paths['trail']={'track','exit'}
            if 'ledger' in features:paths['ledger']={'progress','destination','endpoint'}
            elif 'destination' in features:paths['ledger']={'destination'}
            if 'stage' in features or 'stage_stop' in features:paths['stage']={'stage'}
            counts=Counter()
            for name,jobs in paths.items():
                if not jobs:continue
                p=OUT/name/group/(key+'.jsonl')
                if not p.exists():
                    assert read(p.with_suffix('.json'))['evidence'] in ([],{})
                    continue
                for entry in map(json.loads,p.read_text().splitlines()):
                    if name=='stage' and 'stage_stop' in features and entry.get('end')!=stop_ends.get(key):
                        continue
                    if name=='trail' and deferred is not None and (entry['end'],entry['job']) not in deferred[key]:
                        continue
                    if entry['job'] in jobs:
                        counts[name]+=1
            n=int(line['requests'])
            values.append(dict(group=group,key=key,base=n,extra=sum(counts.values()),total=n+sum(counts.values())))
    assert len(values)==300
    return values

if __name__=='__main__':
    rows=measure(read(HERE/'locked.json')['features'])
    save_csv(HERE/'validation_workload.csv',rows)
    for col in ('base','extra','total'):
        print(col,sum(r[col] for r in rows),mean(r[col] for r in rows),median(r[col] for r in rows))
