"""Repeat the physical-state by context experiment on another set of routes."""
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
SPLIT='run_20261226_26_suffix'
INPUT=OUT.parent/SPLIT/'eval'
sys.path[:0]=[str(ROOT),str(HERE.parent)]
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import read,ACTIONS,observe
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_handoff.recovery import turn
ARMS=('original','prefix','repeat')
STATES=('off','heading','restored')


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


def rollout(world,expert,r,state,arm,command=None):
    start=time.monotonic()
    world.reset()
    assert r['original']==world.instruction
    if command is None:command=world.instruction
    assert command and world.instruction.endswith(command)
    t=r['t']
    seq=r['actions'] if state=='restored' else r['actions'][:t]+(spin(r) if state=='heading' else [])
    h=len(seq)
    assert t<=h<=r['h']<500
    ids=sample_before(t)
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    xyz=[pos()]
    memory={}
    for i,a in enumerate(seq):
        if i in ids:memory[i]=world.image()
        world.step(a)
        if i+1==t:intervention=time.monotonic()
        xyz.append(pos())
        assert not world.done
    point=fingerprint(world)
    assert xyz[-1]==point['xyz']
    if state=='restored':
        assert dict(observe(world,r),rng=point['rng'])==point
    else:
        assert max(math.dist(xyz[t],v) for v in xyz[t:])<1e-5
    if state=='heading':
        q=point['xyzw']
        a=r['rotation']
        assert min(math.dist(q,a),math.dist(q,[-v for v in a]))<.0001
    hashes=[hashlib.sha256(memory[i].tobytes()).hexdigest() for i in ids]
    handback=time.monotonic()
    n=None
    try:
        with expert.isolate():
            if arm=='original':
                n=expert.open(command,[],None)
            else:
                images=[memory[i] for i in ids] if arm=='prefix' else [world.image()]*8
                n=WithHistory(expert,command,h,list(zip(ids,images)))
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
        return dict(world.score(),command=command,label=arm,state=state,point=point,slots=ids,prefix_hashes=hashes,
                    h=h,prelude=seq,observed_hashes=([] if arm=='original' else hashes if arm=='prefix' else [point['rgb']]*8),
                    intervention_seconds=time.monotonic()-intervention,handback_seconds=time.monotonic()-handback,
                    initial=initial,xyz=xyz,actions=actions,elapsed=time.monotonic()-start)
    finally:
        if n is not None:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    src=INPUT/'prefixes.json'
    assert digest(src)==args.sha
    data=read(src)
    assert data and len(data)==len({r['eid'] for r in data})
    assert all(0<r['t']<r['h']==len(r['actions'])<500 and r['block']=='eval' for r in data)
    ids={r['eid'] for r in read(OUT.parent/'run_20261226_03_oracle'/'matched.json')}
    assert not ids&{r['eid'] for r in data}
    files=[HERE/'run.py',HERE/'start.sh',ROOT/'scripts/evo_replay.py',
           ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    files.extend([HERE.parent/SPLIT/'select_tasks.py',HERE.parent/SPLIT/'eval.csv'])
    for d in ['evo_continuation','evo_handoff']:files+=list((ROOT/'core'/d).glob('*.py'))
    freeze(OUT,files,dict(seed=100,budget=500,expert=args.expert,matched=args.sha,benchmark='r2r',arms=list(ARMS),states=list(STATES)))
    with resident(args,[r['eid'] for r in data],OUT,benchmark='r2r') as (make_world,expert,update):
        import torch
        for r in data:
            eid=r['eid']
            dest=OUT/'episodes'/('episode-'+eid)
            with claim(dest) as ok:
                if not ok:continue
                record={}
                alias={}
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
                        assert q['xyz'][:r['t']+1]==record['off_original']['xyz'][:r['t']+1]
                        assert q['point']==record[st+'_original']['point']
                        assert q['point']['rng']==record['off_original']['point']['rng']
                        assert q['prefix_hashes']==record['off_original']['prefix_hashes']
                row=dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),alias=alias,
                         success={k:v['success'] for k,v in record.items()})
                save(dest/'scored.json',row)
                print('SCORED',eid,flush=True)


if __name__=='__main__':main()
