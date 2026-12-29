"""Post-hoc proximity of actual alerts to the reference walk. No GPU or policy inference."""
import csv,math,json,gzip
from functools import lru_cache
import numpy as np
import habitat_sim
from plan import OUT,HERE,RES,ROOT,read

@lru_cache(None)
def finder(scene):
    pf=habitat_sim.PathFinder()
    assert pf.load_nav_mesh(str(RES/'mp3d'/scene/(scene+'.navmesh')))
    return pf

def distances(ref,trace,guide):
    pf=finder(ref['scene'])
    targets=np.array(guide[ref['episode_id']]['locations'],dtype=np.float32)
    @lru_cache(None)
    def d(x):
        req=habitat_sim.MultiGoalShortestPath()
        req.requested_start=np.array(x,dtype=np.float32)
        req.requested_ends=targets
        return float(req.geodesic_distance) if pf.find_path(req) and math.isfinite(req.geodesic_distance) else None
    return [d(tuple(p['pose']['position'])) for p in trace]

def compare():
    assert (HERE/'independent_metrics.csv').is_file()
    with gzip.open(RES/'rxr/val_unseen/val_unseen_guide_gt.json.gz') as f:
        guide=json.load(f)
    labels={x['key']:x for x in read(OUT/'reference.json')}
    out=[]
    for c in read(OUT/'front.json'):
        k=c['key']
        windows=read(OUT/'base'/(k+'.json'))['windows']
        trace=list(map(json.loads,(ROOT/c['capture']).parent.joinpath('trace.jsonl').read_text().splitlines()))
        ds=distances(labels[k],trace,guide)
        assert len(ds)==len(c['actions'])+1
        valid=[v for v in ds if v is not None]
        over=any(v>2 for v in valid)
        for config in read(HERE/'locked.json')['settings']:
            name=config['name']
            hits=[w['end'] for w in windows if not w['stop'] and w['decisions'][name]['alarm']]
            over_hits=[t for t in hits if ds[t] is not None and ds[t]>2]
            out.append(dict(key=k,name=name,success=labels[k]['success'],missing=ds.count(None),
                over=int(over),any_moving=int(bool(hits)),any_moving_over=int(bool(over_hits)),
                first_moving_distance=ds[hits[0]] if hits else ''))
    with (HERE/'independent_geometry.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,list(out[0]))
        writer.writeheader()
        writer.writerows(out)
    for name in sorted({r['name'] for r in out}):
        rows=[r for r in out if r['name']==name]
        print(name,len(rows),{k:sum(r[k] for r in rows) for k in ('over','any_moving','any_moving_over','missing')})
if __name__=='__main__':compare()
