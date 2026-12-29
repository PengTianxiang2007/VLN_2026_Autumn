"""Warm GPU, one recording at a time. Timing only, no calls to the outcome readers."""
import csv,fcntl,json,sys,time
from statistics import mean,median
from types import SimpleNamespace
from cohort_night import ROOT,OUT,HERE,panel,simple,sources
from core.evo_recovery import simple_replay,structured_replay


def measure(versions):
    from core.evo_recovery import route_review_interval as api
    if api.VERSION in versions and getattr(api,'FIXED_SPACING',False):
        # Warm the grammar library once as in the long-running batch client.
        # This only creates a request builder and sends no images to the model.
        start=time.monotonic()
        structured_replay.prediction(None,ROOT,api.SEGMENT,
                                     schema=api.followup_schema(4),fixed_spacing=True)
        print('client grammar setup',round(time.monotonic()-start,4),flush=True)
    tasks=panel('dev')[:10]
    port=int(json.loads((OUT/'server.json').read_text())['port'])
    base=OUT/'latency_serial'
    base.mkdir(exist_ok=True)
    for i,(group,k,c) in enumerate(tasks):
        # Rotate the order, keeping both experts on the first five hash-sampled routes.
        j=i%len(versions)
        for v in versions[j:]+versions[:j]:
            path=base/(v+'_'+k)
            if (path/'result.json').exists():
                continue
            if path.exists():
                path.rename(base/(path.name+'.partial-'+str(time.time_ns())))
            sample=c['instruction'],c['actions'],ROOT/c['capture']
            expert=sources.expert(k)
            if v=='M13-simple':
                opt=SimpleNamespace(expert=expert,port=port,until_first=False)
                simple_replay.evaluate(sample,opt,path)
            else:
                structured_replay.evaluate(sample,expert,port,path,version=v)
            r=json.loads((path/'result.json').read_text())
            print(time.strftime('%T'),v,k,round(r['elapsed'],3),flush=True)
    for v in versions:
        rows=[];wall=[];http=[];joint=[];other=[]
        for g,k,c in tasks:
            path=base/(v+'_'+k)
            result=json.loads((path/'result.json').read_text())
            req=[json.loads(x) for x in (path/'requests.jsonl').read_text().splitlines()]
            checks=list(simple.checkpoints(c['actions']))
            assert len(req)==len(checks) and result['version']==v
            flat=[x for r in req for x in r.get('parts',[r])]
            assert all('cached' not in r for r in flat)
            wall.append(result['elapsed'])
            for z,(a,b,stop) in zip(req,checks):
                assert b==z.get('ids',z.get('frames'))[-1]
                for part in z.get('parts',[z]):
                    assert part.get('ids',part.get('frames'))[-1]==b
                    http.append(part['seconds'])
                    memory_update=isinstance(part.get('answer'),dict) and 'proof' in part['answer']
                    (joint if memory_update else other).append(part['seconds'])
            rows.append(dict(version=v,key=k,expert=sources.expert(k),calls=len(flat),
                             wall_s=round(wall[-1],5),http_s=round(sum(t['seconds'] for t in flat),5)))
        with (HERE/(v+'_latency.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0])
            w.writeheader();w.writerows(rows)
        def desc(seq):return (len(seq),round(mean(seq),4),round(median(seq),4)) if seq else ()
        print(v,'wall',desc(wall),'http',desc(http),'joint',desc(joint),'other',desc(other),flush=True)

if __name__=='__main__':
    with (OUT/'job.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        print('begin timing 10',time.strftime('%T'),flush=True)
        measure(sys.argv[1:])
        print('finished timing 10',time.strftime('%T'),flush=True)
