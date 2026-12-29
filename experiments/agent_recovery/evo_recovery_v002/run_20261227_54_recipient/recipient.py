"""Transfer one sealed handoff to ASENA with its original sensors and native memory."""
from contextlib import contextmanager
import argparse
import hashlib
import importlib.util
import math
import os
from pathlib import Path
import random
import sys
from types import SimpleNamespace
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
INTERVAL=BASE/'run_20261227_53_intermediate'
ASENA=BASE/'run_20261226_09_asena'
sys.path.insert(0,str(INTERVAL))
import interpolate as mid
from interpolate import dev,read,digest,save,text,utc,enter,claim,freeze,ARMS
from scripts.evo_workers import reserve,cohort,Experts,World
from core.paths import resource_root
from core.evo_handback import decide
sys.path.insert(0,str(ASENA))
spec=importlib.util.spec_from_file_location('asena09',ASENA/'run.py')
engine=importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)
STATES=(*dev.YAW,*mid.STATES)
ANGLE=dict(aligned=0,side=90,deg30=30,deg60=60)


def suffix(r,st):
    assert st in STATES
    if st in dev.YAW:return dev.extra(r,st)
    return mid.extra(r['side'],st)


def executed(r,st):
    return text(r['actions'][r['t']:]+suffix(r,st))


def files():
    return mid.sources()+[ASENA/'run.py',ASENA/'prepare_asena.py',INTERVAL/'interpolate.py',
       ROOT/'scripts/evo_workers.py',ROOT/'core/evo_recovery/experts.py',ROOT/'core/evo_recovery/habitat.py',
       ROOT/'backbone/streamvln/config/vln_r2r.yaml']+[ROOT/'backbone/asenavln'/v for v in
       ('rsi.py','evaluation.py','vlnverse/adapter.py')]+[HERE/v for v in
       ('recipient.py','start.sh','measure_transfer.py','test_recipient.py')]


def design():
    return dev.hash_json({str(f.relative_to(ROOT)):digest(f) for f in files()})


def preview():
    assert digest(mid.PREVIOUS/'positions.json')==mid.EXPECTED
    rows=mid.positions()
    assert rows==read(mid.PREVIOUS/'positions.json')
    assert len(STATES)==4 and len(set(ANGLE.values()))==4
    for r in rows:
        for st in STATES:
            moves=executed(r,st)
            assert 0<len(moves)==r['h']-r['t']+6<=64 and r['h']+6<500
            assert r['h']>=7 and dev.sector(moves)==dev.sector(text(r['actions'][r['t']:])+text(suffix(r,st)))
    print('native',len(rows),'handoffs',len(rows)*len(STATES)*len(ARMS),'design',design())


def payload():
    rows,bank,seal=mid.sealed()
    assert read(mid.OUT/'choices.json')==seal
    earlier=read(mid.PREVIOUS/'choices.json')
    labels=earlier['committed']+seal['assignments']
    assert len(labels)==len(set((x['eid'],x['state']) for x in labels))==252
    pose={r['eid']:r for r in rows}
    for v in labels:
        r=pose[v['eid']]
        d=decide(bank,frame=r['h']+6,cutoff=r['h'],correction=executed(r,v['state']))
        assert (d.angle,d.sector,d.arm)==(v['angle'],v['sector'],v['chosen'])
    info=dict(positions=mid.EXPECTED,policy=seal['checkpoint'],design=design(),
           original=digest(mid.PREVIOUS/'choices.json'),intermediate=digest(mid.OUT/'choices.json'),labels=labels)
    return rows,bank,info


def publish(expected):
    assert expected==design()
    rows,_,info=payload()
    OUT.mkdir(exist_ok=True,parents=True)
    dev.once(OUT/'choices.json',info)
    sha=digest(OUT/'choices.json')
    if not (OUT/'published.json').is_file():save(OUT/'published.json',dict(utc=utc(),choices=sha))
    assert read(OUT/'published.json')['choices']==sha
    print(len(rows),len(info['labels']),'choices',sha)


@contextmanager
def resident(args,ids):
    """The 09 adapter on the full R2R validation source, restricted to the fixed IDs."""
    cfg=SimpleNamespace(benchmark='r2r',expert=args.expert,ids=ids,seed=100,budget=500)
    status=OUT/f'worker-{args.gpu}-{os.getpid()}.json'
    info=dict(gpu=args.gpu,pid=os.getpid(),started=utc(),expert=args.expert)
    def progress(phase,**d):save(status,dict(info,utc=utc(),phase=phase,**d))
    with reserve(args.gpu,18000):
        progress('loading')
        try:
            import habitat
            import torch
            cfg,dataset=cohort(cfg)
            data={str(e.episode_id):e for e in dataset.episodes}
            assert set(data)==set(ids)
            expert=Experts(args.expert,100)
            model=expert.policy.model.model
            model.requires_grad_(False)
            devices={str(p.device) for p in model.parameters()}
            params=sum(p.numel() for p in model.parameters())
            assert devices=={'cuda:0'} and not model.training and params==4441253888
            info.update(parameters=params,uuid=os.environ['CUDA_VISIBLE_DEVICES'],devices=sorted(devices))
            with habitat.Env(config=cfg,dataset=dataset) as env:
                expert.env=env
                yield lambda e:World(env,data[e],100),expert,progress
        except BaseException as e:
            progress('interrupted',error=repr(e)[:450])
            raise
        else:progress('completed',peak_mib=round(torch.cuda.max_memory_allocated()/2**20))


def continue_task(w,expert,r,history=None,arm='original'):
    begin=w.position
    session=expert.open(w.instruction,[],None)
    record=None
    try:
        if arm!='original':
            assert len(history)==r['h']==begin-6
            session.ids=list(range(r['h']))
            session.agent.frames=history[:]
            record=engine.InputViews(session.agent.model,r['h'],arm)
            session.agent.model=record
        p=session.propose(w.obs,begin)
        initial=p['actions'][:]
        frames=p['frames'][:]
        if record:
            assert len(frames)==8 and record.trace[0]['slots'][:-1]+[begin]==frames
        else:assert frames==[begin]
        while not w.done:
            w.step(engine.ACTIONS.index(p['actions'][0]))
            if not w.done:p=session.propose(w.obs,w.position)
        q=w.score()
        assert begin<w.position<=500 and (q['episode_id'],q['scene'])==(r['eid'],r['scene'])
        return dict(q,seed=100,actions=w.taken[begin:],initial=initial,frames=frames,
                    inputs=record.trace if record else [],handback=begin)
    finally:session.close()


def run(world,expert,r,bank,st=None,arm='original',picked=None):
    import numpy as np
    from habitat_sim.utils.common import quat_to_coeffs,quat_rotate_vector
    start=time.perf_counter()
    t,h=r['t'],r['h']
    # Clock records poses, frames and elapsed time outside the policy.
    w=dev.Clock(world,t if st else 0,h if st else -6)
    w.reset()
    assert w.instruction==r['original'] and w.seed==100
    if st is None:
        q=continue_task(w,expert,r)
        return dict(q,elapsed=time.perf_counter()-start,moves=0,takeovers=0)
    pose=lambda:w.env.sim.get_agent_state()
    face=lambda:quat_rotate_vector(pose().rotation,np.array([0.,0.,-1.]))
    frames=[]
    prefix=[pose().position.tolist()]
    for a in r['actions']:
        frames.append(w.image())
        w.step(a)
        assert not w.done
        prefix.append(pose().position.tolist())
    assert len(frames)==h and math.dist(prefix[-1],r['xyz'])<.002
    assert abs(float(w.env.get_metrics()['distance_to_goal'])-r['goal_dist'])<.01
    initial=face()
    for a in suffix(r,st):
        w.step(a)
        prefix.append(pose().position.tolist())
        assert not w.done and math.dist(prefix[h],prefix[-1])<1e-5
    bearing=face()
    theta=math.radians(ANGLE[st])*(1 if r['side']==2 else -1)
    assert abs(float(initial@bearing)-math.cos(theta))<1e-4
    assert abs(float(np.cross(initial,bearing)[1])-math.sin(theta))<1e-4
    point=dict(xyzw=quat_to_coeffs(pose().rotation).tolist(),rgb=mid.fingerprint(w.image()),
               rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest(),xyz=prefix[-1])
    actual=text(w.taken[t:])
    d=decide(bank,frame=w.position,cutoff=h,correction=actual)
    assert actual==executed(r,st) and (d.angle,d.sector,d.arm)==(picked['angle'],picked['sector'],picked['chosen'])
    # Use ASENA's own history sampler. Only the choice, never the donor model's slots, transfers.
    q=continue_task(w,expert,r,frames,arm)
    return dict(q,elapsed=time.perf_counter()-start,moves=h+6-t,takeovers=1,since_takeover=w.seconds,
                prefix=prefix,point=point,state=st,arm=arm,history=[mid.fingerprint(im) for im in frames],
                correction=actual,before_turns=w.before_turns,through_turns=w.images.hexdigest(),
                artificial_yaw=ANGLE[st],angle=d.angle,net_after_forward=d.angle,sector=d.sector,chosen=d.arm)


def validate(v,reference,face,r,st,arm):
    assert (v['episode_id'],v['seed'],v['scene'],v['state'],v['arm'])==(r['eid'],100,r['scene'],st,arm)
    assert v['net_after_forward']==v['angle'] and v['artificial_yaw']==ANGLE[st]
    assert v['correction']==executed(r,st) and v['handback']==r['h']+6
    assert v['moves']==v['handback']-r['t'] and 0<v['since_takeover']<=v['elapsed']
    assert v['point']['rng']==reference['point']['rng']
    assert all(v[k]==reference[k] for k in ('before_turns','prefix','history','moves','handback'))
    assert all(v[k]==face[k] for k in ('through_turns','point','angle','sector','chosen'))
    assert bool(v['inputs'])==(arm!='original')


def process(args,folder,r,policy,labels,world,expert,progress):
    import torch
    e=r['eid']
    records={}
    for st in STATES:
        choose=labels[e,st]
        active=choose['chosen']
        for arm in (active,*(a for a in ARMS if a!=active)):
            key=st+'_'+arm
            file=folder/(key+'.json')
            if not file.exists():
                progress('running',eid=e,arm=key)
                save(file,run(world(e),expert,r,policy,st,arm,choose))
                torch.cuda.empty_cache()
            records[key]=read(file)
            validate(records[key],next(iter(records.values())),records[st+'_'+active],r,st,arm)
    file=folder/'native.json'
    if not file.exists():
        progress('running',eid=e,arm='native')
        save(file,run(world(e),expert,r,policy))
        torch.cuda.empty_cache()
    a=read(file)
    assert (a['episode_id'],a['seed'],a['scene'])==(e,100,r['scene'])
    order=[*records,'native']
    assert len(order)==13
    save(folder/'scored.json',dict(eid=e,order=order,seed=100,utc=utc(),pid=os.getpid(),gpu=args.gpu,
           seal=args.seal,hashes={k:digest(folder/(k+'.json')) for k in order}))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int,required=True)
    parser.add_argument('--seal',required=True)
    parser.add_argument('--worker',action='store_true')
    parser.set_defaults(expert='asenavln')
    args=parser.parse_args()
    enter(HERE/'recipient.py',args)
    assert args.seal==digest(OUT/'choices.json')==read(OUT/'published.json')['choices']
    rows,bank,meta=payload()
    assert read(OUT/'choices.json')==meta
    lookup={(v['eid'],v['state']):v for v in meta['labels']}
    ids=[r['eid'] for r in rows]
    upstream=resource_root()/'software/asena/upstream/asena_vln'
    signatures={p.name:digest(p) for p in sorted(upstream.glob('*.py'))}
    assert signatures==read(OUT.parent/'run_20261226_41_asena_heading/launch.json')['protocol']['upstream']
    paths=files()+[mid.DEFAULT,mid.DEFAULT.with_suffix('.source.json'),OUT/'choices.json',
                   mid.PREVIOUS/'choices.json',mid.OUT/'choices.json']
    freeze(OUT,paths,dict(episodes=ids,expert=args.expert,upstream=signatures,seed=100,budget=500,
           states=list(STATES),arms=list(ARMS),choices=args.seal,benchmark='r2r'))
    with resident(args,ids) as (world,expert,progress):
        for r in rows:
            folder=OUT/'episodes'/('episode-'+r['eid'])
            with claim(folder) as ok:
                if not ok:continue
                if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Inspect failed runs')
                try:process(args,folder,r,bank,lookup,world,expert,progress)
                except Exception as exc:
                    save(folder/f'failure-{time.time_ns()}.json',dict(utc=utc(),error=repr(exc)[:600]))
                    raise
                print('SCORED',r['eid'],flush=True)


if __name__=='__main__':
    if sys.argv[1:]==['design']:preview()
    elif sys.argv[1:2]==['seal'] and len(sys.argv)==3:publish(sys.argv[2])
    else:main()
