"""Reproduce the cold steering prefix, then change only the communication at the last turn."""
import argparse
import hashlib
import math
import os
import time
from prepare_orient import HERE,ROOT,BASE,PAST,OUT,ARMS,read,digest,save,folder
from run import fingerprint
from core.evo_turnback.orient import intervene
from scripts.evo_workers import enter,resident,claim,freeze,utc
from scripts.evo_replay import ACTIONS
from core.evo_handoff.stream import WithHistory,sample_before

SHA='1a5450f00944f4950124466b51e38471ee245a624acee2e6fb8baf55fb2a5604'


def trial(world,expert,r,arm):
    start=time.monotonic()
    world.reset()
    assert world.instruction==r['instruction']
    t=r['t']
    ids=sample_before(t)
    memory={}
    for j,a in enumerate(r['before']):
        if j in ids:memory[j]=world.image()
        world.step(a)
        assert not world.done
    assert ids==r['slots'] and fingerprint(world)==r['initial']
    assert [hashlib.sha256(memory[i].tobytes()).hexdigest() for i in ids]==r['hashes']
    mark=time.monotonic()
    turns,end,calls=intervene(world,expert,t)
    orientation_seconds=time.monotonic()-mark
    # Outcome-free replay audit outside the policy.
    assert (turns,end)==(r['turn'],r['ending']),(r['eid'],turns,end,r['turn'],r['ending'])
    h=t+len(turns)
    point=fingerprint(world)
    assert math.dist(point['xyz'],r['xyz'][-1])<1e-5 and math.dist(point['xyz'],r['initial']['xyz'])<1e-5
    assert point['rng']==r['initial']['rng']
    n=None
    try:
        with expert.isolate():
            if arm=='original':n=expert.open(r['instruction'],[],None)
            else:
                images=[memory[i] for i in ids] if arm=='prefix' else [world.image()]*8
                n=WithHistory(expert,r['instruction'],h,list(zip(ids,images)))
            p=n.propose(world.obs,h)
            assert p['generated'] and p['frames']==([] if arm=='original' else ids)+[h]
        first=p['actions'][:]
        acts=[]
        while not world.done:
            a=ACTIONS.index(p['actions'][0])
            acts.append(a)
            world.step(a)
            if not world.done:p=n.propose(world.obs,h+len(acts))
        score=world.score()
        finish=time.monotonic()
        assert h+len(acts)<=500
        return dict(score,label=arm,point=point,h=h,initial=first,actions=acts,slots=ids,
                    prefix_hashes=r['hashes'],turn=turns,ending=end,calls=calls,
                    orientation_seconds=orientation_seconds,since_takeover=finish-mark,elapsed=finish-start)
    finally:
        if n is not None:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run_orient.py',args)
    assert digest(OUT/'cases.json')==SHA
    rows=[q for q in read(OUT/'cases.json') if q['reuse']=='new']
    assert len(rows)==len({s['eid'] for s in rows})==47
    files=[HERE/s for s in ('prepare_orient.py','run_orient.py','start.sh','directions.csv')]
    files+=[PAST/'run.py',ROOT/'scripts/evo_replay.py',ROOT/'core/evo_turnback/orient.py',
            ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ('evo_continuation','evo_handoff'):files+=list((ROOT/'core'/d).glob('*.py'))
    freeze(OUT,files,dict(seed=100,budget=500,expert=args.expert,benchmark='r2r',
         cases=SHA,max_turns=12,arms=list(ARMS)))
    with resident(args,[r['eid'] for r in rows],OUT,benchmark='r2r') as (make_world,expert,progress):
        import torch
        for r in rows:
            e=r['eid']
            dst=folder(OUT,e)
            with claim(dst) as ok:
                if not ok:continue
                trials={}
                for a in ('prefix','original','repeat'):
                    path=dst/(a+'.json')
                    if not path.exists():
                        progress('running',eid=e,arm=a)
                        save(path,trial(make_world(e),expert,r,a))
                        torch.cuda.empty_cache()
                    q=read(path)
                    trials[a]=q
                    assert q['point']==trials['prefix']['point'] and q['episode_id']==e
                save(dst/'scored.json',dict(eid=e,seed=100,pid=os.getpid(),gpu=args.gpu,utc=utc(),
                                             results={k:v['success'] for k,v in trials.items()}))
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
