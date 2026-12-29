"""Physical replays for angular handoffs without an exact existing match."""
import argparse
import hashlib
import math
import random
import os
import time
from allocate import HERE,ROOT,BASE,FIT,OLD,FACE,OUT,read,digest,save,utc,policy,sample_before
from core.evo_handoff.stream import WithHistory
from scripts.evo_workers import claim,resident,enter,freeze
from scripts.evo_replay import ACTIONS


def run(world,expert,r,key):
    start=time.monotonic()
    world.reset()
    assert r['original']==world.instruction
    t=r['t']
    length=int(key.split('_')[1])
    back=r['rewind'][:length]
    assert 'F' in back and length<=52 and set(r['rewind'][length:])<=set('LR')
    cmd=r['before']+back
    h=len(cmd)
    assert 0<r['b']<t<h<500
    ids=sample_before(r['b'])
    memory=[]
    prefix=hashlib.sha256()
    prefix.update(bytes([255]))
    prefix.update(world.image().tobytes())
    for j,a in enumerate(cmd):
        if j==t:
            assert prefix.hexdigest()==r['fingerprint']
            mark=time.monotonic()
        memory.extend([(j,world.image()) for _ in range(ids.count(j))])
        code='SFLR'.index(a)
        world.step(code)
        assert not world.done
        prefix.update(bytes([code]))
        prefix.update(world.image().tobytes())
    assert [x for x,_ in memory]==ids
    pos=world.env.sim.get_agent_state().position.tolist()
    stamp=dict(xyz=pos,rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest(),prefix=prefix.hexdigest(),rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
          depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest())
    n=None
    try:
        with expert.isolate():
            n=WithHistory(expert,r['original'],h,memory)
            p=n.propose(world.obs,h)
        assert p['generated'] and p['frames']==ids+[h]
        first=p['actions'][:]
        acts=list(cmd)
        while not world.done:
            a=ACTIONS.index(p['actions'][0])
            world.step(a)
            acts.append('SFLR'[a])
            if not world.done:p=n.propose(world.obs,len(acts))
        score=world.score()
        end=time.monotonic()
        assert h<len(acts)<=500 and 'S' not in acts[:-1]
        return dict(score,actions=''.join(acts),initial=first,moves=length,handback=h,slots=ids,
                    elapsed=end-mark,total_seconds=end-start,point=stamp)
    finally:
        if n is not None:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'worker.py',args)
    assert digest(OUT/'jobs.json')==args.sha==read(OUT/'jobs.stamp')['sha']
    jobs=read(OUT/'jobs.json')
    assert jobs and len(jobs)==len({s['eid'] for s in jobs})
    files=[HERE/f for f in ['allocate.py','worker.py','start.sh']]
    files+=[FIT/'online.py',OLD/'run.py',BASE/'paired.py',ROOT/'scripts/evo_replay.py',
          ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ('evo_handoff','evo_resume','evo_continuation'):files+=list((ROOT/'core'/d).glob('*.py'))
    files+=[ROOT/'core/evo_turnback'/d for d in ('revisit.py','controller.py','arc.py')]
    freeze(OUT,files,dict(angles=policy(),manifest=args.sha,decisions=digest(OUT/'decisions.json'),
        sources=digest(OUT/'sources.json'),seed=100,budget=500,expert=args.expert,benchmark='r2r'))
    with resident(args,[v['eid'] for v in jobs],OUT,benchmark='r2r') as (world,expert,progress):
        import torch
        for r in jobs:
            e=r['eid']
            folder=OUT/'episodes'/('episode-'+e)
            with claim(folder) as ok:
                if not ok:continue
                summary={}
                loc=None
                for name in r['targets']:
                    dest=folder/(name+'.json')
                    if not dest.exists():
                        progress('running',block=r['block'],eid=e,arm=name)
                        save(dest,run(world(e),expert,r,name))
                        torch.cuda.empty_cache()
                    v=read(dest)
                    assert v['episode_id']==e and v['actions'].startswith(r['before']+r['rewind'][:v['moves']])
                    if loc is None:loc=v['point']['xyz']
                    assert math.dist(loc,v['point']['xyz'])<1e-5
                    summary[name]=v['success']
                save(folder/'scored.json',dict(eid=e,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),success=summary))
                print('SCORED',r['block'],e,flush=True)


if __name__=='__main__':main()
