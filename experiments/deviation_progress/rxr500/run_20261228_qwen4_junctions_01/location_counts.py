"""Diagnostic only. Compare record counts with positions using post-replay pose logs."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import math,statistics,sys
from summarize import HERE,OUT,load,table,write
ROOT=HERE.parents[3]

def places(src):
    path=ROOT/src['capture']
    p=(path.parent if path.name=='policy_front' else path)/'trace.jsonl'
    rows=p.read_text().splitlines()
    return rows

def locations(directory):
    folder=HERE/directory
    src={r['group']+'_'+r['key']:r for r in load(OUT.with_name('run_20261227_qwen4_gguf_01')/'inputs.json')}
    data=table(folder/'paired_500.csv')
    cols=[s for s in data[0] if s.endswith(' · 记录帧号')]
    def one(item):
        import json
        tag=item['轨迹']
        trace=places(src[tag])
        points={}
        for field in cols:
            for at in map(int,item[field].split()):
                if at not in points:
                    f=json.loads(trace[at])
                    assert f['step']==at
                    points[at]=f['pose'].get('xyz') or f['pose']['position']
        rows=[]
        for field in cols:
            frames=list(map(int,item[field].split()))
            def count(tol):
                saved=[]
                for i in frames:
                    if not any(math.dist(points[i],points[j])<=tol for j in saved):
                        saved.append(i)
                return len(saved)
            rows.append(dict(tag=tag,variant=field.split(' · ')[0],records=len(frames),positions=count(.001),spaced=count(1.0)))
        return rows
    with ThreadPoolExecutor(6) as pool:
        details=[d for records in pool.map(one,data) for d in records]
    write(folder/'locations_by_run.csv',details)
    result=[]
    for v in dict.fromkeys(d['variant'] for d in details):
        g=[r for r in details if r['variant']==v]
        series=sorted(r['records'] for r in g)
        row=dict(variant=v,total=len(g),mean=statistics.mean(series),median=statistics.median(series),p90=series[math.ceil(len(g)*.90)-1],maximum=max(series),
                 **{k:sum(r[k] for r in g) for k in ('records','positions','spaced')})
        print(row)
        result.append(row)
    write(folder/'location_totals.csv',result)
if __name__=='__main__':locations(sys.argv[1])
