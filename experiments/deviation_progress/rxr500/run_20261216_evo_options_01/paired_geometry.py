"""Independent post-scoring check. Never imported by the monitor or selection programs."""
import gzip
import json
from collections import defaultdict

from cohorts import HERE, OUT, ROOT, RES, read, sha
from evaluate_profiles import verify
from geometry_audit import distances
from meter import save_csv


def measure():
    frozen = verify()
    manifest = read(HERE/'predictions.json')
    seal = read(HERE/'paired_sealed.json')
    assert manifest['policy'] == sha(HERE/'frozen.json')
    assert (HERE/'paired_metrics.csv').is_file() and len(manifest['files']) == 300
    with gzip.open(RES/'rxr/val_unseen/val_unseen_guide_gt.json.gz') as f:
        guide = json.load(f)
    rows = []
    for k,digest in manifest['files'].items():
        assert sha(OUT/'predictions'/(k+'.json')) == digest
        assert sha(OUT/'scores'/(k+'.json')) == seal['truth'][k]
        assert sha(OUT/'rgb'/(k+'.json')) == seal['front'][k]
        decision = read(OUT/'predictions'/(k+'.json'))
        label = read(OUT/'scores'/(k+'.json'))
        c = read(OUT/'rgb'/(k+'.json'))
        folder = ROOT / c['capture']
        if k.startswith('S'):
            folder = folder.parent
        trace = list(map(json.loads, (folder/'trace.jsonl').read_text().splitlines()))
        assert len(trace) == len(c['actions']) + 1
        for step in trace:
            pose = step['pose']
            if 'xyz' in pose:
                pose['position'] = pose['xyz']
        ds = distances(label, trace, guide)
        # The last state after an executed STOP duplicates the proposal state.
        if c['actions'][-1] == 0:
            ds = ds[:-1]
        off = {j for j,d in enumerate(ds) if d is not None and d > 2.0}
        for name in frozen['policies']:
            windows = decision['windows']
            alarms = [windows[j]['end'] for j in decision['decisions'][name]['alarms']
                      if not windows[j]['stop']]
            matches = sorted(set(alarms) & off)
            rows.append(dict(expert=label['expert'], key=k, version=name,
                             success=label['success'], missing=ds.count(None),
                             over=int(bool(off)), moving=int(bool(alarms)),
                             moving_over=int(bool(matches)),
                             first_over=int(bool(alarms) and alarms[0] in off),
                             moving_over_frames=len(matches), moving_frames=len(alarms)))
    totals = []
    for name in frozen['policies']:
        for expert in ('asena', 'streamvln', 'combined'):
            group = [r for r in rows if r['version'] == name and
                     (expert == 'combined' or r['expert'] == expert)]
            summary = {key:sum(x[key] for x in group) for key in (
                'missing','over','moving','moving_over','first_over','moving_over_frames','moving_frames')}
            totals.append(dict(expert=expert,version=name,n=len(group),**summary))
    save_csv(HERE/'paired_geometry_cases.csv',rows)
    save_csv(HERE/'paired_geometry.csv',totals)


if __name__ == '__main__':
    measure()
