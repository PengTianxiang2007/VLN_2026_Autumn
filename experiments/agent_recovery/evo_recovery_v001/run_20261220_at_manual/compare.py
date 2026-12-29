"""Count scores and compare only matching episode IDs."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[3]/'outputs'/'agent_recovery'/'evo_recovery_v001'/'t2_harness'
def scores(pattern):
    rows={}
    for marker in OUT.glob(pattern+'/episodes/episode-*/scored.json'):
        d=json.loads((marker.parent/'result.json').read_text())
        i=str(d['episode_id'])
        assert i not in rows
        rows[i]=int(d['success'])
    return rows
def compare(name,a,b):
    keys=a.keys()&b.keys()
    print(name,'matched',len(keys),'now',sum(a[k] for k in keys),'previous',sum(b[k] for k in keys),'gained',sum(a[k]>b[k] for k in keys),'lost',sum(a[k]<b[k] for k in keys))
total={}
prior={}
for n in ('opennav100','extra200'):
    ids=[i for group in 'ab' for i in (HERE/f'{n}_{group}.txt').read_text().split()]
    original=(HERE.parent/'run_20261220_memory_manual'/('opennav100.txt' if n=='opennav100' else 'extra200_all.txt')).read_text().split()
    assert len(set(ids))==len(ids) and set(ids)==set(original)
    now=scores(HERE.name+'_'+n+'_*')
    old=scores('run_20261220_memory_manual_'+n+'_*')
    assert now.keys()<=set(ids)
    print(n,len(now),'/',len(ids),'wins',sum(now.values()))
    compare('full manual',now,old)
    if n=='opennav100':
        compare('Spatial-AT',now,scores('run_20261220_memory300_fork_at'))
    total.update(now)
    prior.update(old)
print('total',len(total),'wins',sum(total.values()))
compare('full manual',total,prior)
