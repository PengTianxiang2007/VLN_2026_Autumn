"""Assess only the predeclared start/goal positions. Do not open any trial outcomes."""
import csv
from hashlib import sha256
import io
import math
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
RX=BASE/'run_20261226_24_rxr'
BROKEN={'740','1723','2836','5274','6723'}
SCENE='oLBMNvg9in8'
MESH='686e5c40f85d18d1035d130b401816913a4be251e719d8affded82b39a0ce7d5'


def compute():
    import habitat_sim as hs
    sys.path[:0]=[str(RX),str(BASE)]
    from split import db
    from geometry import Walker
    episodes=db()
    selected=RX/'partition.csv'
    assert sha256(selected.read_bytes()).hexdigest()=='1f8ae6e6d434d4bfc19a3f1b840a9c0cd74e2897dfddad12193edc7bfb4ee298'
    with selected.open() as f:data=list(csv.DictReader(f))
    w=Walker(ROOT)
    lines=[]
    cache={}
    for r in data:
        e,scene=r['eid'],r['scene']
        ep=episodes[e]
        assert scene==Path(ep['scene_id']).stem
        w.create(ep)
        try:
            f=w.assets/Path(ep['scene_id']).with_suffix('.navmesh')
            if scene not in cache:cache[scene]=sha256(f.read_bytes()).hexdigest()
            p=hs.ShortestPath()
            p.requested_start=ep['start_position']
            p.requested_end=w.goal
            good=w.nav.find_path(p)
            d=p.geodesic_distance
            assert good==(math.isfinite(d) and d>0)
            if not good:
                assert d==math.inf and scene==SCENE and e in BROKEN and cache[scene]==MESH
                assert all(w.nav.is_navigable(v) for v in [ep['start_position'],w.goal])
            lines.append(dict(eid=e,scene=scene,connected=int(good),geodesic_m=d,mesh=cache[scene]))
        finally:w.robot.close()
    assert len(lines)==len(set(r['eid'] for r in lines))==100
    assert {r['eid'] for r in lines if not r['connected']}==BROKEN
    text=io.StringIO()
    writer=csv.DictWriter(text,list(lines[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(lines)
    dest=HERE/'endpoints.csv'
    if not dest.exists():dest.write_text(text.getvalue())
    assert dest.read_text()==text.getvalue()
    print(sha256(dest.read_bytes()).hexdigest(),len(lines),len(BROKEN))


if __name__=='__main__':compute()
