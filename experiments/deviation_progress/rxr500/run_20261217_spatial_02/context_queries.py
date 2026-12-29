"""Run only image checks with frozen, time-bounded evidence. Never read outcomes."""
from context_api import base,cohort,sources,read,ROOT,query,ask,evidence,Opportunity
from base_pass import endpoint
from panel import ALL
from decisions import needs
from detector import annotate
from concurrent.futures import ThreadPoolExecutor
import json,time,sys
from pathlib import Path
from collections import Counter


def stream(g):
    if g in sources.DATA:
        for k,c in sources.fronts(g):
            blob=read(sources.DEST/'traces'/g/(k+'.json'))
            rows=sources.ablated(g,k,blob['records'],'local')
            yield k,c,blob['memory'],rows
    elif g=='F':
        for f in sorted((cohort.OUT/'rgb').glob('*.json')):
            blob=read(cohort.OUT/'traces'/(f.stem+'.json'))
            yield f.stem,read(f),blob['memory'],blob['records']
    else:raise ValueError(g)


def required(r,expert,arm):
    return any(rule.arm==arm and needs(r,expert,rule) for rule in ALL.values())


def requests(group,arm):
    folder=cohort.OUT/'context'/group/arm
    folder.mkdir(exist_ok=True,parents=True)
    for k,c,memory,rows in stream(group):
        schedule=Opportunity()
        cues=read(cohort.OUT/'cues'/group/(k+'.json'))
        assert len(cues)==len(rows)
        past=[]
        for r,a in zip(rows,cues):
            t=r['t']
            actions=c['actions'][:t]
            info=evidence(memory,r,actions)
            assert t==a['t']
            r.update(a)
            annotate(r,past,actions)
            past.append(r)
            r.update(info=info,eligible=schedule.due(r,info,actions))
            if not r['eligible']:continue
            if group!='open' and not required(r,sources.expert(k),arm):continue
            q=query(memory,info,actions,arm)
            path=folder/f'{k}-{t}.json'
            if path.exists():
                assert read(path)['digest']==q['digest']
            else:yield q,ROOT/c['capture'],path,r['stop']


def run(slot,arm,groups):
    for _ in range(180):
        url=endpoint(slot)
        if url:break
        time.sleep(2)
    else:raise RuntimeError('No judge on expected slot')
    def process(v):
        q,folder,path,stop=v
        def image(t):
            assert 0<=t<=q['t']
            return base.image(folder/f'{t:04d}.png')
        out=ask(url,image,q)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(out,allow_nan=False))
        tmp.replace(path)
    for group in groups:
        tasks=list(requests(group,arm))
        print(cohort.now(),slot,arm,group,len(tasks),Counter(x[-1] for x in tasks),flush=True)
        with ThreadPoolExecutor(3) as pool:
            for i,_ in enumerate(pool.map(process,tasks),1):
                if i%50==0 or i==len(tasks):print(cohort.now(),i,flush=True)

if __name__=='__main__':
    if any(g!='open' for g in sys.argv[3:]):
        from lock_panel import check
        check()
    run(sys.argv[1],sys.argv[2],sys.argv[3:])
