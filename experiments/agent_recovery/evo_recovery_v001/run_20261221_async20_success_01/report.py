"""Paired-success timing from the current run only."""
import csv
import json
from pathlib import Path
from statistics import mean, median

here = Path(__file__).resolve().parent
out = here.parents[3]/'outputs'/here.relative_to(here.parents[2])
base = out.parent/'run_20261218_native_repeat_01/round2'
ids = (here/'ids.txt').read_text().split()
assert len(set(ids)) == len(ids) == 20
rows, excluded, pending = [], [], []
for i,eid in enumerate(ids):
    folder = out/'ab'[i%2]/('episode-'+eid)
    if not (folder/'scored.json').exists():
        pending.append(eid)
        continue
    score = json.loads((folder/'scored.json').read_text())
    native = json.loads((base/folder.name/'result.json').read_text())
    assert native['success'] and all(native[k]==score[k] for k in
                                     ('episode_id','scene','instruction','seed'))
    assert score['external_moves']==score['takeovers']==score['probes']==0
    if not score['success']:
        excluded.append(eid)
        continue
    events = [json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
    reviews = [e for e in events if e['kind']=='review']
    assert len(reviews)==sum(e['kind']=='review_start' for e in events)
    assert all(e['barrier'] in (None,'next_window','next_stop','terminal') for e in reviews)
    policy = score['seconds']-sum(e['wait_s'] for e in reviews)
    window = sum(e['wait_s'] for e in reviews if e['barrier']=='next_window')
    prior = sum(e['wait_s'] for e in reviews if e['barrier']=='next_stop')
    assert policy>0 and window>=0
    rows.append(dict(id=eid,steps=score['steps'],policy_s=policy,window_s=window,
                     total_s=policy+window,overhead_pct=100*window/policy,
                     previous_window_at_stop_s=prior))
totals = dict(scored=len(ids)-len(pending),included=len(rows),excluded=excluded,pending=pending)
if rows:
    for key in ('policy_s','window_s','total_s','previous_window_at_stop_s'):
        totals[key]=mean(r[key] for r in rows)
    totals['overhead_pct']=100*totals['window_s']/totals['policy_s']
    totals['median_window_s']=median(r['window_s'] for r in rows)
    totals['previous_definition_s']=totals['window_s']+totals['previous_window_at_stop_s']
    totals['previous_definition_pct']=100*totals['previous_definition_s']/totals['policy_s']
print(json.dumps(totals))
if not pending:
    (here/'summary.json').write_text(json.dumps(dict(totals=totals,rows=rows),indent=2)+'\n')
    with (here/'success.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['任务 ID','动作数','Policy（秒）','途中等待（秒）','合计（秒）','等待增幅（%）'])
        for r in rows:
            writer.writerow([r['id'],r['steps']]+[round(r[k],3) for k in
                ('policy_s','window_s','total_s','overhead_pct')])
