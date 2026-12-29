"""Run the published handback API at two new, equal-cost camera angles."""
import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import asdict, replace
import hashlib
import math
import os
from pathlib import Path
import random
import sys
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PRIOR=BASE/'run_20261226_43_interface_eval'
sys.path[:0]=[str(ROOT),str(BASE),str(PRIOR)]
from allocate import dev, positions, application, TRAIN, INPUT, OUT as PREVIOUS
from evaluate_interface import verify
from paired import read,table
from core.evo_handback import DEFAULT, decide, load_state
from core.evo_handoff.stream import sample_before
from scripts.evo_workers import resident,freeze,claim,enter,digest,utc,save
from scripts.evo_replay import observe,ACTIONS
from scripts.evo_train_env import segment_only,drop_metrics

EXPECTED='68f60849694989ea411669bf5f31639d81e4c19f5422099de5726bd5a3fe58d1'
STATES=('deg30','deg60')
ARMS=dev.ARMS


def extra(sign,state):
    assert sign in (2,3)
    k={'deg30':4,'deg60':5}[state]
    return [sign]*k+[5-sign]*(6-k)


def movement(r,state):
    assert r['side']==dev.side(r['eid'],r['scene'])
    return r['actions'][r['t']:]+extra(r['side'],state)


def text(steps):
    return ''.join('SFLR'[a] for a in steps)


def selected(r,state,bank):
    correction=text(movement(r,state))
    d=decide(bank,frame=r['h']+6,cutoff=r['h'],correction=correction)
    item=application(r['eid'],state,*dev.sector(correction),dev.controller(bank))
    assert (d.sector,d.angle,d.arm)==(item['sector'],item['angle'],item['chosen'])
    return item


def sources():
    return (dev.names()+[HERE/name for name in ('interpolate.py','measure.py','start.sh','test_angles.py')]
            +[PRIOR/name for name in ('allocate.py','evaluate_interface.py','score_interface.py')]
            +[ROOT/'core/evo_handback.py',BASE/'geometry.py',TRAIN/'report_interface.py',INPUT/'eval.csv',
            PREVIOUS/'positions.json',dev.DIRECTION/'report.py',BASE/'run_20261226_04_crossed/report.py'])


def design():
    return dev.hash_json({str(f.relative_to(ROOT)):digest(f) for f in sources()})


def design_check():
    assert digest(PREVIOUS/'positions.json')==EXPECTED
    rows=positions()
    assert read(PREVIOUS/'positions.json')==rows
    cols=[selected(r,st,dev.empty()) for r in rows for st in STATES]
    assert len(cols)==126 and all(c['chosen']=='original' for c in cols)
    print('Preflight',len(rows),Counter((c['state'],c['sector']) for c in cols))
    print('design',design())


def sealed():
    rows,_=verify()
    assert digest(PREVIOUS/'positions.json')==EXPECTED
    bank=load_state()
    assert bank==read(dev.checkpoint(4)) and digest(DEFAULT)==digest(dev.checkpoint(4))
    assignments=[selected(r,st,bank) for r in rows for st in STATES]
    payload=dict(design=design(),checkpoint=digest(DEFAULT),positions=EXPECTED,
                 parent=digest(PREVIOUS/'choices.json'),assignments=assignments)
    return rows,bank,payload


def seal(expected):
    assert design()==expected
    _,_,p=sealed()
    OUT.mkdir(parents=True,exist_ok=True)
    dev.once(OUT/'choices.json',p)
    stamp=OUT/'published.json'
    code=digest(OUT/'choices.json')
    if not stamp.exists():save(stamp,dict(utc=utc(),sha=code))
    assert read(stamp)['sha']==code
    print('choices',code,Counter(q['chosen'] for q in p['assignments']))


def policy_for_arm(d,arm,h):
    assert arm in ARMS
    if arm==d.arm:return d
    return replace(d,arm='original' if arm=='original' else 'history',
                   slots=() if arm=='original' else tuple(sample_before(h)))


def fingerprint(im):
    return hashlib.sha256(im.tobytes()).hexdigest()


def episode(world,expert,bank,r,state,arm,choice):
    import numpy as np
    from habitat_sim.utils.common import quat_to_coeffs,quat_rotate_vector
    start=time.perf_counter()
    t,h=r['t'],r['h']
    m=h+6
    w=dev.Clock(world,t,h)
    w.reset()
    assert w.instruction==r['original'] and m-t<=64 and m<500
    slots=sample_before(h)
    images={}
    pose=lambda:w.env.sim.get_agent_state()
    xyz=lambda:pose().position.tolist()
    face=lambda:quat_rotate_vector(pose().rotation,np.array([0.,0.,-1.]))
    coords=[xyz()]
    for i,a in enumerate(r['actions']):
        if i in slots:images[i]=w.image()
        w.step(a)
        coords.append(xyz())
        assert not w.done
    before=observe(w,r)
    front=face()
    for a in extra(r['side'],state):
        w.step(a)
        coords.append(xyz())
        assert not w.done and math.dist(coords[h],coords[-1])<1e-5
    after=face()
    theta=math.radians(int(state[3:]))*(1 if r['side']==2 else -1)
    dot=float(front@after)
    cross=float(np.cross(front,after)[1])
    assert abs(dot-math.cos(theta))<1e-4 and abs(cross-math.sin(theta))<1e-4
    current=w.image()
    point=dict(xyz=xyz(),xyzw=quat_to_coeffs(pose().rotation).tolist(),cos=dot,sin=cross,
               rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest(),
               rgb=fingerprint(current),depth=fingerprint(w.obs['depth']))
    correction=text(w.taken[t:])
    d=decide(bank,frame=w.position,correction=correction,cutoff=h)
    assert w.position==m and (d.arm,d.sector,d.angle)==(choice['chosen'],choice['sector'],choice['angle'])
    resolved=policy_for_arm(d,arm,h)
    sent=[]
    def fetch(index):
        source=current if arm=='repeat' else images[index]
        sent.append((index,fingerprint(source)))
        return source
    with resolved.resume(expert,w.instruction,w.obs,fetch) as (session,proposal):
        first=proposal['actions'][:]
        while not w.done:
            w.step(ACTIONS.index(proposal['actions'][0]))
            coords.append(xyz())
            if not w.done:proposal=session.propose(w.obs,w.position)
        score=w.score()
    assert m<w.position<=500 and len(coords)==w.position+1
    assert w.taken[:m]==r['actions']+extra(r['side'],state)
    assert (score['episode_id'],score['scene'])==(r['eid'],r['scene'])
    return dict(score,seed=100,t=t,handback=m,moves=m-t,state=state,arm=arm,initial=first,
                actions=w.taken[m:],before=before,point=point,slots=slots,hashes=[fingerprint(images[i]) for i in slots],
                sent=sent,xyz=coords,elapsed=time.perf_counter()-start,since_takeover=w.seconds,
                before_turns=w.before_turns,through_turns=w.images.hexdigest(),correction=correction,
                decision=asdict(d))


def compare_record(v,ref,face,r,st,arm):
    assert (v['episode_id'],v['scene'],v['state'],v['arm'])==(r['eid'],r['scene'],st,arm)
    assert all(v[k]==ref[k] for k in ('slots','hashes','before','before_turns','moves','handback'))
    assert v['xyz'][:r['h']+7]==ref['xyz'][:r['h']+7]
    assert v['point']['rng']==ref['point']['rng']
    assert all(v[k]==face[k] for k in ('point','through_turns','correction','decision'))
    assert v['correction']==text(movement(r,st)) and v['handback']==r['h']+6
    prior=v['hashes'] if arm=='history' else [v['point']['rgb']]*8 if arm=='repeat' else []
    assert v['sent']==[[i,im] for i,im in zip(v['slots'],prior)]
    assert 0<v['since_takeover']<=v['elapsed'] and 0<len(v['actions'])<=500-v['handback']


def process(r,bank,index,folder,world,expert,progress,code,gpu):
    import torch
    results={}
    e=r['eid']
    for st in STATES:
        item=index[e,st]
        active=item['chosen']
        for arm in (active,*(a for a in ARMS if a!=active)):
            tag=st+'_'+arm
            p=folder/(tag+'.json')
            if not p.is_file():
                progress('running',eid=e,arm=tag)
                save(p,episode(world(e),expert,bank,r,st,arm,item))
                torch.cuda.empty_cache()
            results[tag]=read(p)
            compare_record(results[tag],next(iter(results.values())),results[st+'_'+active],r,st,arm)
    assert len(results)==6
    save(folder/'scored.json',dict(eid=e,seed=100,pid=os.getpid(),utc=utc(),gpu=gpu,
        order=list(results),choices=code,hashes={tag:digest(folder/(tag+'.json')) for tag in results}))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'interpolate.py',args)
    assert args.sha==digest(OUT/'choices.json')==read(OUT/'published.json')['sha']
    rows,bank,payload=sealed()
    assert read(OUT/'choices.json')==payload
    ids=[r['eid'] for r in rows]
    labels={(v['eid'],v['state']):v for v in payload['assignments']}
    files=sources()+[PREVIOUS/'choices.json',OUT/'choices.json',DEFAULT,DEFAULT.with_suffix('.source.json')]
    freeze(OUT,files,dict(benchmark='r2r',budget=500,seed=100,expert=args.expert,
                choices=args.sha,states=list(STATES),arms=list(ARMS),episodes=ids))
    with ExitStack() as stack:
        with segment_only():world,expert,progress=stack.enter_context(resident(args,ids,OUT,benchmark='r2r'))
        drop_metrics(expert)
        for r in rows:
            folder=OUT/'episodes'/('episode-'+r['eid'])
            with claim(folder) as ok:
                if not ok:continue
                if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Inspect failed runs')
                try:process(r,bank,labels,folder,world,expert,progress,args.sha,args.gpu)
                except Exception as exc:
                    save(folder/f'failure-{time.time_ns()}.json',dict(utc=utc(),error=repr(exc)[:600]))
                    raise
                print('SCORED',r['eid'],flush=True)


if __name__=='__main__':
    if sys.argv[1:]==['design']:design_check()
    elif sys.argv[1:2]==['seal'] and len(sys.argv)==3:seal(sys.argv[2])
    else:main()
