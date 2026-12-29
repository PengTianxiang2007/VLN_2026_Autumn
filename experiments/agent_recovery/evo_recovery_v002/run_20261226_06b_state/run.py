"""Fixed, on-route reentry. Isolate pending queue, native state, and historical visual input."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ORACLE=OUT.parent/'run_20261226_03_oracle'
sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import read,observe,ACTIONS
from core.evo_handoff.stream import sample_before,Pausable,WithHistory

SHA='1993741c6a0a24678677e77007a071c819e0a6f3e275dc130e774ba7063f2f1e'
ARMS=('flush','history','prefix','history_crop')


def rollout(world,expert,r,arm):
    clock=time.monotonic()
    world.reset()
    assert r['original']==world.instruction
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    xyz=[pos()]
    t,h=r['t'],r['h']
    ids=sample_before(t if arm=='prefix' else h) if arm!='flush' else []
    memory={}
    n=None
    try:
        if arm=='flush':n=Pausable(expert,r['original'])
        for i,a in enumerate(r['actions']):
            if arm=='flush' and i<=t:
                pending=n.propose(world.obs,i)['actions']
                if ((i<t and ACTIONS.index(pending[0])!=a) or (i==t and pending!=r['discarded'])):
                    return dict(ineligible=dict(frame=i,proposal=pending))
                if i==t:n.discard()
            if i in ids:memory[i]=world.image()
            world.step(a)
            xyz.append(pos())
            assert not world.done
        point=observe(world,r)
        if arm=='flush':
            plan=n.propose(world.obs,h)
            assert plan['generated'] and plan['frames'][-1]==h
        else:
            point['rng']=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()
            with expert.isolate():
                text=r['residual'] if arm=='history_crop' else r['original']
                n=WithHistory(expert,text,h,[(i,memory[i]) for i in ids])
                plan=n.propose(world.obs,h)
                assert plan['generated'] and plan['frames']==ids+[h]
        first=plan['actions'][:]
        frames=plan['frames'][:]
        acts=[]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            world.step(a)
            acts.append(a)
            xyz.append(pos())
            if not world.done:
                plan=n.propose(world.obs,h+len(acts))
        assert 0<len(acts)<=500-h
        return dict(world.score(),label=arm,point=point,xyz=xyz,initial=first,actions=acts,frames=frames,
                    boundary_trim=getattr(n,"boundary_trim",0),elapsed=time.monotonic()-clock)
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
    assert digest(src)==SHA
    data=read(src)
    files=[HERE/'run.py',ROOT/'scripts/evo_replay.py',ROOT/'core/evo_handoff/stream.py',
           ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    freeze(OUT,files,dict(seed=100,budget=500,expert=args.expert,oracle=SHA,arms=list(ARMS)))
    with resident(args,[r['eid'] for r in data],OUT) as (world,expert,update):
        import torch
        for r in data:
            eid=r['eid']
            dest=OUT/'episodes'/('episode-'+eid)
            with claim(dest) as ok:
                if not ok:continue
                record={}
                alias={}
                for arm in ARMS:
                    if arm=='history_crop' and not r['cut']:
                        record[arm]=record['history']
                        alias[arm]='history'
                        continue
                    target=dest/(arm+'.json')
                    if not target.is_file():
                        update('running',episode=eid,arm=arm)
                        save(target,rollout(world(eid),expert,r,arm))
                        torch.cuda.empty_cache()
                    v=read(target)
                    record[arm]=v
                    if 'ineligible' in v:assert arm=='flush'
                    else:assert (v['episode_id'],v['scene'],v['label'])==(eid,r['scene'],arm)
                base=record['history']
                for arm,v in record.items():
                    if 'ineligible' in v:continue
                    assert v['point']=={k:x for k,x in base['point'].items() if k!='rng' or arm!='flush'}
                    assert v['xyz'][:r['h']+1]==base['xyz'][:r['h']+1]
                row=dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),alias=alias,
                         success={k:v.get('success') for k,v in record.items()})
                save(dest/'scored.json',row)
                print('SCORED',json.dumps(row),flush=True)


if __name__=='__main__':main()
