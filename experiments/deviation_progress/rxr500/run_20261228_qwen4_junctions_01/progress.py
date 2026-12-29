"""Compare only the common completed recordings, without modifying run artifacts."""
import sys,json,statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from dev_report import HERE,OUT,load,table,timeline
from variants import BATCHES
phase=sys.argv[1]
root=OUT/phase
panel,arms=BATCHES[phase]
d=load(root/'status.json')
print(d['phase'],d['utc'],d.get('completed',{}),'workers',len(d.get('workers',[])),'errors',sum(i['state'].get('errors',0) for i in d.get('workers',[])))
keys=set.intersection(*[{p.parent.name for p in (root/v).glob('*/result.json')} for v in arms])
if not keys:sys.exit(0)
groups={v:{r['tag']:r for r in table(HERE/'control'/('counts_'+v+'.csv')) if r['tag'] in keys} for v in ('original','no_forks','T')}
base=groups['original']
def one(item):
    v,k=item
    x=load(root/v/k/'result.json')
    assert int(base[k]['checks'])==x['checks']
    return v,k,dict(records=len({f['at'] for row in timeline(x) for f in row['forks']}),alarm=bool(x['first']),early=x['early'])
with ThreadPoolExecutor(6) as pool:
    for v,k,row in pool.map(one,[(v,k) for k in keys for v in arms]):
        groups.setdefault(v,{})[k]=row
n=len(keys)
success=sum(int(v['success']) for v in base.values())
print('common',n,'success',success,'failure',n-success,'SR',round(100*success/n,2),'SPL',round(statistics.mean(float(v['spl']) for v in base.values()),5))
for v,g in groups.items():
    counts=[]
    for kind in ('alarm','early'):
        for s in (0,1):
            q=[int(g[k][kind]) for k in keys if int(base[k]['success'])==s]
            counts.append('%s(%s)'%(sum(q),round(100*sum(q)/len(q),1) if q else '-'))
    print(v,'points',sum(int(x['records']) for x in g.values()),'tasks',sum(int(x['records'])>0 for x in g.values()),'full/early TP FP',*counts)
