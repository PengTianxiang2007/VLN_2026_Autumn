"""Unlabelled questions. This runner cannot open score files."""
import json,sys,time,os
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from bridge import OUT,cohort,ROOT,sources
from index_views import episodes
from compare_views import Gate,question
from base_pass import endpoint
from probe import Judge
from inputs import base


def tasks(g,arm,finish=False):
    folder=OUT/'reviews'/g/arm
    folder.mkdir(exist_ok=True,parents=True)
    for k,c,m,rows in episodes(g):
        choose=Gate()
        ex=sources.expert(k)
        for r in rows:
            if not choose.due(r,ex):continue
            if g!='open':
                from select_policy import needs
                if not needs(r,ex):continue
            t=r['t']
            req=question(r,c['instruction'],m['frames'][:t+1],c['actions'][:t],arm)
            path=folder/(k+'-'+str(t)+'.json')
            if path.exists():
                assert cohort.read(path)['digest']==req['digest']
                continue
            if finish:raise RuntimeError(path)
            yield path,req,dict(capture=c['capture'],instruction=c['instruction'])


def collect(slot,g,arm):
    if (cohort.OUT/f'structured-{slot}').exists():raise RuntimeError('Structured requests active')
    # When a reader has been drained, every in-flight trajectory from this
    # service must have completed before switching its output vocabulary.
    if (cohort.OUT/'json_pass').exists():
        for path in (cohort.OUT/'json_pass').glob('*.jsonl'):
            if not path.with_suffix('.json').exists():
                line=path.open().readline()
                if not line or str(json.loads(line).get('card'))==slot:raise RuntimeError('Reader still running')
    url=endpoint(slot)
    if not url:raise RuntimeError('Service unavailable')
    todo=list(tasks(g,arm))
    print(cohort.now(),g,arm,len(todo),Counter(q['job'] for path,q,c in todo),flush=True)
    def process(v):
        path,q,c=v
        log=path.with_suffix('.jsonl')
        if log.exists():log.rename(path.with_suffix(f'.unresolved-{time.time_ns()}'))
        judge=Judge(url,base.image,log)
        margin=judge.ask(c,q['ids'],q['t'],q['job'],q['prompt'],q['context'])
        events=sources.events(log)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(**q,margin=margin,seconds=sum(x['seconds'] for x in events),
                                      attempts=len(events)),allow_nan=False))
        tmp.replace(path)
    with ThreadPoolExecutor(3) as pool:
        for i,_ in enumerate(pool.map(process,todo),1):
            if i%50==0 or i==len(todo):print(cohort.now(),i,flush=True)


if __name__=='__main__':
    slot,arm,*groups=sys.argv[1:]
    if any(g!='open' for g in groups):
        from choose import verify
        verify()
    for g in groups:collect(slot,g,arm)
