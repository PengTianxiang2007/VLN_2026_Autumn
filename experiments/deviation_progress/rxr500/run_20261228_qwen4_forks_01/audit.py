"""Compare stored records, actual reads and blind-window markings, outside inference."""
import csv
import sys
from collections import Counter
from experiment import G, HERE, OUT, load, save
from core.evo_recovery.m192_memory import history, junctions

def audit(phase, arm):
    panel = 'dev' if phase.startswith('dev') else 'rest' if phase=='full' else phase
    tags = load(HERE/'split.json')[panel]
    rgb = {(r['tag'],int(r['start'])):r['split_visible']
           for r in csv.DictReader((HERE/'dev_views.csv').open())} if panel=='dev' else {}
    counts = Counter()
    details = []
    for t in tags:
        p = (OUT.with_name(G.name)/'fixed10' if arm=='original' else OUT/phase/arm)/t
        if not (p/'result.json').exists():
            continue
        m = load(p/'result.json')['memory']
        counts['trajectories'] += 1
        reads = set()
        latest = {}
        for i,r in enumerate(history(m)):
            if (i and r['stop']) or not r.get('views'):
                continue
            if i and latest:
                obj = load(p/f'call-{i:04d}.json')['input']
                assert obj['kind']=='segment'
                read = obj['data']['prior']['latest_fork']
                assert read == next(reversed(latest.values()))
                counts['read_windows'] += 1
                reads.add(read['at'])
            vis = rgb.get((t,r['start']),'unrated')
            counts[vis+'_windows'] += 1
            if r['forks']:
                counts[vis+'_logged'] += 1
            for f in r['forks']:
                latest[f['at']] = f
                details.append(dict(tag=t, start=r['start'], end=r['end'], split_visible=vis,
                                    **f, used_later='', frames=r['views'], executed=r['executed']))
        assert list(latest.values())==junctions(m)
        counts['unique_by_at'] += len(latest)
        counts['read_by_at'] += len(reads)
        counts['read_trajectories'] += bool(reads)
        for row in reversed(details):
            if row['tag']!=t:break
            row['used_later']=int(row['at'] in reads)
    d=HERE/phase
    d.mkdir(exist_ok=True)
    save(d/f'{arm}_audit.json',dict(counts))
    if details:
        with (d/f'{arm}_forks.csv').open('w') as out:
            w=csv.DictWriter(out,fieldnames=list(details[0]))
            w.writeheader()
            w.writerows(details)
    print(phase,arm,dict(counts))

if __name__=='__main__':
    for arm in sys.argv[2:]:audit(sys.argv[1],arm)
