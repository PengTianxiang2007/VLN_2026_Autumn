"""Group duplicate reference paths before splitting for recovery. No labels."""
import csv
import gzip
import json
import os
from pathlib import Path
here = Path(__file__).resolve().parent
base = here.parents[2] / 'deviation_progress/rxr500/run_20261217_memory_04'
with gzip.open(Path(os.environ['VLN_RESOURCE_ROOT']) / 'assets/StreamVLN/opennav100/rand100.json.gz') as f:
    episodes = {str(r['episode_id']):r for r in json.load(f)['episodes']}
paths = {}
with (base / 'route_metadata.csv').open() as f:
    for r in csv.DictReader(f):
        if r['group'] != 'open':
            continue
        e = episodes[r['episode']]
        points = tuple(map(tuple, e['reference_path']))
        key = e['scene_id'], min(points, points[::-1])
        paths.setdefault(key, []).append(r['episode'])
ids = sum(paths.values(), [])
assert set(ids) == set(episodes) and len(ids) == 100 and len(paths) == 96
for group in paths.values():
    assert len({(ids.index(i) >= 20, ids.index(i) >= 50) for i in group}) == 1
for name, seq in [('pilot', ids[:20]), ('expand', ids[20:50]), ('confirm', ids[50:])]:
    print(name, len(seq), ' '.join(seq))
    with (here / (name+'.txt')).open('x') as f:
        print(' '.join(seq), file=f)
