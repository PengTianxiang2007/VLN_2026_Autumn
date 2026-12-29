"""Read end-to-end client latencies for the GPU scheduling decision. Exclude manual pause."""
from collections import Counter
import json
from pathlib import Path
import re
from statistics import mean, median

from metrics import OUT, read, store, write_table


def breakdown(file):
    result = read(file)
    events = [json.loads(line) for line in (file.parent/'events.jsonl').read_text().splitlines()]
    decisions = [(r['seconds']-r['control_seconds'], r['seconds']) for r in events if r['kind']=='decision']
    control = sum(stop-start for start,stop in decisions)
    qwen, stream = [], []
    for event in events:
        if event['kind'] not in ('proposal','inference') or event.get('job')=='invalid_response':
            continue
        sec = event['elapsed']
        (qwen if event['kind']=='inference' else stream).append(sec)
        end = event['seconds']
        # Each probe and execution-time M192 check is already inside the alarm timer.
        for lo,hi in decisions:
            control -= max(0, min(hi,end)-max(lo,end-sec))
    other = result['seconds']-control-sum(qwen)-sum(stream)
    assert min(other,control) > -.01
    return dict(version=file.parents[2].name,episode=result['episode_id'],seed=result['seed'],
                seconds=result['seconds'],StreamVLN=sum(stream),Qwen=sum(qwen),
                Codex_and_control=control,other=other,supervision_calls=len(qwen)),qwen


def summarize(name, files):
    if not files:
        return {}
    rows,latencies = zip(*(breakdown(f) for f in files))
    q = sorted(t for times in latencies for t in times)
    write_table(OUT/(name+'_timing.csv'),rows)
    return dict(episode_runs=len(rows),mean_seconds={k:round(mean(r[k] for r in rows),2)
                for k in ('seconds','StreamVLN','Qwen','Codex_and_control','other')},
                qwen_calls=len(q),median_qwen_s=round(median(q),3),p95_qwen_s=round(q[int(.95*len(q))],3))


if __name__=='__main__':
    # The first two pilots used a single worker. V3 spans a user suspension.
    # All later pilots and expansion rounds launched with the shared supervisor.
    serial, parallel = [], []
    for folder in sorted(OUT.glob('sol??/batch-*')):
        if not (folder/'launch.json').exists():
            continue
        job = read(folder/'launch.json')
        if job['stage']=='pilot' and job['version']=='sol03':
            continue
        target = serial if folder.name < 'batch-20261218T145950' else parallel
        for f in sorted(folder.glob('episode-*/result.json')):
            # Quota check interrupted this client's frame 26 during a synchronous call.
            if job['version']=='sol02' and f.parent.name=='episode-1133':
                continue
            if (f.parent/'paired_native.json').is_file():
                target.append(f)
    log = (OUT/'service-20261218T122551/qwen.log').read_text()
    found = re.findall(r'INFO (\d+-\d+ \d+:\d+:\d+).*?Running: (\d+) reqs, Waiting: (\d+) reqs',log)
    samples = [(t,int(n),int(m)) for t,n,m in found if t>='12-18 14:59:50']
    answer = dict(serial=summarize('serial',serial),parallel=summarize('parallel',parallel),
                  qwen_samples=len(samples),last_sample=samples[-1][0] if samples else None,
                  running=dict(Counter(n for _,n,_ in samples)),waiting=dict(Counter(m for _,_,m in samples)))
    store(OUT/'timing.json',json.dumps(answer,indent=2)+'\n')
    print(json.dumps(answer))
