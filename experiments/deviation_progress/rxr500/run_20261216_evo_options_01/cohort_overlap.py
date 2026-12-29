"""Compare route identity and shared houses, without reading any navigation scores."""
from pathlib import Path
import sys

from cohorts import (HERE, OPEN, REPRO, ROOT, GUARD, RES, GUIDE, SAMPLE,
                     SOURCE_A, read, zipped, sha, once)
from meter import save_csv


def signatures(episodes, corpus):
    rows=[]
    for ep in episodes:
        scene=Path(ep['scene_id']).stem
        route=tuple(map(tuple,ep['reference_path']))
        text=' '.join(ep['instruction']['instruction_text'].lower().split())
        start=tuple(ep['start_position'])
        goal=tuple(ep['goals'][0]['position'])
        rows.append(dict(episode=(corpus, str(ep['episode_id'])),scene=scene,
                         scene_route=(scene, str(ep['trajectory_id'])),
                         text=text, path=(scene,route), undirected=(scene,min(route,route[::-1])),
                         start=(scene,start),goal=(scene,goal),same_endpoints=(scene,start,goal)))
    return {k:{r[k] for r in rows} for k in rows[0]}


def inspect(actual):
    plan=read(SAMPLE)
    assert sha(GUIDE)==plan['guide_sha']
    for name,digest in plan['split_hashes'].items():
        assert sha(ROOT/name)==digest
    raw={str(ep['episode_id']):ep for ep in zipped(GUIDE)}
    def group(items):
        episodes=[raw[str(row['episode_id'])] for row in items]
        for row,ep in zip(items,episodes):
            assert str(ep['trajectory_id'])==str(row['trajectory_id'])
            assert Path(ep['scene_id']).stem==row['scene']
        return signatures(episodes,'rxr')
    full=plan['paired']
    if actual:
        seal=read(HERE/'paired_sealed.json')
        assert seal['plan']==sha(SAMPLE)
        full=[r for r in full if r['episode_id'] not in set(seal['skipped'])][:plan['target']]
    assert len(full)==(150 if actual else 165)
    sets={'D':group(full),'A':group(read(SOURCE_A)['rxr']),
          'B':group(read(OPEN/'run_20261216_evo_transfer_02/reserved.json')['rxr']),
          'C_reserve':group([r for rows in read(GUARD/'independent.json')['lanes'].values() for r in rows]),
          'Online500':group(read(REPRO/'online500_20261201/cohort500.json')['episodes']),
          'Nov400':group(read(REPRO/'run_20261123_01/episodes.json')['episodes']),
          'OpenNav':signatures(zipped(RES/'opennav100/rand100.json.gz'),'opennav')}
    assert sets['A']==group(plan['validation_asena'])
    if not actual:
        # Preserve the registered sample. Mark potential physical overlap
        # before scoring, even though a route walked backwards has another ID.
        occupied={k:set() for k in ('undirected','same_endpoints')}
        for old in [s for n,s in sets.items() if n!='D'] + [signatures([raw['4']],'rxr')]:
            for k in occupied:
                occupied[k].update(old[k])
        excluded={}
        for ref in full:
            one=group([ref])
            reasons=[k for k in occupied if one[k] & occupied[k]]
            if reasons:
                excluded[ref['episode_id']]=reasons
            for k in occupied:
                occupied[k].update(one[k])
        item=dict(plan=sha(SAMPLE),excluded=excluded,
                  purpose='Sensitivity only. Retain all 150 valid paired routes in the primary table.')
        out=HERE/'overlap_flags.json'
        if not out.exists():
            once(out,item)
        assert read(out)==item
    results=[]
    for source,keys in sets.items():
        results.append(dict(group=source,**{k:len(values) for k,values in keys.items()}))
        if source!='D':
            results.append(dict(group='D & '+source,
                                **{k:len(values & sets['D'][k]) for k,values in keys.items()}))
    save_csv(HERE/('route_overlap.csv' if actual else 'reserved_overlap.csv'),results)


if __name__=='__main__':
    assert sys.argv[1:] in (['paired'],['reserved'])
    inspect(sys.argv[1]=='paired')
