"""Reproduce original heading with the exact same RNG reset convention as the arrival-only trial."""
import argparse
import os
from contrast import ROOT,HERE,OUT,BASE,FACE,RERUN,START,ARC,read,digest,save,utc,folder
from scripts.evo_workers import enter,freeze,resident,claim
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_recovery import ACTIONS
from core.evo_continuation.reentry import letters
import hashlib
import random
import time


# As in 22 except the admissible suffix may now continue rotating.
def rollout(world,expert,r,k):
    from habitat_sim.utils.common import quat_to_coeffs
    start=time.perf_counter()
    world.reset()
    assert r['instruction']==world.instruction
    t=r['t']
    prefix=r['before']+r['correction']
    h=len(prefix)
    assert len(r['before'])==t and r['correction'].rstrip('LR')==r['arrival'] and r['arrival'][-1]=='F' and t<h<=min(t+52,499)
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
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'worker.py',args)
    assert args.sha==digest(OUT/'cases.json')
    rows=[q for q in read(OUT/'cases.json') if q['plans']]
    files=[HERE/n for n in ['contrast.py','worker.py','start.sh']]
    files.extend([FACE/'driver.py',FACE/'prefixes.py',BASE/'paired.py',RERUN/'allocate.py',
                  ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py'])
    for d in ('evo_handoff','evo_resume','evo_continuation'):files+=list((ROOT/'core'/d).glob('*.py'))
    previous=read(START/'eval/launch.json')
    for f in files:
        name=str(f.relative_to(ROOT))
        if name in previous['snapshot']:assert digest(f)==previous['snapshot'][name]
    freeze(OUT,files,dict(benchmark='r2r',expert=args.expert,seed=100,budget=500,manifest=args.sha))
    with resident(args,[r['eid'] for r in rows],OUT,benchmark='r2r') as (world,expert,progress):
        import torch
        for r in rows:
            e=r['eid']
            dst=OUT/'episodes'/('episode-'+e)
            with claim(dst) as ok:
                if not ok:continue
                result={}
                stamp=None
                for mode in r['plans']:
                    dest=dst/(mode+'.json')
                    if not dest.is_file():
                        progress('running',eid=e,arm=mode,block=r['block'])
                        save(dest,rollout(world(e),expert,r,mode))
                        torch.cuda.empty_cache()
                    v=read(dest)
                    if stamp is None:stamp=v['point']
                    assert v['point']==stamp and v['episode_id']==e
                    assert v['actions'][:v['handback']]==r['before']+r['correction']
                    result[mode]=v['success']
                assert stamp['rng']==read(folder(r['part'],e)/'B.json')['point']['rng']
                save(dst/'scored.json',dict(eid=e,seed=100,success=result,pid=os.getpid(),gpu=args.gpu,utc=utc()))
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
