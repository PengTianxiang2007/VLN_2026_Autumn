"""Two states before physical return, and identical prefix inputs at both states."""
import argparse
import hashlib
import math
import os
from pathlib import Path
import random
import sys
import time
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ORACLE=OUT.parent/'run_20261226_03_oracle'
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
SELECT='1993741c6a0a24678677e77007a071c819e0a6f3e275dc130e774ba7063f2f1e'
sys.path[:0]=[str(ROOT),str(HERE.parent)]
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import read,ACTIONS
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_handoff.recovery import turn
ARMS=('original','prefix','repeat')
STATES=('off','heading')


def spin(r):
    yaw=sum({1:0,2:-1,3:1}[a] for a in r['actions'][r['t']:])
    return [ACTIONS.index(a) for a in turn(yaw)]


def fingerprint(world):
    from habitat_sim.utils.common import quat_to_coeffs
    st=world.env.sim.get_agent_state()
    return dict(xyz=st.position.tolist(),xyzw=quat_to_coeffs(st.rotation).tolist(),
                goal_dist=float(world.env.get_metrics()['distance_to_goal']),
                rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
                depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest(),
                rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest())


def rollout(world,expert,r,state,arm):
    start=time.monotonic()
    world.reset()
    assert r['original']==world.instruction
    t=r['t']
    seq=r['actions'][:t]+(spin(r) if state=='heading' else [])
    h=len(seq)
    assert t<=h<=r['h']<500
    ids=sample_before(t)
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    xyz=[pos()]
    memory={}
    for i,a in enumerate(seq):
        if i in ids:memory[i]=world.image()
        world.step(a)
        xyz.append(pos())
        assert not world.done
    point=fingerprint(world)
    assert xyz[-1]==point['xyz']
    assert max(math.dist(xyz[t],v) for v in xyz[t:])<1e-5
    if state=='heading':
        q=point['xyzw']
        a=r['rotation']
        assert min(math.dist(q,a),math.dist(q,[-v for v in a]))<.0001
    hashes=[hashlib.sha256(memory[i].tobytes()).hexdigest() for i in ids]
    n=None
    try:
        with expert.isolate():
            if arm=='original':
                n=expert.open(world.instruction,[],None)
            else:
                images=[memory[i] for i in ids] if arm=='prefix' else [world.image()]*8
                n=WithHistory(expert,world.instruction,h,list(zip(ids,images)))
            plan=n.propose(world.obs,h)
            assert plan['generated'] and plan['frames']==([] if arm=='original' else ids)+[h]
        initial=plan['actions'][:]
        actions=[]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            actions.append(a)
            world.step(a)
            xyz.append(pos())
            if not world.done:plan=n.propose(world.obs,h+len(actions))
        assert 0<len(actions)<=500-h
        return dict(world.score(),label=arm,state=state,point=point,slots=ids,prefix_hashes=hashes,
                    h=h,prelude=seq,initial=initial,xyz=xyz,actions=actions,elapsed=time.monotonic()-start)
    finally:
        if n is not None:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    src=ORACLE/'matched.json'
    assert digest(src)==SELECT
    data=read(src)
    files=[HERE/'run.py',HERE/'start.sh',ROOT/'scripts/evo_replay.py',
           ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ['evo_continuation','evo_handoff']:files+=list((ROOT/'core'/d).glob('*.py'))
    freeze(OUT,files,dict(seed=100,budget=500,expert=args.expert,matched=SELECT,arms=list(ARMS),states=list(STATES)))
    with resident(args,[r['eid'] for r in data],OUT) as (make_world,expert,update):
        import torch
        for r in data:
            eid=r['eid']
            dest=OUT/'episodes'/('episode-'+eid)
            with claim(dest) as ok:
                if not ok:continue
                record={}
                alias={}
                ref=read(ORACLE/'episodes'/('episode-'+eid)/'original.json')
                for st in STATES:
                    for arm in ARMS:
                        key=st+'_'+arm
                        if st=='heading' and not spin(r):
                            alias[key]='off_'+arm
                            record[key]=record[alias[key]]
                            continue
                        path=dest/(key+'.json')
                        if not path.is_file():
                            update('running',episode=eid,arm=key)
                            save(path,rollout(make_world(eid),expert,r,st,arm))
                            torch.cuda.empty_cache()
                        q=read(path)
                        record[key]=q
                        assert (q['episode_id'],q['scene'],q['state'],q['label'])==(eid,r['scene'],st,arm)
                        assert q['xyz'][:r['t']+1]==ref['xyz'][:r['t']+1]
                        assert q['point']==record[st+'_original']['point']
                        assert q['point']['rng']==ref['point']['rng']
                        assert q['prefix_hashes']==record['off_original']['prefix_hashes']
                row=dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),alias=alias,
                         success={k:v['success'] for k,v in record.items()})
                save(dest/'scored.json',row)
                print('SCORED',eid,flush=True)


if __name__=='__main__':main()
