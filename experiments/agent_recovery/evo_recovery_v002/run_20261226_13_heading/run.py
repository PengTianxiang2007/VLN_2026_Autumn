"""Cross interface and yaw by means of six executed turns in every condition."""
import argparse
import hashlib
import math
import os
import random
import time

from prepare_heading import HERE,ROOT,OUT,REF,read,side
from core.evo_handoff.stream import sample_before,WithHistory
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import ACTIONS,observe

YAW=('aligned','side')
ARMS=('original','history','repeat')


def extra(r,state):
    a=r['side']
    assert a==side(r['eid'],r['scene'])
    return [a]*3+[a if state=='side' else 5-a]*3


def trial(world,expert,r,state,arm):
    from habitat_sim.utils.common import quat_to_coeffs,quat_rotate_vector
    import numpy as np
    started=time.perf_counter()
    world.reset()
    assert world.instruction==r['original']
    t,h=r['t'],r['h']
    slots=sample_before(h)
    obs={}
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    st=lambda:world.env.sim.get_agent_state()
    yaw=lambda:quat_rotate_vector(st().rotation,np.array([0.,0.,-1.]))
    xyz=[pos()]
    for i,a in enumerate(r['actions']):
        if i in slots:obs[i]=world.image()
        world.step(a)
        xyz.append(pos())
        assert not world.done
    before=observe(world,r)
    front=yaw()
    for a in extra(r,state):
        world.step(a)
        xyz.append(pos())
        assert not world.done and math.dist(xyz[h],xyz[-1])<1e-5
    now=yaw()
    dot=float(front@now)
    cross=float(np.cross(front,now)[1])
    assert abs(dot-int(state=='aligned'))<.0001
    if state=='side':assert abs(cross-(1 if r['side']==2 else -1))<.0001
    m=h+6
    assert m-t<=64 and m<500
    point=dict(xyz=pos(),xyzw=quat_to_coeffs(st().rotation).tolist(),cos=dot,sin=cross,
               rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest(),
               rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
               depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest())
    fingerprints=[hashlib.sha256(obs[i].tobytes()).hexdigest() for i in slots]
    n=None
    try:
        with expert.isolate():
            if arm=='original':n=expert.open(world.instruction,[],None)
            else:
                frames=[obs[i] for i in slots] if arm=='history' else [world.image()]*8
                n=WithHistory(expert,world.instruction,m,list(zip(slots,frames)))
            plan=n.propose(world.obs,m)
            assert plan['frames']==([] if arm=='original' else slots)+[m]
        initial=plan['actions'][:]
        actions=[]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            actions.append(a)
            world.step(a)
            xyz.append(pos())
            if not world.done:plan=n.propose(world.obs,m+len(actions))
        assert 0<len(actions)<=500-m
        return dict(world.score(),state=state,arm=arm,initial=initial,actions=actions,before=before,
                    point=point,slots=slots,hashes=fingerprints,xyz=xyz,elapsed=time.perf_counter()-started)
    finally:
        if n is not None:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    checks=read(HERE/'selection.json')
    assert checks['sha256']==digest(OUT/'heading.json')
    data=read(OUT/'heading.json')
    assert len(data)==len({r['eid'] for r in data})==checks['n']
    sources=[HERE/p for p in ('run.py','prepare_heading.py','selection.json','manifest.csv','start.sh')]
    sources+=[HERE.parent/REF/'prepare.py',ROOT/'scripts/evo_replay.py',ROOT/'core/evo_handoff/stream.py',
              ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    freeze(OUT,sources,dict(seed=100,budget=500,expert=args.expert,benchmark='r2r',selection=checks,
                            treatments=list(YAW),arms=list(ARMS)))
    with resident(args,[r['eid'] for r in data],OUT,benchmark='r2r') as (make_world,expert,update):
        import torch
        for r in data:
            e=r['eid']
            folder=OUT/f'episodes/episode-{e}'
            with claim(folder) as ok:
                if not ok:continue
                values={}
                for st in YAW:
                    for arm in ARMS:
                        key=st+'_'+arm
                        f=folder/(key+'.json')
                        if not f.exists():
                            update('running',episode=e,arm=key)
                            save(f,trial(make_world(e),expert,r,st,arm))
                            torch.cuda.empty_cache()
                        q=read(f)
                        assert (q['episode_id'],q['scene'],q['state'],q['arm'])==(e,r['scene'],st,arm)
                        values[key]=q
                        ref=values['aligned_original']
                        assert q['xyz'][:r['h']+7]==ref['xyz'][:r['h']+7]
                        assert q['before']==ref['before'] and q['point']['rng']==ref['point']['rng']
                        assert q['point']==values[st+'_original']['point']
                        assert q['slots']==ref['slots'] and q['hashes']==ref['hashes']
                save(folder/'scored.json',dict(eid=e,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),
                     success={k:v['success'] for k,v in values.items()}))
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
