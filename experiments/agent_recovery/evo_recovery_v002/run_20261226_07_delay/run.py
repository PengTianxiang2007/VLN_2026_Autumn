"""Counterfactual expert clocks on one fixed, fully executed path."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time
from prepare_delay import HERE,ROOT,OUT,NAMES

sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import read,observe
from core.evo_handoff.stream import Pausable

SHA='f8591faa582e24a9d8cb9fb4ad81073d0f960aa36a561db830e08728a8f44cbe'
ARMS=('reset','early_fresh','late_fresh','early_keep','late_keep')


def run(world,expert,r,arm):
    start=time.monotonic()
    world.reset()
    assert world.instruction==r['original']
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    xyz=[pos()]
    h=r['h']
    pause,_,action=arm.partition('_')
    gate=r.get(pause,-1)
    n=None
    try:
        if arm!='reset':n=Pausable(expert,r['original'])
        for i,a in enumerate(r['actions']):
            if i<=gate:
                plan=n.propose(world.obs,i)
                pred=plan['actions']
                if (i<gate and NAMES.index(pred[0])!=a) or (i==gate and pred!=r['discarded'][pause]):
                    return dict(ineligible=dict(frame=i,proposal=pred))
            world.step(a)
            xyz.append(pos())
            assert not world.done
        state=observe(world,r)
        random.seed(100)
        state['rng']=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()
        if action=='fresh':
            n.discard()
            plan=n.propose(world.obs,h)
            assert plan['generated'] and plan['frames'][-1]==h
        elif arm=='reset':
            n=expert.open(r['original'],[],None)
            plan=n.propose(world.obs,h)
        else:
            assert action=='keep' and plan['actions']==r['discarded'][pause]
        first=plan['actions'][:]
        frames=plan['frames'][:]
        acts=[]
        while not world.done:
            a=NAMES.index(plan['actions'][0])
            world.step(a)
            acts.append(a)
            xyz.append(pos())
            if not world.done:plan=n.propose(world.obs,h+len(acts))
        assert 0<len(acts)<=500-h
        return dict(world.score(),label=arm,point=state,xyz=xyz,initial=first,actions=acts,frames=frames,
                    boundary_trim=getattr(n,'boundary_trim',0),elapsed=time.monotonic()-start)
    finally:
        if n is not None:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    assert digest(OUT/'delayed.json')==SHA
    tasks=read(OUT/'delayed.json')
    files=[HERE/'run.py',HERE/'prepare_delay.py',HERE/'manifest.csv',HERE.parent/'paired.py',
           HERE.parent/'geometry.py',ROOT/'scripts/evo_replay.py',ROOT/'core/evo_handoff/stream.py',
           ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    freeze(OUT,files,dict(seed=100,budget=500,expert=args.expert,delay=16,matched=SHA,arms=list(ARMS)))
    with resident(args,[r['eid'] for r in tasks],OUT) as (world,expert,update):
        import torch
        for r in tasks:
            eid=r['eid']
            dest=OUT/'episodes'/('episode-'+eid)
            with claim(dest) as ok:
                if not ok:continue
                trials={}
                for arm in ARMS:
                    dst=dest/(arm+'.json')
                    if not dst.is_file():
                        update('running',episode=eid,arm=arm)
                        save(dst,run(world(eid),expert,r,arm))
                        torch.cuda.empty_cache()
                    v=read(dst)
                    trials[arm]=v
                    if 'ineligible' in v:
                        assert arm!='reset'
                        continue
                    assert (v['episode_id'],v['scene'],v['label'])==(eid,r['scene'],arm)
                    assert v['point']==trials['reset']['point']
                    assert v['xyz'][:r['h']+1]==trials['reset']['xyz'][:r['h']+1]
                row=dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),
                         success={k:v.get('success') for k,v in trials.items()})
                save(dest/'scored.json',row)
                print('SCORED',json.dumps(row),flush=True)


if __name__=='__main__':main()
