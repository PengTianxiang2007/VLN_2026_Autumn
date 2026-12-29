"""Freeze 20 shared instructions using only the old seed-100 navigation labels."""
from pathlib import Path
import csv,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.with_name('run_20261227_qwen4_live_01')))
import common as c
old=c.baselines()
original=c.HERE/'panel60.json'
assert c.digest(original)=='338b854df21ae849aa8471cd4adfddb5309a23f7d2a2f155528a5b1e0901997f'
c.PANEL={'open':8,'F':12}
selected=c.balanced_panel(c.load(original),old)
assert len(selected)==len(set(r['tag'] for r in selected))==40
for g,n in c.PANEL.items():
    for e in c.EXPERTS:
        rows=[r for r in selected if r['expert']==e and r['group']==g]
        assert len(rows)==n and sum(int(old[r['tag']]['success']) for r in rows)==n//2
p=HERE/'panel40.json'
if p.exists(): assert c.load(p)==selected
else: c.write(p,selected)
with (HERE/'baselines.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow(['tag','group','episode','expert','seed','success','spl'])
    for r in selected:
        b=old[r['tag']]
        assert all(b[k]==r[k] for k in ['group','expert','episode'])
        w.writerow([r['tag'],r['group'],r['episode'],r['expert'],100,b['success'],b['spl']])
print('40 fresh online tasks, panel SHA-256',c.digest(p))
