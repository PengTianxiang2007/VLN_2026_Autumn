"""Post-hoc route distances only. No renderer, agent, or simulator loop is constructed."""
from functools import lru_cache
import os
import json
from pathlib import Path
import math
import numpy as np
import habitat_sim
from prepare import OUT, ROOT, load_jsonl

def geometry(c):
    path=ROOT/c['capture']
    info=json.loads((path/'episode.json').read_text())
    trace=load_jsonl(path/'trace.jsonl')
    mesh=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/mp3d'/c['scene']/(c['scene']+'.navmesh')
    pf=habitat_sim.PathFinder()
    assert pf.load_nav_mesh(str(mesh)),mesh
    points=np.array(info['reference_locations'],dtype=np.float32)
    @lru_cache(None)
    def distance(xyz):
        req=habitat_sim.MultiGoalShortestPath()
        req.requested_start=np.array(xyz,dtype=np.float32)
        req.requested_ends=points
        if not pf.find_path(req) or not math.isfinite(req.geodesic_distance):
            raise RuntimeError((c['key'],xyz,points.shape))
        return float(req.geodesic_distance)
    d=[distance(tuple(t['pose']['xyz'])) for t in trace]
    assert d[0]<0.5,(c['key'],d[0])
    end=None
    if c['qwen_B'] is not None:
        prev=OUT.parent/('run_20261213_'+c['backbone']+'_replay_01')/str(c['episode_id'])
        attempt=json.loads((prev/'done.json').read_text())['attempt']
        evt=next(v for v in load_jsonl(prev/attempt/'qwen_supervision/events.jsonl') if v['kind']=='verdict' and v['deviated'])
        assert evt['B']==c['qwen_B']
        end=evt['window_end']
    return dict(distances=d,qwen_window_end=end)

if __name__=='__main__':
    output={}
    for c in json.loads((OUT/'cases.json').read_bytes()):
        output[c['key']]=geometry(c)
        if len(output)%25==0:print(len(output),c['key'],flush=True)
    (OUT/'distances.json').write_text(json.dumps(output,allow_nan=False))
