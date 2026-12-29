"""Look only at dataset metadata. Do not use outcomes for partitioning or supervision."""
from cohort_night import SPLIT,HERE,panel
import cohorts,collections,json,csv

def run():
    src={'open':cohorts.zipped(cohorts.RES/'opennav100/rand100.json.gz'),
         'rxr':cohorts.zipped(cohorts.GUIDE)}
    inputs=collections.defaultdict(list)
    for task,raw in src.items():
        for item in raw:
            route,path,(scene,x,y),text=cohorts.tokens(item)
            ids=(str(item['episode_id']),route,path,(scene,min((x,y),(y,x))),text)
            inputs[task,text].append(ids)
    history=[set() for _ in range(5)]
    scenes=set()
    results=[]
    audit=[]
    for name in SPLIT:
        jobs=panel(name)
        current=set()
        shared=collections.Counter()
        before=[x.copy() for x in history]
        for g,k,c in jobs[::2]:
            task='open' if g=='open' else 'rxr'
            entries=inputs[task,' '.join(c['instruction'].lower().split())]
            if task=='open':entries=[e for e in entries if e[0]==k.split('-')[-1]]
            if len(entries)!=1:raise ValueError((g,k,len(entries)))
            ids=entries[0]
            scene=ids[1][0]
            current.add(scene)
            for field,(n,token) in enumerate(zip(('id','route','path','endpoints','text'),ids)):
                if field==0:token=(task,token)
                shared[n]+=int(token in before[field])
                history[field].add(token)
            results.append(dict(phase=name,group=g,route=k.split('-')[-1] if g=='open' else k[1:],
                          episode=ids[0],scene=scene,duplicate_endpoint=int(ids[3] in before[3])))
        audit.append(dict(part=name,routes=len(jobs)//2,scenes=len(current),shared_scenes=len(current&scenes),**shared))
        scenes.update(current)
    for key,rows in [('separation',audit),('route_metadata',results)]:
        with (HERE/(key+'.csv')).open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for r in audit:print(r)
if __name__=='__main__':run()
