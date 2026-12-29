"""Compare the native eight-view interface under explicit content and order interventions."""
import argparse
import hashlib
import json
import os
import random
import time

from donors import HERE,ROOT,OUT,BASE,ORACLE,sample_before
from core.evo_handoff.stream import WithHistory
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import read,observe,ACTIONS

ARMS=('repeat','reverse','foreign')
ORACLE_SHA='1993741c6a0a24678677e77007a071c819e0a6f3e275dc130e774ba7063f2f1e'
DONOR_SHA='221c25a66fb586b5acbd5cee88b2246a5baeedf3ad4f1c88e546806cdadfe36d'


def trial(world,expert,r,arm,donor):
    from PIL import Image
    started=time.perf_counter()
    world.reset()
    assert r['original']==world.instruction
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    positions=[pos()]
    h=r['h']
    slots=sample_before(h)
    images=[]
    for t,a in enumerate(r['actions']):
        if arm=='reverse' and t in slots:images.append(world.image())
        world.step(a)
        positions.append(pos())
        assert not world.done
    state=observe(world,r)
    if arm=='reverse':
        images.reverse()
        src=list(reversed(slots))
        owner=r['eid']
    elif arm=='repeat':
        images=[world.image()]*8
        src=[h]*8
        owner=r['eid']
    else:
        assert arm=='foreign' and donor['scene']!=r['scene']
        owner=donor['eid']
        src=donor['ids']
        for frame,check in zip(src,donor['sha256']):
            path=BASE/('episode-'+owner)/'rgb'/f'{frame:04d}.png'
            assert digest(path)==check
            with Image.open(path) as frame_rgb:images.append(frame_rgb.convert('RGB'))
    assert len(src)==len(images)==8
    hashes=[hashlib.sha256(im.tobytes()).hexdigest() for im in images]
    if arm=='repeat':assert hashes==[state['rgb']]*8
    state['rng']=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()
    # slots are the nominal ordered inputs. owner / src describe the actual manipulated pictures.
    agent=None
    try:
        with expert.isolate():
            agent=WithHistory(expert,r['original'],h,list(zip(slots,images)))
            plan=agent.propose(world.obs,h)
        assert plan['frames']==slots+[h]
        initial=plan['actions'][:]
        actions=[]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            world.step(a)
            positions.append(pos())
            actions.append(a)
            if not world.done:plan=agent.propose(world.obs,h+len(actions))
        assert 0<len(actions)<=500-h
        return dict(world.score(),label=arm,point=state,slots=slots,source=src,owner=owner,frame_hashes=hashes,
                    xyz=positions,initial=initial,actions=actions,elapsed=time.perf_counter()-started)
    finally:
        if agent is not None:agent.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    assert digest(ORACLE/'matched.json')==ORACLE_SHA and digest(HERE/'donors.json')==DONOR_SHA
    data=read(ORACLE/'matched.json')
    donors=read(HERE/'donors.json')
    files=[HERE/'run.py',HERE/'donors.py',HERE/'donors.json',ROOT/'scripts/evo_replay.py',
           ROOT/'core/evo_handoff/stream.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    freeze(OUT,files,dict(seed=100,budget=500,expert=args.expert,arms=list(ARMS),donors=DONOR_SHA,
                          source=ORACLE_SHA,exploratory=[v['eid'] for v in data[:31]]))
    with resident(args,[r['eid'] for r in data],OUT) as (world,expert,update):
        import torch
        for r in data:
            eid=r['eid']
            dest=OUT/'episodes'/('episode-'+eid)
            with claim(dest) as ok:
                if not ok:continue
                trials={}
                for arm in ARMS:
                    path=dest/(arm+'.json')
                    if not path.is_file():
                        update('running',episode=eid,arm=arm)
                        save(path,trial(world(eid),expert,r,arm,donors[eid]))
                        torch.cuda.empty_cache()
                    v=read(path)
                    trials[arm]=v
                    assert (v['episode_id'],v['scene'],v['label'])==(eid,r['scene'],arm)
                    assert trials['repeat']['point']==v['point']
                    assert trials['repeat']['xyz'][:r['h']+1]==v['xyz'][:r['h']+1]
                row=dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),
                         success={k:v['success'] for k,v in trials.items()})
                save(dest/'scored.json',row)
                print('SCORED',json.dumps(row),flush=True)


if __name__=='__main__':main()
