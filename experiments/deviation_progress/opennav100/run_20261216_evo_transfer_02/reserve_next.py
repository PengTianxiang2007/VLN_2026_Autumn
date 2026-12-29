from setup_paths import *
import gzip
from reserve import RESOURCES
origin=json.loads(gzip.decompress((RESOURCES/'assets/StreamVLN/opennav100/rand100.json.gz').read_bytes()))['episodes']
excluded={(Path(e['scene_id']).stem,str(e['trajectory_id'])) for e in origin}
excluded_cases={p.stem for p in (PRIOR/'v38/RxR').glob('*.jsonl')}
pool={r['episode_id']:r['case'] for r in rows(TEST) if r['success']!='' and r['spl']!=''}
assert len(pool)==486
first=read(FIRST/'reserved.json')['rxr']
excluded.update((e['scene'],str(e['trajectory_id'])) for e in first)
excluded_cases.update(e['case'] for e in first)
salt='transfer-rxr-confirm-20261216'
rank=lambda e:sha((salt+str(e['episode_id'])).encode())
items=read(INDEX/'cohort500.json')['episodes']
selected=[]
for e in sorted(items,key=rank):
    k=pool.get(str(e['episode_id']))
    pair=e['scene'],str(e['trajectory_id'])
    if not k or k in excluded_cases or pair in excluded or not e['language'].startswith('en'):continue
    selected.append(dict(case=k,**e))
    excluded.add(pair)
    if len(selected)==150:break
assert len({e['case'] for e in selected})==150
put_once(HERE/'reserved.json',dict(created=stamp(),salt=salt,excluded_cases=sorted(excluded_cases),cohort_digest=sha((INDEX/'cohort500.json').read_bytes()),rxr=selected))
print(len(selected),len(set(e['scene'] for e in selected)))
