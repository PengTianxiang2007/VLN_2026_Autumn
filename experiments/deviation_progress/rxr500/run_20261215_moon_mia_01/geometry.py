"""Post-hoc measurements. Geometry and outcomes are never used for inference."""
from functools import lru_cache
from pathlib import Path
import os, json, math, time
import numpy as np
import habitat_sim
from prepare import OUT,catalog

def measure(v):
    scene=v['episode']['scene_id']
    pf=habitat_sim.PathFinder()
    src=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/mp3d'/scene/(scene+'.navmesh')
    assert pf.load_nav_mesh(str(src)),src
    goals=np.array(v['episode']['reference_locations'],dtype=np.float32)
    @lru_cache(None)
    def distance(xyz):
        req=habitat_sim.MultiGoalShortestPath()
        req.requested_start=np.array(xyz,dtype=np.float32)
        req.requested_ends=goals
        if not pf.find_path(req) or not math.isfinite(req.geodesic_distance):
            return None
        return float(req.geodesic_distance)
    return [distance(tuple(pt)) for pt in v['xyz']]

if __name__=='__main__':
    todo=set(r['part'] for r in catalog())
    results={}
    while todo:
        for part in sorted(todo):
            f=OUT/'index'/(part+'.json')
            if not f.is_file():continue
            for key,v in json.loads(f.read_bytes()).items():
                d=measure(v)
                if None in d or d[0]>0.5:print('inspect',key,d[0],d.count(None),flush=True)
                results[key]=d
            todo.remove(part)
            print(time.strftime('%T'),part,len(results),flush=True)
        if todo:time.sleep(6)
    assert len(results)==500
    (OUT/'distances.json').write_text(json.dumps(results,allow_nan=False))
