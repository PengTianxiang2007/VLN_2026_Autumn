"""Run from VLN_2026_Autumn. Select only from task metadata. Writes CSV next to this file."""
from pathlib import Path
from collections import defaultdict,Counter
import csv,hashlib
out=Path(__file__).resolve().parent
def save(name,rows):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def rank(label):return hashlib.sha256(('V3B-R2R150-20261231|'+label).encode()).hexdigest()
source=Path('V3B_NoRSI/evaluation/cohort.csv')
with source.open(encoding='utf-8-sig') as f:
    rows=[r for r in csv.DictReader(f) if r['subset']=='R2R']
assert len(rows)==len({r['trajectory'] for r in rows})==len({r['episode'] for r in rows})==300
groups=defaultdict(list)
for r in rows:groups[r['scene']].append(r)
assert len(groups)==11
quotas={k:len(v)//2 for k,v in groups.items()}
for k in sorted(groups,key=lambda k:(-(len(groups[k])%2),rank(k)))[:150-sum(quotas.values())]: quotas[k]+=1
picked=[]
for k,v in groups.items():
    picked+=sorted(v,key=lambda r:rank('pick|'+k+'|'+r['episode']))[:quotas[k]]
picked.sort(key=lambda r:rank('order|'+r['episode']))
assert len(picked)==len({r['trajectory'] for r in picked})==150
assert {r['seed'] for r in picked}=={'100'}
cases=[dict(order=i,block=1+(i-1)//50,**r) for i,r in enumerate(picked,1)]
save('ASENA_R2R150.csv',cases)
save('scene_counts.csv',[dict(scene=k,parent=len(groups[k]),selected=quotas[k]) for k in sorted(groups)])
arms=[('A','A1','Restart'),('A','A2','Rewrite-only'),('A','A3','Backtrack-first'),('A','A4','Full-control'),('B','B1','STOP-only'),('B','B2','Route-only'),('B','B3','No-veto')]
queue=[dict(batch=batch,arm=arm,policy=policy,expert='ASENA',benchmark='R2R-CE val_unseen',**r) for batch,arm,policy in arms for r in cases]
assert len(queue)==len({(r['arm'],r['episode']) for r in queue})==1050
save('ablation_matrix.csv',queue)
print(Counter(r['batch'] for r in queue),Counter(r['block'] for r in cases),quotas)
