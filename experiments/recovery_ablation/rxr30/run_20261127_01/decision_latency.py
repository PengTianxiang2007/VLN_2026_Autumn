"""Measure validated review calls using native turns and matching local request windows."""
import bisect
import csv
import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, quantiles

record = Path(__file__).resolve().parent
root = next(p for p in record.parents if (p/'AGENTS.md').is_file())
base = root/'outputs/recovery_ablation/rxr30'
astra = base/'run_20261127_01'
reused = root/'outputs/deviation_progress/rxr30_v006/run_20261127_04_astra62_10'
cutoff = datetime.now(timezone.utc)
load = lambda p:json.loads(p.read_bytes())
def ts(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()

logs = {f.stem[-36:]:f for f in (Path('/mnt/nas/gezuhao/PengTianxiang/.codex/sessions')/cutoff.strftime('%Y/%m/%d')).glob('rollout-*.jsonl')}
tasks = []
for run in [astra,base/'run_20261127_02_sol_high']:
    m = load(run/'manifest.json')
    for eid in m['episodes']:
        for arm in m['arms']:
            if arm=='plain':continue  # same full review thread
            det = (reused/eid if eid in m['reused'] and arm=='full' else run/'cases'/eid/arm/'detection')
            d = (det/'review/codex' if arm=='full' else det/'codex')
            if (d/'session.json').exists():tasks.append((eid,arm,m['model'],m['effort'],d))

def measure(task):
    eid,arm,model,effort,d = task
    session = load(d/'session.json')
    assert session['config']['model']==model and session['config']['reasoning_effort']==effort
    parent=session['thread_id']
    if not parent:return []
    completions=[]
    with logs[parent].open('rb') as h:
        for line in h:
            if b'"type":"event_msg"' not in line[:120] or b'"type":"task_complete"' not in line[:180] or not line.endswith(b'\n'):continue
            event=json.loads(line);p=event['payload']
            completions.append((ts(event['timestamp']),p['turn_id'],p['duration_ms']/1000))
    completions.sort();ends=[v[0] for v in completions]
    rows=[]
    for res in d.glob('turns/turn_*/response.json'):
        label=res.parent.name.split('_',2)[-1]
        if re.fullmatch('S[0-9]+',label):kind='checkpoint'
        elif label.startswith('deviation_'):kind='deviation'
        elif label=='terminal_only':kind='terminal_only'
        else:continue
        response=load(res)
        if response['status']!='ok' or (res.parent/'invalid_answer.json').exists():continue
        end=ts(response['completed_at'])
        if end>cutoff.timestamp():continue
        req=load(res.with_name('request.json'))
        if kind=='deviation' and req['metadata']['mode']=='initialization':kind='progress_init'
        start=ts(req['started_at'])
        matched=completions[bisect.bisect_left(ends,start):bisect.bisect_right(ends,end)]
        assert len(matched)==1,(res,start,end,matched)
        _,tid,seconds=matched[0]
        rows.append(dict(model=model,effort=effort,arm=arm,episode=eid,kind=kind,label=label,
            turn_id=tid,native_s=seconds,cli_s=response['elapsed_seconds'],completed_at=response['completed_at']))
    return rows

with ThreadPoolExecutor(max_workers=8) as pool:
    rows=[r for rs in pool.map(measure,tasks) for r in rs]
assert len({r['turn_id'] for r in rows})==len(rows)
dest=astra/'analysis'/('decision_latency_'+cutoff.strftime('%Y%m%d_%H%M%S'))
dest.mkdir(parents=True)
with (dest/'calls.csv').open('w',newline='') as out:
    w=csv.DictWriter(out,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
groups=defaultdict(list)
for r in rows:
    name=(r['model'],r['arm'],r['kind'])
    groups[name].append(r)
    if r['kind'] in ('deviation','progress_init'):
        groups[(*name[:2],'deviation_including_init')].append(r)
summary=[]
for key,rs in sorted(groups.items()):
    nat=[r['native_s'] for r in rs];cli=[r['cli_s'] for r in rs]
    summary.append(dict(group=key,n=len(rs),episodes=len(set(r['episode'] for r in rs)),native_mean=round(mean(nat),2),
        median=round(median(nat),2),p90=round(quantiles(nat,n=10,method='inclusive')[8],2),cli_mean=round(mean(cli),2)))
print(cutoff,dest)
for row in summary:print(row)
(dest/'summary.json').write_text(json.dumps(dict(cutoff=cutoff.isoformat(),groups=summary),indent=2)+'\n')
