"""Matched physical replays for the privileged diagnostic, deliberately separate from runtime."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import time

from scripts.evo_workers import enter, freeze, digest, claim, resident, save, utc

ACTIONS=('stop','forward','left','right')


def read(path):
    return json.loads(path.read_bytes())


def observe(world, r):
    from habitat_sim.utils.common import quat_to_coeffs
    st=world.env.sim.get_agent_state()
    xyz=st.position.tolist()
    rot=quat_to_coeffs(st.rotation).tolist()
    # q and -q represent the same rotation.
    dev=min(math.dist(rot,r['rotation']),math.dist(rot,[-v for v in r['rotation']]))
    assert math.dist(xyz,r['xyz'])<.002 and dev<.0001, (xyz,r['xyz'],dev)
    goal_dist=float(world.env.get_metrics()['distance_to_goal'])
    assert abs(goal_dist-r['goal_dist'])<.01, (goal_dist,r['goal_dist'])
    return dict(xyz=xyz,xyzw=rot,goal_dist=goal_dist,
                rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
                depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest())


def run_arm(world, expert, r, arm):
    start=time.perf_counter()
    world.reset()
    assert world.instruction==r['original']
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    h,t=r['h'],r['t']
    xyz=[pos()]
    session=None
    assert h==len(r['actions']) and 0<=t<h<500
    try:
        if arm=='stale':
            session=expert.open(r['original'],[],None)
        for i,a in enumerate(r['actions']):
            if arm=='stale' and i<=t:
                plan=session.propose(world.obs,i)
                got=plan['actions']
                if (i<t and ACTIONS.index(got[0])!=a) or (i==t and got!=r['discarded']):
                    expected=[ACTIONS[a]] if i<t else r['discarded']
                    return dict(ineligible=dict(frame=i,expected=expected,proposed=got))
            assert 1<=a<=3
            world.step(a)
            xyz.append(pos())
            assert not world.done
        state=observe(world,r)
        if arm!='stale':
            state['rng']=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()
            # Fresh generator and relative origin. The language span is the only arm difference.
            with expert.isolate():
                session=expert.open(r[arm],[],None)
                plan=session.propose(world.obs,h)
        initial=plan['actions'][:]
        actions=[]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            actions.append(a)
            world.step(a)
            xyz.append(pos())
            if not world.done:
                plan=session.propose(world.obs,h+len(actions))
        assert h+len(actions)<=500
        return dict(world.score(),label=arm,point=state,xyz=xyz,initial=initial,actions=actions,
                    elapsed=time.perf_counter()-start)
    finally:
        if session is not None:
            session.close()


def evaluate(here,out,sources,expected,count,arms,expert_name='streamvln',benchmark='opennav100'):
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',required=True,type=int)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert=expert_name)
    args=p.parse_args()
    enter(here/'run.py',args)
    assert digest(out/'matched.json')==expected
    data=read(out/'matched.json')
    assert len(data)==count==len(set(r['eid'] for r in data)) and arms[0]=='original'
    freeze(out,[Path(__file__).resolve()]+[here/s for s in sources],
           dict(seed=100,budget=500,matched=expected,arms=list(arms),expert=expert_name,benchmark=benchmark))
    with resident(args,[r['eid'] for r in data],out,benchmark=benchmark) as (make_world,expert,update):
        import torch
        for r in data:
            eid=r['eid']
            folder=out/'episodes'/('episode-'+eid)
            with claim(folder) as ok:
                if not ok: continue
                trials={}
                unique={}
                alias={}
                for arm in arms:
                    if arm!='stale' and r[arm] in unique:
                        alias[arm]=unique[r[arm]]
                        trials[arm]=trials[alias[arm]]
                        continue
                    if arm!='stale':unique[r[arm]]=arm
                    path=folder/(arm+'.json')
                    if not path.exists():
                        update('running',episode=eid,arm=arm)
                        trial=run_arm(make_world(eid),expert,r,arm)
                        save(path,trial)
                        torch.cuda.empty_cache()
                    v=read(path)
                    trials[arm]=v
                    if 'ineligible' in v:
                        assert arm=='stale'
                        continue
                    assert (v['episode_id'],v['scene'],v['label'])==(eid,r['scene'],arm)
                    o=trials['original']
                    assert v['xyz'][:r['h']+1]==o['xyz'][:r['h']+1]
                    assert v['point']=={k:x for k,x in o['point'].items() if arm!='stale' or k!='rng'}
                row=dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),alias=alias,
                         success={a:v.get('success') for a,v in trials.items()})
                save(folder/'scored.json',row)
                print('SCORED',json.dumps(row),flush=True)
