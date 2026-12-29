"""Physically retrace the same displacement but keep the final approach view. No policy labels."""
import argparse
import hashlib
import os
import random
import time
from prefixes import HERE,OUT,PRIOR,ROOT,read,digest,save
from scripts.evo_workers import enter,resident,claim,freeze,utc
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_recovery import ACTIONS
from core.evo_continuation.reentry import letters

ARM=('B','V')


def rollout(world,expert,r,k):
    from habitat_sim.utils.common import quat_to_coeffs
    start=time.perf_counter()
    world.reset()
    assert r['instruction']==world.instruction
    t=r['t']
    prefix=r['before']+r['correction']
    h=len(prefix)
    assert len(r['before'])==t and prefix[-1]=='F' and t<h<=min(t+52,499)
    memory=sample_before(r['b'])
    slots=[]
    audit=hashlib.sha256()
    audit.update(bytes([255]))
    audit.update(world.image().tobytes())
    for i,move in enumerate(prefix):
        if i==t:
            assert audit.hexdigest()==r['fingerprint']
            begin=time.perf_counter()
        slots.extend([(i,world.image()) for _ in range(memory.count(i))])
        a='SFLR'.index(move)
        assert a>0
        world.step(a)
        audit.update(bytes([a]))
        audit.update(world.image().tobytes())
        assert not world.done
    assert [i for i,frame in slots]==memory
    body=world.env.sim.get_agent_state()
    point=dict(prefix=audit.hexdigest(),xyz=body.position.tolist(),rotation=quat_to_coeffs(body.rotation).tolist(),
               rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
               depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest(),
               rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest())
    n=None
    try:
        with expert.isolate():
            n=WithHistory(expert,r['instruction'],h,slots) if k=='V' else expert.open(r['instruction'],[],None)
            plan=n.propose(world.obs,h)
            assert plan['generated'] and plan['frames']==(memory if k=='V' else [])+[h]
        initial=plan['actions'][:]
        actions=[]
        while not world.done:
            a=plan['actions'][0]
            actions.append(a)
            world.step(ACTIONS.index(a))
            if not world.done:plan=n.propose(world.obs,h+len(actions))
        score=world.score()
        end=time.perf_counter()
        assert 0<len(actions)<=500-h
        return dict(score,label=k,point=point,initial=initial,slots=memory if k=='V' else [],
                    actions=prefix+letters(actions),handback=h,moves=h-t,
                    elapsed=end-begin,total_seconds=end-start)
    finally:
        if n is not None:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.add_argument('--part',choices=['dev','eval'],required=True)
    p.add_argument('--sha',required=True)
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'driver.py',args)
    dest=OUT/args.part
    manifest=dest/'prefixes.json'
    assert digest(manifest)==args.sha
    data=read(manifest)
    assert len(data)==len(set(r['eid'] for r in data))>0
    sources=[HERE/q for q in ['driver.py','prefixes.py','prepare.py','start.sh','report_facing.py']]
    sources+=[PRIOR/'partition.csv',PRIOR/'run.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ['evo_handoff','evo_resume','evo_continuation']:sources+=list((ROOT/'core'/d).glob('*.py'))
    sources+=[HERE.parent/'run_20261226_21_relapse/relapse.py',HERE.parent/'run_20261226_03_oracle/prepare.py',HERE.parent/'geometry.py',HERE.parent/'paired.py']
    freeze(dest,sources,dict(seed=100,budget=500,expert=args.expert,manifest=args.sha,arms=list(ARM),benchmark='r2r'))
    with resident(args,[r['eid'] for r in data],dest,benchmark='r2r') as (make_world,expert,update):
        import torch
        for r in data:
            eid=r['eid']
            folder=dest/'episodes'/('episode-'+eid)
            with claim(folder) as ok:
                if not ok:continue
                results={}
                for k in ARM:
                    target=folder/(k+'.json')
                    if not target.is_file():
                        update('running',block=r['block'],eid=eid,arm=k)
                        save(target,rollout(make_world(eid),expert,r,k))
                        torch.cuda.empty_cache()
                    q=read(target)
                    assert q['episode_id']==eid and q['label']==k and q['actions'].startswith(r['before']+r['correction'])
                    results[k]=q
                    assert q['point']==results['B']['point']
                save(folder/'scored.json',dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),
                    success={a:v['success'] for a,v in results.items()}))
                print('SCORED',r['block'],eid,flush=True)

if __name__=='__main__':main()
