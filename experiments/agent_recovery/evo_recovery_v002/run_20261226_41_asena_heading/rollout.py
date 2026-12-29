"""ASENA. Same pre-turn history, balanced turn budget and two different current views."""
import argparse
import hashlib
import importlib.util
import math
import os
from pathlib import Path
import random
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=HERE.parent/'run_20261226_09_asena'
HEADING=HERE.parent/'run_20261226_13_heading'
MATCH=OUT.parent/OLD.name/'matched.json'
sys.path[:0]=[str(ROOT),str(OLD),str(HERE.parent),str(HEADING)]
from prepare_heading import side
from scripts.evo_workers import enter,claim,freeze,save,digest,utc
from paired import read
# Load an independent instance of 09's ASENA context and redirect only its status files.
spec=importlib.util.spec_from_file_location('frozen_asena',OLD/'run.py')
engine=importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)
engine.OUT=OUT
ARMS=('original','history','repeat')
ANGLES=('aligned','side')


def cohort():
    assert digest(MATCH)==engine.EXPECTED
    items=[r for r in read(MATCH) if r['goal_dist']>=3.]
    assert len(items)==22==len(set(r['eid'] for r in items))
    for r in items:
        assert r['h']+6<500 and r['moves']+6<=64 and r['moves']==r['h']-r['t']
    return items


def sha(im):return hashlib.sha256(im.tobytes()).hexdigest()


def trial(world,expert,r,yaw,arm):
    import numpy as np
    from habitat_sim.utils.common import quat_rotate_vector,quat_to_coeffs
    started=time.perf_counter()
    world.reset()
    h,t=r['h'],r['t']
    e=r['eid']
    assert world.instruction==r['original'] and len(r['actions'])==h
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    rot=lambda:world.env.sim.get_agent_state().rotation
    direction=lambda:quat_rotate_vector(rot(),np.array([0.,0.,-1.]))
    history,xyz=[],[pos()]
    for i,a in enumerate(r['actions']):
        if i==t:take=time.perf_counter()
        history.append(world.image())
        assert 1<=a<=3
        world.step(a)
        xyz.append(pos())
        assert not world.done
    old=read(OUT.parent/OLD.name/'episodes'/('episode-'+e)/'original.json')
    assert xyz==old['xyz'][:h+1] and sha(world.image())==old['point']['rgb']
    assert abs(float(world.env.get_metrics()['distance_to_goal'])-r['goal_dist'])<.01
    front=direction()
    sign=side(e,r['scene'])
    turns=[sign]*3+([sign]*3 if yaw=='side' else [5-sign]*3)
    for a in turns:
        world.step(a)
        xyz.append(pos())
        assert not world.done and math.dist(xyz[h],xyz[-1])<1e-5
    u=h+6
    v=direction()
    assert abs(float(front@v)-int(yaw=='aligned'))<.0001
    if yaw=='side':assert abs(float(np.cross(front,v)[1])-(1 if sign==2 else -1))<.0001
    point=dict(xyz=pos(),xyzw=quat_to_coeffs(rot()).tolist(),rgb=sha(world.image()),
               depth=sha(world.obs['depth']) if 'depth' in world.obs else None,
               rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest())
    hashes=[sha(im) for im in history]
    session=expert.open(r['original'],[],None)
    try:
        record=None
        if arm!='original':
            session.ids=list(range(h))
            session.agent.frames=history[:]
            record=engine.InputViews(session.agent.model,h,arm)
            session.agent.model=record
        p=session.propose(world.obs,u)
        initial=p['actions'][:]
        first=p['frames'][:]
        if record:
            assert first==record.trace[0]['slots'][:-1]+[u] and len(first)==8
        else:assert first==[u]
        actions=[]
        while not world.done:
            a=engine.ACTIONS.index(p['actions'][0])
            actions.append(a)
            world.step(a)
            xyz.append(pos())
            if not world.done:p=session.propose(world.obs,u+len(actions))
        scored=world.score()
        end=time.perf_counter()
        assert 0<len(actions)<=500-u and len(xyz)==u+1+len(actions)
        return dict(scored,yaw=yaw,arm=arm,turns=turns,point=point,history=hashes,xyz=xyz,
                    inputs=record.trace if record else [],frames=first,initial=initial,actions=actions,
                    elapsed=end-take,total_seconds=end-started)
    finally:session.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='asenavln')
    args=p.parse_args()
    enter(HERE/'rollout.py',args)
    items=cohort()
    upstream=engine.resource_root()/'software/asena/upstream/asena_vln'
    assert (upstream/'prompt.py').is_file()
    files=[HERE/'rollout.py',HERE/'start.sh',OLD/'run.py',OLD/'prepare_asena.py',HEADING/'prepare_heading.py',
           ROOT/'scripts/evo_replay.py',HERE.parent/'paired.py']
    files+=[ROOT/'backbone/asenavln'/x for x in ('rsi.py','evaluation.py','vlnverse/adapter.py')]
    freeze(OUT,files,dict(expert=args.expert,matched=digest(MATCH),seed=100,budget=500,benchmark='opennav100',
           episodes=[r['eid'] for r in items],arms=list(ARMS),states=list(ANGLES),
           upstream={f.name:digest(f) for f in sorted(upstream.glob('*.py'))}))
    assert read(OUT/'launch.json')['protocol']['upstream']==read(OUT.parent/OLD.name/'launch.json')['protocol']['upstream']
    with engine.asena(args,[r['eid'] for r in items]) as (make,expert,update):
        import torch
        for r in items:
            e=r['eid']
            dest=OUT/'episodes'/('episode-'+e)
            with claim(dest) as ok:
                if not ok:continue
                data={}
                for st in ANGLES:
                    for arm in ARMS:
                        key=st+'_'+arm
                        path=dest/(key+'.json')
                        if not path.exists():
                            update('running',eid=e,arm=key)
                            save(path,trial(make(e),expert,r,st,arm))
                            torch.cuda.empty_cache()
                        v=read(path)
                        assert (v['episode_id'],v['scene'],v['arm'],v['yaw'])==(e,r['scene'],arm,st)
                        data[key]=v
                        before=data['aligned_original']
                        assert v['history']==before['history'] and v['point']['rng']==before['point']['rng']
                        assert v['xyz'][:r['h']+7]==before['xyz'][:r['h']+7]
                        assert v['point']==data[st+'_original']['point']
                        if arm!='original':assert v['frames']==data['aligned_history']['frames']
                save(dest/'scored.json',dict(eid=e,seed=100,pid=os.getpid(),utc=utc(),gpu=args.gpu,
                     success={k:v['success'] for k,v in data.items()}))
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
