"""Post-score comparison of geometric return evidence. No model imports positions."""
import csv
import json
import math
from lite import BASE, OUT, HERE, cohort, ROOT
from replay_lite import inputs
from analysis_io import save


def audit(group):
    # Position is opened in this offline evaluator only, after saving all predictions.
    assert (HERE/f'metrics_{group}.csv').exists()
    raw=OUT/f'links_{group}.json'
    assert cohort.sha(raw)==cohort.read(HERE/f'predictions_{group}.json')['links']
    events=cohort.read(raw)
    previous=list(csv.DictReader((BASE/f'closures_{group}.csv').open()))
    full={(x['key'],int(x['from_frame']),int(x['to_frame'])) for x in previous}
    current=set()
    rows=[]
    for key, c in inputs(group):
        if not events[key]:
            continue
        folder=ROOT/c['capture']
        source=folder/'trace.jsonl'
        if not source.exists():
            source=folder.parent/'trace.jsonl'
        poses=[json.loads(line)['pose'] for line in source.read_text().splitlines()]
        points=[p.get('position',p.get('xyz')) for p in poses]
        for a,b in events[key]:
            assert a<b<len(points)
            current.add((key,a,b))
            distance=math.dist(points[a],points[b])
            excursion=max(math.dist(points[a],p) for p in points[a:b+1])
            rows.append(dict(group=group,key=key,from_frame=a,to_frame=b,also_full=int((key,a,b) in full),
                             distance=round(distance,5),excursion=round(excursion,5),
                             within_1m=int(distance<=1),within_half=int(distance<=.5),
                             left_1m=int(excursion>=1)))
    before=cohort.read(BASE/f'geometry_{group}.json')
    assert len(previous)==before['closures']
    summary=dict(group=group,trajectories=len(events),full_links=len(full),
             full_trajectories=before['with_revisit'],full_near=before['within_1m'],
             full_left=before['left_1m'],lite_links=len(rows),lite_trajectories=sum(bool(x) for x in events.values()),
             lite_near=sum(x['within_1m'] for x in rows),lite_half=sum(x['within_half'] for x in rows),
             lite_left=sum(x['left_1m'] for x in rows),same_pair=len(full&current),
             full_only=len(full-current),lite_only=len(current-full))
    print(*summary.values())
    return summary,rows


if __name__ == '__main__':
    counts, details = [], []
    for g in ('open','D','E','F'):
        total, items = audit(g)
        counts.append(total)
        details.extend(items)
    save(HERE/'links.csv',counts)
    save(HERE/'matches.csv',details)
