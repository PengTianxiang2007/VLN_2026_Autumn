"""Score the sealed, fully complete independent batch, with online vs offline equality."""
from plan import HERE,OUT,now,sha,read
from inputs import examples
from final_replay import check
from meter import labels,save_csv
from policies import flow
from operating import risk
from stability import report,result
from statistics import mean,median
from collections import Counter
import json

def grade():
    frozen=check()
    cases,_,folder=examples('final')
    assert len(cases)==150 and all((folder/(key+'.json')).is_file() for key in cases)
    assert read(HERE/'seals.json')['scores']==sha(OUT/'reference.json')
    refs=labels('final')
    assert set(cases)==set(refs)
    modes=frozen['settings']
    records=[]
    costs=[]
    calls=Counter()
    for key,c in cases.items():
        x=read(folder/(key+'.json'))
        h=x['windows']
        assert x['key']==key and refs[key]['seed']==100
        assert all(w['decisions'].keys()=={s['name'] for s in modes} for w in h)
        assert not any(w['decisions']['strict']['alarm'] and not w['decisions']['primary']['alarm'] for w in h)
        i=dict(group='independent',key=key,scene=refs[key]['scene'],episode=refs[key]['episode_id'],
               success=refs[key]['success'],spl=refs[key]['spl'])
        events=list(flow(h,c,x['extra']))
        for s in modes:
            r=result(i,h,events,s)
            active=[w for w in h if w['decisions'][s['name']]['alarm']]
            assert r['first']==(active[0]['end'] if active else '')
            for w,ev in zip(h,events):
                score=ev['base'] if s['version']==58 else risk(ev,s['version'])
                assert w['decisions'][s['name']]['score']==score
            records.append(r)
        queries=[v for v in map(json.loads,(folder/(key+'.jsonl')).read_text().splitlines()) if 'job' in v]
        assert not any(v.get('cached_from') for v in queries)
        assert all((not v['ids']) or (min(v['ids'])>=0 and max(v['ids'])==v['end']) for v in queries)
        if 'lazy_trail' in frozen['features']:
            lazy=x['extra']['trail_requests']
            assert all(r['end']<=r['effective'] for r in lazy)
            assert [(r['job'],r['end']) for r in lazy]==[(q['job'],q['end']) for q in queries
                     if q['job'] in ('track','exit') and 'error' not in q]
        calls.update(v['job'] for v in queries)
        costs.append(dict(key=key,card=x['card'],windows=len(h),n=len(queries),base=x['baseline_calls'],
              extra=len(queries)-x['baseline_calls'],errors=sum('error' in v for v in queries),
              seconds=round(x['elapsed'],3),requests_seconds=round(sum(v['seconds'] for v in queries),3)))
    report(records,modes,'independent')
    save_csv(HERE/'cost.csv',costs)
    save_csv(HERE/'jobs.csv',[dict(job=k,n=v) for k,v in sorted(calls.items())])
    print(now(),sum(calls.values()),'requests, retries',sum(r['errors'] for r in costs))
    for f in ('n','seconds','base','extra'):
        print(f,'mean',mean(r[f] for r in costs),'median',median(r[f] for r in costs))

if __name__=='__main__':grade()
