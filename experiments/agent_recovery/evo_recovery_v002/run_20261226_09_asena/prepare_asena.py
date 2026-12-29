"""Apply the unmodified run-03 physical return protocol to ASENA's own native logs."""
import gzip
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261219_asena_sol_opennav100_01/native'
REF='run_20261226_03_oracle'
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parent/REF)]
from paired import table,read


def main():
    import prepare
    import habitat_sim as hs
    prepare.BASE=BASE
    assets=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN'
    episodes=json.loads(gzip.open(assets/'opennav100/rand100.json.gz').read())['episodes']
    spans=read(OUT.parent/REF/'spans.json')
    assert len(episodes)==100==len(set(str(e['episode_id']) for e in episodes))==len(spans)
    all_rows=[]
    matched=[]
    last=None
    for ep in sorted(episodes,key=lambda x:x['scene_id']):
        if last!=ep['scene_id']:
            nav=hs.PathFinder()
            last=ep['scene_id']
            assert nav.load_nav_mesh(str(ROOT/'backbone/asenavln/data/scene_datasets'/Path(last).with_suffix('.navmesh')))
        r=prepare.generate(ep,nav)
        e=r['eid']
        base=BASE/f'episode-{e}'
        b=read(base/'result.json')
        assert (b['episode_id'],b['seed'],b['expert'],b['mode'],b['budget'],b['instruction'],b['scene'])==(
            e,100,'asenavln','native',500,r['text'],r['scene'])
        all_rows.append({k:r.get(k) for k in 'eid scene status t dt st h moves dh sh length heading_error goal_dist'.split()})
        if r['status']!='ready':continue
        sub=spans[e]
        n=sum(seg['s']<=r['sh']+.25 for seg in sub[:-1])
        r.update(original=r.pop('text'),chunks=len(sub),cut=n)
        r['residual']=r['original'][sub[n]['lo']:]
        assert r['residual'].strip() and bool(n)==(r['original']!=r['residual'])
        plans=[]
        with (base/'events.jsonl').open() as f:
            for s in f:
                ev=json.loads(s)
                if ev['kind']!='proposal': continue
                assert ev['frame']==len(plans)
                plans.append(ev['plan']['actions'])
                if ev['frame']==r['t']: break
        assert len(plans)==r['t']+1 and [prepare.ACT.index(x[0]) for x in plans[:-1]]==r['actions'][:r['t']]
        r['discarded']=plans[-1]
        matched.append(r)
    dest=OUT/'matched.json'
    data=json.dumps(matched,allow_nan=False,ensure_ascii=False,indent=1)+'\n'
    if dest.exists():assert data==dest.read_text()
    else:dest.write_text(data)
    table(HERE/'manifest.csv',all_rows)
    print(Counter(r['status'] for r in all_rows))
    print('away/crop',Counter((r['goal_dist']>=3,r['cut']>0) for r in matched))
    print(len(matched),hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__=='__main__':main()
