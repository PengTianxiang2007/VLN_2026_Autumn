"""Paired post-correction navigation. World coordinates are recorded for offline analysis only."""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

from prepare import HERE, ROOT, OUT, read, FORMAT

sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter, freeze, digest, claim, resident, save, utc


def capture(world):
    from habitat_sim.utils.common import quat_to_coeffs
    st=world.env.sim.get_agent_state()
    return dict(xyz=st.position.tolist(), xyzw=quat_to_coeffs(st.rotation).tolist(),
                rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
                depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest())


def open_preview(expert, world, frame, text):
    with expert.isolate():
        session=expert.open(text,[],None)
        try:
            plan=session.propose(world.obs,frame)
        except BaseException:
            session.close()
            raise
    return session, plan


def rollout(world, expert, r, label):
    import numpy as np
    from PIL import Image
    start=time.perf_counter()
    world.reset()
    assert world.instruction==r['original']
    pos=lambda: world.env.sim.get_agent_state().position.tolist()
    xyz=[pos()]
    h,t=r['h'],r['t']
    session=plan=None
    mismatch=None
    try:
        if label=='stale':
            # Recreate the old generator, including the pending action at the alert.
            session=expert.open(r['original'],[],None)
        prior=list(r['earlier'])
        for i,a in enumerate(r['actions']):
            if label=='stale' and mismatch is None and i<=t:
                plan=session.propose(world.obs,i)
                while prior and prior[0]['at']==i:
                    session.close()
                    session,plan=open_preview(expert,world,i,prior.pop(0)['text'])
                expected = r['discarded'] if i==t else [FORMAT[a]]
                if plan['actions'][:len(expected)]!=expected or (i==t and len(plan['actions'])!=len(expected)):
                    mismatch=dict(frame=i,expected=expected,proposed=plan['actions'])
            world.step(a)
            xyz.append(pos())
            assert not world.done
        if mismatch:
            return {'ineligible':mismatch}
        point=capture(world)
        if label=='original':
            old=ROOT/r['source']/'rgb'/f'{h:04d}.png'
            assert digest(old)==r['recorded_rgb_sha256']
            with Image.open(old) as ref:
                diff=np.abs(np.asarray(ref.convert('RGB'),np.int16)-np.asarray(world.image(),np.int16))
            recorded=dict(mae=float(diff.mean()),max=int(diff.max()),exact=not bool(diff.any()))
        else:
            recorded=None
        if label!='stale':
            # Both fresh arms have identical language-template RNG and local sensor origin.
            point['rng']=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()
            session,plan=open_preview(expert,world,h,r[label])
        initial=plan['actions'][:]
        moves=[]
        while not world.done:
            a=FORMAT.index(plan['actions'][0])
            moves.append(a)
            world.step(a)
            xyz.append(pos())
            if not world.done:
                plan=session.propose(world.obs,h+len(moves))
        assert h+len(moves)<=500
        return dict(world.score(),label=label, point=point, recorded=recorded,
                    xyz=xyz, actions=moves, initial=initial, elapsed=time.perf_counter()-start)
    finally:
        if session is not None:
            session.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',required=True,type=int)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    data=read(OUT/'prefixes.json')
    assert len(data)==74 and digest(OUT/'prefixes.json')=='a0e73a1fd375edbae22a111a134945c49466e5a47f63837f4f9812a958f499cd'
    freeze(OUT,[HERE/'run.py',HERE/'prepare.py',HERE/'manifest.csv'],
           dict(prefixes=digest(OUT/'prefixes.json'),seed=100,budget=500,arms=['original','residual','stale']))
    with resident(args,[x['eid'] for x in data],OUT) as (world,expert,update):
        import torch
        for r in data:
            folder=OUT/r['src']/('episode-'+r['eid'])
            with claim(folder) as ok:
                if not ok: continue
                arms={}
                for label in ('original','residual','stale'):
                    target=folder/(label+'.json')
                    if not target.exists():
                        update('running',source=r['src'],episode=r['eid'],arm=label)
                        trial=rollout(world(r['eid']), expert, r, label)
                        save(target,trial)
                        torch.cuda.empty_cache()
                    arms[label]=read(target)
                o,b,s = arms.values()
                assert o['point']==b['point'] and o['xyz'][:r['h']+1]==b['xyz'][:r['h']+1]
                if 'ineligible' not in s:
                    assert s['point']=={k:v for k,v in o['point'].items() if k!='rng'}
                row=dict(eid=r['eid'], source=r['src'], gpu=args.gpu, pid=os.getpid(), utc=utc(),
                         success={k:v.get('success') for k,v in arms.items()},recorded=o['recorded'])
                save(folder/'scored.json',row)
                print('SCORED',json.dumps(row),flush=True)

if __name__=='__main__':
    main()
