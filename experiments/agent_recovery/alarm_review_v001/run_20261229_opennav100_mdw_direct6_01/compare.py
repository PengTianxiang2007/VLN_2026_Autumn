"""Compare only completed matching first-alarm reviews, after the direct run exits."""
import csv
from datetime import datetime
import statistics as stats
from direct import CONTROL, HERE, OUT, read, save, utc
from common import MDW


def measure(root, item):
    folder = root/'episodes'/item['tag']
    d = read(folder/'decision.json')
    assert d['snapshot'] == item['snapshot'] and d['frame'] == item['frame']
    trial = folder/d['trial']
    import json
    def lines(name):
        return [json.loads(s) for s in (trial/name).read_text().splitlines() if s]
    log = [r for r in lines('context.jsonl') if 'tool' in r]
    api = lines('usage.jsonl')
    assert len(log) == len(api) == d['calls'] and log[-1]['tool']=='submit_review'
    assert log[-1]['arguments'] == d['result']
    previous = read(trial/'session.json')['started']
    wait = 0.0
    for entry, result in zip(api,log):
        wait += (datetime.fromisoformat(entry['at']) - datetime.fromisoformat(previous)).total_seconds()
        previous = result['at']
    return dict(seconds=d['seconds'],calls=d['calls'],api_seconds=round(wait,3),
                verdict=d['result']['verdict'],input_tokens=sum(a['usage']['input_tokens'] for a in api),
                output_tokens=sum(a['usage']['output_tokens'] for a in api))


def main():
    state = read(OUT/'status.json')
    assert state['phase'] in ('complete','incomplete')
    items = read(OUT/'manifest.json')['entries']
    assert len({e['tag'] for e in items}) == len(items) == 6
    with (MDW/'final/paired.csv').open(encoding='utf-8-sig') as f:
        scores = {r['tag']:r for r in csv.DictReader(f) if r['variant']=='MDW'}
    rows, failed = [], []
    for e in items:
        tag=e['tag']
        if not (OUT/'episodes'/tag/'decision.json').exists():
            failed.append(tag)
            continue
        score = scores[tag]
        row = dict(tag=tag,frame=e['frame'],success=int(score['success']),spl=float(score['spl']))
        for name,root in [('proxy',CONTROL),('direct',OUT)]:
            row.update({name+'_'+k:v for k,v in measure(root,e).items()})
        rows.append(row)
    report = dict(utc=utc(),paired=len(rows),failed=failed,wall_seconds=state['seconds'])
    if rows:
        with (HERE/'paired.csv').open('w',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        report.update(success=sum(r['success'] for r in rows),spl=stats.mean(r['spl'] for r in rows))
        for label in ('proxy','direct'):
            times = [r[label+'_seconds'] for r in rows]
            calls = sum(r[label+'_calls'] for r in rows)
            waits = sum(r[label+'_api_seconds'] for r in rows)
            report[label] = dict(calls=calls,mean_seconds=round(stats.mean(times),3),
                                 median_seconds=round(stats.median(times),3),
                                 mean_api_seconds=round(waits/calls,3))
        report.update(faster=sum(r['direct_seconds'] < r['proxy_seconds'] for r in rows),
                      agree=sum(r['direct_verdict'] == r['proxy_verdict'] for r in rows))
    save(HERE/'summary.json',report)
    print(report)


if __name__=='__main__':
    main()
