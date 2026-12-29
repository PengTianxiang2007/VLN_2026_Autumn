"""CPU verification adapter for the five RxR tasks with disconnected endpoints.

Invoke only in front of the corresponding frozen analysis script. No simulated observation
or choice is produced here. Ordinary tasks call the original geometry functions.
"""
import csv
import math
from hashlib import sha256
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
sys.path[:0]=[str(ROOT),str(HERE),str(BASE)]
from check import SCENE,BROKEN,MESH
from geometry import Walker
from paired import project

ENDPOINTS='3cd545e3f7318c70edbf9fa2462a01926d0b1e84ee185f43614573bad37a8bb3'
ordinary_dist=Walker.geodesic
ordinary_replay=Walker.replay


def member(ep):
    return (Path(ep['scene_id']).stem==SCENE and str(ep['episode_id']) in BROKEN
            and ep['info'].get('role')=='guide')


def distance(self,pos):
    if not member(self.task):return ordinary_dist(self,pos)
    import habitat_sim as hs
    p=hs.ShortestPath()
    p.requested_start=pos
    p.requested_end=self.goal
    found=self.nav.find_path(p)
    assert not found and p.geodesic_distance==math.inf
    return math.inf


def replay(self,ep,seq,q):
    if not member(ep):return ordinary_replay(self,ep,seq,q)
    points=self.trace(ep,seq)
    assert self.geodesic(points[0])==self.geodesic(points[-1])==math.inf
    assert int(q['success'])==0 and q['spl']==0.
    assert q['raw_spl']=='NaN' and q['metric_note']=='disconnected-start-goal'
    return points


def held_exclusion():
    # Only before the independent #52 reference-assisted selection. No destination exists
    # at finite distance here. Carry over the verified native departure time, if any.
    source=BASE/'run_20261226_03_oracle'
    sys.path.insert(0,str(source))
    import prepare
    sys.path.pop(0)
    assert Path(prepare.__file__).resolve()==source/'prepare.py'
    standard=prepare.generate
    def generate(ep,nav):
        if not member(ep):return standard(ep,nav)
        e=str(ep['episode_id'])
        with (BASE/'run_20261226_36_frozen'/'paired.csv').open() as f:
            r,=[v for v in csv.DictReader(f) if v['block']=='rxr' and v['eid']==e]
        assert r['scene']==SCENE
        t=int(r['departure']) if r['departure'] else None
        return dict(eid=e,scene=SCENE,text=ep['instruction']['instruction_text'],t=t,status='disconnected')
    prepare.generate=generate


def install():
    assert sha256((HERE/'endpoints.csv').read_bytes()).hexdigest()==ENDPOINTS
    mesh=Walker(ROOT).assets/'mp3d'/SCENE/(SCENE+'.navmesh')
    assert sha256(mesh.read_bytes()).hexdigest()==MESH
    Walker.geodesic=distance
    Walker.replay=replay


def main():
    install()
    target=Path(sys.argv[1]).resolve()
    assert BASE in target.parents and target.name in {
        'score_frozen.py','score_release.py','score_online.py','score_check.py','measure.py','held_positions.py'}
    if target.name=='held_positions.py':held_exclusion()
    sys.path.insert(0,str(target.parent))
    sys.argv=[str(target),*sys.argv[2:]]
    print('Disconnected RxR endpoints / failed-SPL adapter',sha256(Path(__file__).read_bytes()).hexdigest())
    runpy.run_path(str(target),run_name='__main__')


if __name__=='__main__':main()
