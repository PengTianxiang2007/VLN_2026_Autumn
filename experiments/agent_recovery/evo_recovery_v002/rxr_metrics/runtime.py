"""One terminal metric exception for the five disconnected RxR episodes. No policy changes."""
import hashlib
import math
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(ROOT),str(HERE)]
from check import BROKEN,SCENE,MESH
from scripts.evo_workers import enter,digest
from core.evo_recovery.habitat import World

CHECK='3cd545e3f7318c70edbf9fa2462a01926d0b1e84ee185f43614573bad37a8bb3'
PROGRAMS={36:'run_frozen.py',45:'run_release.py',55:'deploy.py',51:'collect.py'}
original_score=World.score


def convert(q,done,distance):
    if not math.isnan(q['spl']):return q
    assert done and q['success']==0 and distance==math.inf
    assert q['episode_id'] in BROKEN and q['scene']==SCENE
    return dict(q,spl=0.,raw_spl='NaN',metric_note='disconnected-start-goal')


def final_score(self):
    q=original_score(self)
    if not math.isnan(q['spl']):return q
    assert digest(Path(self.episode.scene_id).with_suffix('.navmesh'))==MESH
    return convert(q,self.done,self.env.get_metrics()['distance_to_goal'])


def main():
    n=int(sys.argv[1])
    target,=(HERE.parent.glob('run_*_'+str(n)+'_*/'+PROGRAMS[n]))
    assert sys.argv[2]=='--gpu' and sys.argv[4:6]==['--stage','rxr']
    worker='--worker' in sys.argv
    enter(Path(__file__).resolve(),SimpleNamespace(gpu=int(sys.argv[3]),worker=worker,expert='streamvln'))
    assert worker and digest(HERE/'endpoints.csv')==CHECK
    World.score=final_score
    print('SPL exception, disconnected failed RxR episodes only. Source digests:',
         {f:digest(HERE/f) for f in ['check.py','runtime.py','endpoints.csv','start.sh']},flush=True)
    sys.path.insert(0,str(target.parent))
    sys.argv=[str(target),*sys.argv[2:]]
    runpy.run_path(str(target),run_name='__main__')


if __name__=='__main__':main()
