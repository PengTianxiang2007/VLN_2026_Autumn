"""One command, one outcome during learning. Matched extra rollouts only after G2."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter,resident,claim,freeze,digest,save,utc
from scripts.evo_replay import observe,read,ACTIONS
from core.evo_recovery.memory import Trace
from core.evo_bridge.reader import connect
from core.evo_turnback.language import readout,empty,update,choose,select
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_continuation.episode import hash_json

DEV_SHA='fee19aecf4e52d97bedaf290f4f56e23c35b1a7ed36d7e01964deba0ba35a9e9'
ARMS=('full','cut','warm_full','warm_cut')
STAGES=('first','second','eval')
ADAPTER=ROOT/'experiments/deviation_progress/opennav100/run_20261215_moon_mia_01'


def path(case):
    mode='eval' if case['block']=='eval' else 'dev'
    return OUT/mode/case['block']/('episode-'+case['eid'])


def checkpoint(i):
    return OUT/'dev'/f'G{i}.json'


def data(mode,sha):
    source=OUT/mode/'prefixes.json'
    assert digest(source)==sha and (mode=='eval' or sha==DEV_SHA)
    items=read(source)
    assert len(items)==len({r['eid'] for r in items})>0
    if mode=='dev':
        assert [r['block'] for r in items]==['first']*55+['second']*54
        for a in (items[:55],items[55:]):assert sorted(r['rank'] for r in a)==list(range(len(a)))
    else:
        assert all(r['block']=='eval' and r['rank'] is None for r in items)
        assert not {r['eid'] for r in items}&{r['eid'] for r in data('dev',DEV_SHA)}
    for r in items:
        assert 0<=r['t']<r['h']==len(r['actions'])<500
        assert all(1<=a<=3 for a in r['actions'])
        assert set(r)==set('eid scene t h block rank actions rotation xyz goal_dist original'.split())
    return items


def ballots(items,bank):
    feedback=[]
    for r in items:
        folder=path(r)
        v=read(folder/'scored.json')
        d=read(folder/'commit.json')
        assert d['policy']==v['policy']==hash_json(bank)
        assert r['eid']==d['eid']==v['eid'] and v['block']==d['block']==r['block']!='eval'
        g,op=d['readout']['group'],d['choice']
        assert op==select(bank,g,r['block'],r['rank'])
        assert list(v['trials'])==[op] and not v['aliases']
        assert digest(folder/'commit.json')==v['commit_sha']
        feedback.append((g,op,v['trials'][op]['success']))
    return feedback


def transition(i,items,bank):
    assert i in (0,1)
    with (OUT/'dev/update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if checkpoint(i+1).exists():return True
        if not all((path(r)/'scored.json').exists() for r in items):return False
        fb=ballots(items,bank)
        after=update(bank,fb)
        if i:
            prev=data('dev',DEV_SHA)[:55]
            assert after==update(empty(),ballots(prev,empty())+fb)
        save(OUT/'dev'/f'update{i+1}.json',dict(utc=utc(),before=hash_json(bank),
            after=hash_json(after),routes=len(fb),usable=sum(g is not None for g,_,_ in fb),
            decisions={k:choose(after,k) for k in ('small','large','pooled')}))
        save(checkpoint(i+1),after)
        return True


def prepare_world(world,r,trace):
    world.reset()
    assert world.instruction==r['original']
    ids=sample_before(r['h'])
    history={}
    prefix=hashlib.sha256()
    for i in range(r['h']+1):
        a=r['actions'][i-1] if i else None
        if i==r['t']+1:start_move=time.monotonic()
        if i:
            world.step(a)
            assert not world.done
        im=world.image()
        if trace:trace.observe(im,'replayed' if i else 'start',a)
        prefix.update(bytes([a if i else 255]))
        prefix.update(im.tobytes())
        if i in ids:history[i]=im
    # These checks remain outside the actor and are never passed to the reader or select().
    point=observe(world,r)
    point['rng']=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()
    point['prefix']=prefix.hexdigest()
    if trace:assert trace.frame==r['h'] and point['prefix']==trace.prefix.hexdigest()
    return point,[(i,history[i]) for i in ids],start_move


def commit(folder,case,bank,reader,trace,point):
    dest=folder/'commit.json'
    if not dest.exists():
        start=time.monotonic()
        response=reader.check(trace,case['original'],'monitor')
        elapsed=time.monotonic()-start
        event=json.loads((trace.root/'events.jsonl').read_text().splitlines()[-1])
        info=readout(case['original'],response['sub'])
        assert event['kind']=='inference' and event['frame']==case['h']==response['t']
        assert response['word']==info['word'] and (response['valid'] or not response['sub'])
        op=select(bank,info['group'],case['block'],case['rank'])
        save(dest,dict(eid=case['eid'],block=case['block'],policy=hash_json(bank),point=point,
            readout=info,choice=op,answer=response,frames=event['frames'],reader_seconds=elapsed,
            utc=utc(),timestamp_ns=time.time_ns()))
    d=read(dest)
    assert d['policy']==hash_json(bank) and d['point']==point and d['eid']==case['eid']
    assert d['choice']==select(bank,d['readout']['group'],case['block'],case['rank'])
    return d


def rollout(world,expert,case,command,arm,history):
    start=time.monotonic()
    h=case['h']
    session=None
    try:
        with expert.isolate():
            session=(WithHistory(expert,command,h,history) if arm.startswith('warm_')
                     else expert.open(command,[],None))
            plan=session.propose(world.obs,h)
        first=plan['actions'][:]
        frames=plan['frames'][:]
        assert plan['generated'] and frames==(sample_before(h)+[h] if arm.startswith('warm_') else [h])
        actions=case['actions'][:]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            world.step(a)
            actions.append(a)
            if not world.done:plan=session.propose(world.obs,len(actions))
        assert h<len(actions)<=500 and 0 not in actions[:-1]
        return dict(world.score(),arm=arm,initial=first,frames=frames,steps=len(actions),
                    actions=''.join('SFLR'[a] for a in actions),handback=h,moves=h-case['t'],
                    seconds=time.monotonic()-start)
    finally:
        if session is not None:session.close()


def evaluate(make_world,expert,reader,case,folder,bank,gpu):
    start=time.monotonic()
    mark=utc()
    eid=case['eid']
    world=make_world(eid)
    with tempfile.TemporaryDirectory(prefix='evo-bridge-',dir='/tmp') as temp:
        trace=Trace(Path(temp),500,thumbnails=False)
        point,history,intervention=prepare_world(world,case,trace)
        prefix_seconds=time.monotonic()-start
        d=commit(folder,case,bank,reader,trace,point)
    selected=d['choice']
    commands={'full':case['original'],'cut':d['readout']['suffix']}
    arms=[selected]
    if case['block']=='eval':arms.extend(a for a in ARMS if a!=selected)
    trials,aliases,seen={},{},{}
    for a in arms:
        command=commands[a.split('_')[-1]]
        key=(a.startswith('warm_'),command)
        if key in seen:
            aliases[a]=seen[key]
            continue
        seen[key]=a
        target=folder/(a+'.json')
        if not target.exists():
            ts=time.time_ns()
            assert ts>d['timestamp_ns']
            if a!=selected:
                other,history,_=prepare_world(world,case,None)
                assert point==other
            trial=rollout(world,expert,case,command,a,history)
            if a==selected:trial.update(since_takeover=time.monotonic()-intervention)
            trial.update(commit_sha=digest(folder/'commit.json'),start_ns=ts)
            save(target,trial)
        v=read(target)
        assert v['commit_sha']==digest(folder/'commit.json') and v['start_ns']>d['timestamp_ns']
        assert v['episode_id']==eid and v['scene']==case['scene'] and v['arm']==a
        assert v['success'] in (0,1) and 0<=v['spl']<=v['success']+1e-6
        trials[a]=v
    assert list(trials)[0]==selected and set(trials)|set(aliases)==set(arms)
    save(folder/'scored.json',dict(eid=eid,seed=100,pid=os.getpid(),gpu=gpu,started=mark,ended=utc(),
         block=case['block'],choice=selected,policy=hash_json(bank),trials=trials,aliases=aliases,
         commit_sha=digest(folder/'commit.json'),prefix_seconds=prefix_seconds,
         experiment_seconds=time.monotonic()-start))
    print('SCORED',case['block'],eid,flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--mode',choices=('dev','eval'),required=True)
    p.add_argument('--sha',required=True)
    p.add_argument('--reader-dir',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    mode=args.mode
    items=data(mode,args.sha)
    directory=OUT/mode
    files=[HERE/f for f in ('run.py','select_tasks.py','dev.csv','start.sh')]
    files+=[ROOT/f for f in ('scripts/evo_replay.py','scripts/evo_mia.py','core/evo_turnback/language.py',
             'tests/test_evo_suffix.py','backbone/streamvln/streamvln/model/stream_video_vln.py')]
    files+=[HERE.parent/p for p in ('run_20261226_05_transfer/partition.py','run_20261226_03_oracle/prepare.py','geometry.py')]
    for d in ('evo_handoff','evo_continuation','evo_bridge'):files+=list((ROOT/'core'/d).glob('*.py'))
    files+=[ADAPTER/s for s in ('env.sh','prepare.py','replay.py','upstream.sha256','weights.json')]
    protocol=dict(seed=100,budget=500,mode=mode,sha=args.sha,expert='streamvln',benchmark='r2r',
                  reader='Route2Step/MIA',reader_seed=100,calls=1,arms=['chosen'] if mode=='dev' else list(ARMS))
    if mode=='eval':
        files+=[HERE/'eval.csv']
        snap=read(OUT/'dev/launch.json')['snapshot']
        assert all(digest(ROOT/f)==v for f,v in snap.items())
        protocol['policy']=hash_json(read(checkpoint(2)))
        assert read(OUT/'dev/update2.json')['after']==protocol['policy']
    freeze(directory,files,protocol)
    if mode=='dev' and not checkpoint(0).exists():save(checkpoint(0),empty())
    reader=connect(args.reader_dir)
    assert reader.info['script']==digest(ROOT/'scripts/evo_mia.py')
    assert reader.info['replay']==digest(ADAPTER/'replay.py')
    with resident(args,[r['eid'] for r in items],directory,benchmark='r2r') as (make_world,expert,progress):
        import torch
        for i in ((0,1) if mode=='dev' else (2,)):
            group=[r for r in items if r['block']==STAGES[i]]
            bank=read(checkpoint(i))
            while True:
                for case in group:
                    folder=path(case)
                    if (folder/'scored.json').exists():continue
                    with claim(folder) as ok:
                        if not ok:continue
                        if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Repeated failure')
                        progress('running',eid=case['eid'],block=STAGES[i],reader=reader.info,policy=hash_json(bank))
                        try:evaluate(make_world,expert,reader,case,folder,bank,args.gpu)
                        except Exception as e:
                            save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(error=repr(e)[:600],utc=utc()))
                            raise
                        torch.cuda.empty_cache()
                if i==2 or transition(i,group,bank):break
                progress('waiting_for_block',block=STAGES[i])
                time.sleep(5)


if __name__=='__main__':main()
