"""Summarize scored pairs and verify single-flight prefix boundaries."""
import json
from pathlib import Path
from statistics import mean, median

here = Path(__file__).resolve().parent
root = here.parents[3]
out = root / 'outputs' / here.relative_to(root / 'experiments')
baseline = out.parent / 'run_20261218_native_repeat_01/round2'
rows = []
for eid in (here/'ids.txt').read_text().split():
    folder = out / ('episode-' + eid)
    if not (folder/'scored.json').exists():
        continue
    score = json.loads((folder/'scored.json').read_text())
    base = json.loads((baseline/folder.name/'result.json').read_text())
    assert all(score[k] == base[k] for k in ('episode_id','scene','instruction','seed'))
    assert score['external_moves'] == score['takeovers'] == score['probes'] == 0
    events = [json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
    starts = [e for e in events if e['kind']=='review_start']
    reviews = [e for e in events if e['kind']=='review']
    obs = [e for e in events if e['kind']=='observation']
    assert len(starts) == len(reviews)
    prev = 0
    overlap = []
    for s,r in zip(starts,reviews):
        assert prev <= s['seconds'] <= r['finished_s'] <= r['seconds']
        assert s['end'] == r['observed_at'] == r['end'] >= max(r['views'])
        prev = r['seconds']
        if not s['stop']:
            overlap.append(sum(s['seconds'] < e['seconds'] <= r['finished_s']
                               and e['executed']!='stop' for e in obs))
    waits = [r['wait_s'] for r in reviews if r['barrier'] in ('next_stop','next_window')]
    native_events = (baseline/folder.name/'events.jsonl').read_text().splitlines()
    native_actions = [e['executed'] for e in map(json.loads, native_events) if e['kind']=='observation']
    rows.append(dict(id=eid, actions_match=native_actions==[e['executed'] for e in obs], success=score['success'], spl=score['spl'],
                     native_success=base['success'], native_spl=base['spl'],
                     steps=score['steps'], seconds=score['seconds'], overlap_steps=overlap,
                     route_alarms=sum(r['alarm'] and not r['stop'] for r in reviews),
                     stop_alarms=sum(r['alarm'] and r['stop'] for r in reviews),
                     waits=len(waits), wait_s=sum(waits), waits_s=waits,
                     next_stop_waits=sum(r['barrier']=='next_stop' for r in reviews),
                     alarm_lags=[r['decided_at']-r['observed_at'] for r in reviews
                                 if r['alarm'] and not r['stop']],
                     terminal_s=sum(r['wait_s'] for r in reviews if r['barrier']=='terminal')))
if rows:
    steps = [n for r in rows for n in r['overlap_steps']]
    totals = {k:sum(r[k] for r in rows) for k in ('success','native_success','route_alarms',
              'stop_alarms','waits','wait_s','terminal_s','seconds')}
    totals.update(n=len(rows), matched_actions=sum(r['actions_match'] for r in rows), windows=len(steps), overlapping=sum(n>0 for n in steps),
                  movements=sum(steps), spl=mean(r['spl'] for r in rows),
                  native_spl=mean(r['native_spl'] for r in rows))
    stalls = [v for r in rows for v in r['waits_s']]
    lags = [v for r in rows for v in r['alarm_lags']]
    totals.update(next_stop_waits=sum(r['next_stop_waits'] for r in rows),
                  median_wait_s=median(stalls) if stalls else None,
                  max_wait_s=max(stalls, default=None),
                  median_alarm_lag=median(lags) if lags else None,
                  max_alarm_lag=max(lags, default=None))
    print(json.dumps(dict(totals=totals,rows=rows), indent=2))
