"""Offline historical comparisons, independent of the navigation controller."""
import csv
import json
from pathlib import Path
from statistics import mean
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE = ROOT/'outputs/deviation_progress/opennav100/run_20261211_online_01'
sys.path.insert(0, str(HERE.parent/'run_20261218_m192_01'))
from pairs import OUT as REPEATS, paired, read


def store(path, value):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
    Path(stream.name).replace(path)


def match(path):
    # The first actual takeover (including a zero-move restart) ends the comparison.
    # A pass-through preserves the original queue. With no takeover, check to the end.
    baseline = [REPEATS/name/path.name for name in ['native-streamvln','native-r2-streamvln']
                if (REPEATS/name/path.name/'result.json').exists()]
    if len(baseline) != 1:
        raise ValueError(f'Expected one same-interface native capture for {path}')
    cache = path/'pair_20261218.json'
    if not cache.exists():
        store(cache, paired(path,baseline[0]))
    return read(cache)


def report():
    ids = (OUT/'ids.txt').read_text().split()
    if not set(ids) <= set((HERE.parent/'run_20261218_m192_01/development.txt').read_text().split()):
        raise ValueError('Only the 50 development routes are eligible for this report')
    old = {}
    for lane in BASE.glob('lane[01]/result.json'):
        for r in map(json.loads, lane.read_text().splitlines()):
            i = str(r['episode_id'])
            if i in ids:
                assert i not in old
                old[i] = r
    assert set(ids) == set(old)
    paths = {}
    for f in OUT.glob('batch-*/episode-*/result.json'):
        i = f.parent.name.split('-')[1]
        if i not in ids:
            continue
        if i in paths:
            raise ValueError(f'Duplicate scored episode {i}')
        paths[i] = f.parent
    rows = []
    for i in ids:
        if i not in paths:
            continue
        folder = paths[i]
        row = match(folder)
        b = old[i]
        assert row['episode']==i and row['expert']=='streamvln' and row['seed']==100
        assert row['scene']==b['scene_id']
        delta = row['change'] if row['interventions'] and row['prefix_match'] else 0
        rows.append(dict(episode=i,seed=100,native=row['before'],native_spl=row['base_spl'],
            success=row['after'],spl=row['spl'],prefix_match=row['prefix_match'],cut=row['prefix_end'],
            attributable_delta=delta, native_1211=int(b['success']), native_1211_spl=b['spl'],
            takeovers=row['interventions'],moves_by_takeover=row['external_each'],
            external_moves=row['external'],probes=row['probes'],steps=row['steps'],
            from_first_takeover_s=row['first_control_to_score_s'],seconds=row['total_s'],
            decisions=row['decisions'],batch=folder.parent.name))
    summary = dict(scored=len(rows),total=len(ids),reference='20261218-native-streamvln-seed100')
    if rows:
        for tag,s,spl in [('StreamVLN','native','native_spl'),('Sol','success','spl'),
                          ('StreamVLN_1211','native_1211','native_1211_spl')]:
            summary[tag]=dict(success=sum(r[s] for r in rows),sr=mean(r[s] for r in rows),
                              spl=mean(r[spl] for r in rows))
        summary.update(rescued=sum(r['attributable_delta']>0 for r in rows),
                       harmed=sum(r['attributable_delta']<0 for r in rows),
                       prefix_mismatch=[r['episode'] for r in rows if not r['prefix_match']],
                       no_takeover_changed_vs_1211=[r['episode'] for r in rows if not r['takeovers']
                                                     and r['native_1211']!=r['success']],
                       intervened=sum(bool(r['takeovers']) for r in rows),
                       takeovers=sum(r['takeovers'] for r in rows),
                       moves=sum(r['external_moves'] for r in rows))
        with tempfile.NamedTemporaryFile('w',dir=OUT,delete=False,newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        Path(f.name).replace(OUT/'paired.csv')
    store(OUT/'summary.json',summary)
    print(json.dumps(summary),flush=True)
    return summary


if __name__=='__main__':
    stats=report()
    if len(sys.argv)==3 and sys.argv[1]=='--screen':
        batch=OUT/sys.argv[2]
        if stats['scored']>=5 and stats['harmed']-stats['rescued']>=2:
            store(batch/'early_stop.json',stats)
