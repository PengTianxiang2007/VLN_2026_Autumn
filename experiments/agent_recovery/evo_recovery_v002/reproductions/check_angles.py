"""Exercise #53/#54 timing and geometry on CPU. No neural inference, outcome, or RGB data."""
from contextlib import nullcontext
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
import gzip
import json
import math
import sys

import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/'run_20261227_54_recipient'))
import recipient as other
from recipient import mid,dev
from geometry import Walker
from measure_transfer import verify_frames


class FloorOnly:
    """Real navmesh, no renderer. The image buffers encode only the action index."""
    seed=100
    def __init__(self,walker,ep):
        self.ep,self.w=ep,walker
        self.instruction=ep['instruction']['instruction_text']
        self.env=self
        self.sim=self
        self.running=False
        self.obs={'depth':np.zeros((2,2),dtype='float32')}
    def reset(self):
        self.close()
        self.w.create(self.ep)
        self.running=True
        self.clock=0
        self.done=False
    def close(self):
        if self.running:self.w.robot.close()
        self.running=False
    def image(self):return Image.new('RGB',(2,2),(self.clock%256,0,0))
    def get_agent_state(self):return self.w.robot.get_state()
    def get_metrics(self):return dict(distance_to_goal=self.w.geodesic(self.get_agent_state().position))
    def step(self,a):
        assert not self.done
        if a:self.w.robot.act(['','move_forward','turn_left','turn_right'][a])
        else:self.done=True
        self.clock+=1
    def score(self):
        assert self.done
        return dict(episode_id=str(self.ep['episode_id']),scene=Path(self.ep['scene_id']).stem)


class Stop:
    def __init__(self,*args):
        self.frames=[i for i,_ in args[-1]] if args else []
        self.agent=SimpleNamespace(model=None)
    def propose(self,obs,t):
        if self.agent.model:
            reader=self.agent.model
            slots=np.linspace(0,reader.h-1,7,dtype=int).tolist()+[reader.h]
            src=other.engine.sources(slots,reader.h,reader.arm)
            reader.trace.append(dict(slots=slots,sources=src))
            self.frames=slots[:-1]
        return dict(generated=True,frames=self.frames+[t],actions=['stop'])
    def close(self):pass


class Offline:
    name='streamvln'
    def isolate(self):return nullcontext()
    def open(self,*a):return Stop()


def main():
    records=mid.positions()
    file=mid.ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    with gzip.open(file,'rt') as fd:
        db={str(t['episode_id']):t for t in json.load(fd)['episodes']}
    walker=Walker(mid.ROOT)
    archive=dev.empty()
    expert=Offline()
    # Exercise both paths from handcrafted counts. No fitted state is read.
    archive['straight']={'history':[2,2],'original':[0,2]}
    visits=0
    for i,r in enumerate(records):
        world=FloorOnly(walker,db[r['eid']])
        try:
            ref=None
            for st in other.STATES:
                corr=other.executed(r,st)
                sector,angle=dev.sector(corr)
                label=mid.application(r['eid'],st,sector,angle,dev.controller(archive))
                face=None
                arms=other.ARMS if i<2 else [label['chosen']]
                for arm in arms:
                    v=other.run(world,expert,r,archive,st,arm,label)
                    v=json.loads(json.dumps(v))
                    if ref is None:ref=v
                    if face is None:face=v
                    other.validate(v,ref,face,r,st,arm)
                    verify_frames(v,r['h'],arm)
                    assert len(v['prefix'])==r['h']+7
                    if st in mid.STATES:
                        with patch('core.evo_handback.WithHistory',Stop):
                            q=mid.episode(world,expert,archive,r,st,arm,label)
                        q=json.loads(json.dumps(q))
                        assert q['before_turns']==v['before_turns'] and q['correction']==corr
                        assert q['point']==dict(v['point'],cos=q['point']['cos'],sin=q['point']['sin'],depth=q['point']['depth'])
                        assert q['xyz'][:-1]==v['prefix']
                        mid.compare_record(q,q,q,r,st,arm)
                    visits+=1
            if i==0:assert other.run(world,expert,r,archive)['actions']==[0]
        finally:world.close()
    print('CPU only, no predictions:',len(records),'routes,',visits,'recipient timing checks')


if __name__=='__main__':main()
