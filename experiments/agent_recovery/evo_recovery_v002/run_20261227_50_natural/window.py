"""Independent replay of logged online corrections. Never load any outcome during a rollout."""
import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import random
import sys
import time

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
EARLIER = BASE/'run_20261226_40_alignment'
PRIOR = OUT.parent/EARLIER.name
CASES = '186a4790728debb8f840e114becc15a8988319e5e42873f47164ca8d3b0038a5'
OLD_TABLE = '1e75af05a7367b518a58d30dac4af5ab4d8f0a98a11dbea4e6c118b7ea2d1c9b'
sys.path[:0] = [str(ROOT),str(BASE),str(EARLIER),str(BASE/'run_20261226_04_crossed')]
from core.evo_recovery import ACTIONS
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_continuation.reentry import letters
from core.evo_continuation.episode import hash_json
from scripts.evo_workers import enter, resident, claim, freeze, digest, utc, save
from scripts.evo_train_env import segment_only,drop_metrics
from paired import read

VIEWS = ('arrival','restore')
ARMS = ('C','B','R','T','H')
MAP = {'arrival':{'C':'B','B':'V'},'restore':{'C':'P','B':'H'}}


def sources():
    files=[HERE/f for f in ('start.sh','window.py','score_windows.py','test_window.py')]
    files.extend([EARLIER/f for f in ('contrast.py','worker.py','assess_alignment.py')])
    files.extend([BASE/'paired.py',BASE/'geometry.py',BASE/'run_20261226_04_crossed/report.py',
                  BASE/'run_20261226_05_transfer/partition.py',BASE/'run_20261226_22_facing/report_facing.py',
                  BASE/'run_20261226_22_facing/prefixes.py',BASE/'run_20261226_21_relapse/relapse.py',
                  BASE/'run_20261226_12_resume/run.py',ROOT/'scripts/evo_train_env.py',
                  ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py', ROOT/'scripts/evo_workers.py'])
    for name in ('evo_handoff','evo_recovery','evo_continuation'):
        files.extend((ROOT/'core'/name).glob('*.py'))
    prior=read(PRIOR/'launch.json')['snapshot']
    checks={str(p.relative_to(ROOT)):digest(p) for p in files}
    for name,value in checks.items():
        if name in prior:assert value==prior[name], name
    return files,hash_json(dict(source=checks,manifest=CASES,table=OLD_TABLE))


def inputs():
    assert digest(PRIOR/'cases.json')==CASES
    items=read(PRIOR/'cases.json')
    assert len(items)==len(set(r['eid'] for r in items))==79
    return items


def assignment(r):
    """Same treatment set throughout. No scene, position or score gates."""
    return sorted(((v,k) for v in VIEWS for k in ARMS),
                  key=lambda t:hash_json(['evonav-window-v1',r['eid'],*t]))


def design(r,view,arm):
    assert view in VIEWS and arm in ARMS
    b,t=r['b'],r['t']
    assert 0<b<t==len(r['before']) and r['correction'].rstrip('LR')==r['arrival']
    plan=r['arrival'] if view=='arrival' else r['correction']
    assert 0<len(plan)<=52 and 'F' in plan
    h=t+len(plan)
    assert h<500
    indexes=[] if arm=='C' else sample_before(dict(B=b,T=t,H=h,R=b)[arm])
    frames=[h]*8 if arm=='R' else indexes.copy()
    return r['before']+plan, indexes,frames


def bytesum(raw):
    return hashlib.sha256(raw).hexdigest()


def observe(world,frames,ids,slots):
    assert len(frames)==len(ids)
    return [(i,world.image() if f not in slots else slots[f]) for i,f in zip(ids,frames)]


def execute(world,expert,r,view,arm):
    from habitat_sim.utils.common import quat_to_coeffs
    start=time.perf_counter()
    world.reset()
    assert world.instruction==r['instruction']
    prefix,ordering,frames=design(r,view,arm)
    t,h=r['t'],len(prefix)
    slots={}
    audit=hashlib.sha256()
    audit.update(bytes([255]))
    audit.update(world.image().tobytes())
    for i,move in enumerate(prefix):
        if i==t:
            assert audit.hexdigest()==r['fingerprint']
            takeover=time.perf_counter()
        if i in frames:slots[i]=world.image()
        a='SFLR'.index(move)
        assert a>0
        world.step(a)
        assert not world.done
        audit.update(bytes([a]))
        audit.update(world.image().tobytes())
    assert set(slots)==set(frames)-{h}
    visual=observe(world,frames,ordering,slots)
    pixels=[bytesum(im.tobytes()) for _,im in visual]
    body=world.env.sim.get_agent_state()
    point=dict(prefix=audit.hexdigest(),xyz=body.position.tolist(),rotation=quat_to_coeffs(body.rotation).tolist(),
               rgb=bytesum(world.image().tobytes()),depth=bytesum(world.obs['depth'].tobytes()),
               rng=bytesum(repr(random.getstate()).encode()))
    if arm=='R':assert pixels==[point['rgb']]*8
    now=time.perf_counter()
    n=None
    try:
        with expert.isolate():
            n=WithHistory(expert,r['instruction'],h,visual) if visual else expert.open(r['instruction'],[],None)
            plan=n.propose(world.obs,h)
            assert plan['generated'] and plan['frames']==ordering+[h]
        initial=plan['actions'][:]
        actions=[]
        calls=0
        while not world.done:
            calls+=int(plan['generated'])
            a=plan['actions'][0]
            actions.append(a)
            world.step(ACTIONS.index(a))
            if not world.done:plan=n.propose(world.obs,h+len(actions))
        score=world.score()
        end=time.perf_counter()
        assert 0<len(actions)<=500-h and calls
        return dict(score,view=view,arm=arm,seed=100,point=point,sources=frames,slots=ordering,hashes=pixels,
                    initial=initial,actions=prefix+letters(actions),handback=h,moves=h-t,calls=calls,
                    elapsed=end-takeover,total_seconds=end-start,expert_seconds=end-now,utc=utc())
    finally:
        if n is not None:n.close()


def check(v,r,view,arm):
    prefix,indexes,frames=design(r,view,arm)
    assert (v['view'],v['arm'],v['seed'],v['episode_id'])==(view,arm,100,r['eid'])
    assert v['sources']==frames and v['slots']==indexes and len(v['hashes'])==len(frames)
    assert v['handback']==len(prefix)==r['t']+v['moves']
    seq=v['actions']
    assert seq.startswith(prefix) and len(prefix)<len(seq)<=500 and 'S' not in seq[:-1]
    assert (seq[-1]=='S' or len(seq)==500) and v['success'] in (0,1) and 0<=v['spl']<=v['success']+1e-6
    assert seq[len(prefix)]==letters(v['initial'])[0]
    if arm=='R':assert v['hashes']==[v['point']['rgb']]*8


def run(world,expert,progress,r,gpu,dest):
    import torch
    started=utc()
    stamps,outputs,seen={},{},{}
    for view,arm in assignment(r):
        label=view+'_'+arm
        path=dest/(label+'.json')
        if not path.exists():
            progress('running',eid=r['eid'],block=r['block'],arm=label)
            save(path,execute(world(r['eid']),expert,r,view,arm))
            torch.cuda.empty_cache()
        v=read(path)
        check(v,r,view,arm)
        assert stamps.setdefault(view,v['point'])==v['point']
        for j,pixels in zip(v['sources'],v['hashes']):
            assert seen.setdefault((view,j),pixels)==pixels
            if j<=r['t']:assert seen.setdefault(('shared',j),pixels)==pixels
        outputs[label]=digest(path)
        print('ARM',r['eid'],label,flush=True)
    assert len(outputs)==10
    save(dest/'scored.json',dict(started=started,utc=utc(),eid=r['eid'],seed=100,gpu=gpu,pid=os.getpid(),hashes=outputs))
    print('SCORED',r['eid'],flush=True)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--gpu',type=int)
    cli.add_argument('--seal')
    cli.add_argument('--worker',action='store_true')
    cli.set_defaults(expert='streamvln')
    args=cli.parse_args()
    files,fingerprint=sources()
    items=inputs()
    if args.gpu is None:
        print(len(items),'episodes',fingerprint)
        return
    enter(HERE/'window.py',args)
    assert fingerprint==args.seal
    freeze(OUT,files,dict(benchmark='r2r',seed=100,budget=500,expert=args.expert,cases=CASES,
                          source_sha=fingerprint,arms=list(ARMS),views=list(VIEWS)))
    with ExitStack() as stack:
        with segment_only():
            world,expert,progress=stack.enter_context(resident(args,[r['eid'] for r in items],OUT,benchmark='r2r'))
        drop_metrics(expert)
        for r in items:
            folder=OUT/'episodes'/('episode-'+r['eid'])
            with claim(folder) as ok:
                if not ok:continue
                start=time.perf_counter()
                try:run(world,expert,progress,r,args.gpu,folder)
                except Exception as exc:
                    save(folder/f'failure-{time.time_ns()}.json',dict(error=repr(exc)[:500],utc=utc(),seconds=time.perf_counter()-start))
                    raise


if __name__=='__main__':main()
