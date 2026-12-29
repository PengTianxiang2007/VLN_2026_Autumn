"""Counts of finished native episodes; no test-set outcomes shown by ID."""
import json
import sys
from pathlib import Path
from statistics import mean
from screen import OUT, historical, cohorts, verify

def progress():
    old=historical()
    pilot,extra,held=cohorts()
    dev=set(pilot+extra)
    done=[]
    for name,suffix in [('round2',''),('native3','3')]:
        d={}
        for p in (OUT/name).glob('episode-*/result.json'):
            try:
                row=json.loads(p.read_bytes())
            except json.JSONDecodeError:
                continue
            key=row['episode_id']
            assert key not in d
            verify(row,old[key],key)
            d[key]=row
        done.append(d)
        status=json.loads((OUT/f'status{suffix}.json').read_bytes())
        def metric(items):
            if not d:return 'n/a'
            return f"{sum(int(r['success']) for r in items)}/{len(d)} {mean(r['success'] for r in items):.1%} SPL {mean(r['spl'] for r in items):.4f}"
        past=metric([old[k] for k in d])
        print(name,status['phase'],f'{len(d)}/100','Dec11',past,'repeat',metric(list(d.values())))
    common=(set(done[0]) & set(done[1])) & dev
    print('fully scored development',len(common),'outcome differences in new runs',sum(done[0][i]['success']!=done[1][i]['success'] for i in common))

if __name__=='__main__':
    progress()
