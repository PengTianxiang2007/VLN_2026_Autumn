"""Isolate rollout records from action-only updates and from independent controls."""
import hashlib
import json
from pathlib import Path
import tarfile
import tempfile
import os
import time

from core.evo_recovery import ACTIONS
from core.evo_continuation.episode import hash_json
from core.evo_continuation.reentry import letters
from core.evo_handoff.stream import sample_before
from core.evo_turnback.arc import threshold,stop_turn
from core.evo_turnback.controller import Turnback,feedback
from scripts.evo_workers import save,utc


def read(path):return json.loads(path.read_bytes())


def once(path,value):
    if path.exists():
        if value!=read(path):raise ValueError(f'Existing decision conflicts at {path}')
    else:save(path,value)


def record_events(temp,folder):
    """Store event traces, not a second copy of RGB assets or a task database."""
    target=folder/f'events-{os.getpid()}-{time.time_ns()}.tar.gz'
    name=target.with_suffix('.part')
    with tarfile.open(name,'w:gz',compresslevel=1) as tar:
        for path in sorted(temp.rglob('*.json*')):tar.add(path,arcname=path.relative_to(temp))
    name.replace(target)
    return target.name


def run_one(world,expert,judge,bank,block,eid,folder,gpu,*,controls=None):
    mark=utc()
    start=time.perf_counter()
    def commit(v):
        # The original proposal was locked before the external control.
        pending=read(temp/'lock.json')['pending']
        once(folder/'commit.json',dict(v,pending=pending))
    with tempfile.TemporaryDirectory(prefix='evonav-episode-',dir='/tmp') as name:
        temp=Path(name)
        try:
            s=Turnback(temp,world(eid),expert,judge).run(bank,controls=controls,commit=commit)
            assert next(iter(s['outcomes']))=='live'
            if controls is None:assert list(s['outcomes'])==['live'] and not s['aliases']
            assert s['policy']==hash_json(bank) and s['angle']==threshold(bank)
            assert s['alarm']==(folder/'commit.json').is_file()
            assert s['seed']==100 and s['t']==len(s['prefix_actions'])
            if s['alarm']:
                assert s['checks'][-1]['alarm'] and s['t']==s['checks'][-1]['t']
                assert read(folder/'commit.json')['policy']==s['policy']
                assert read(folder/'commit.json')['pending']==s['pending']
            for a,q in s['outcomes'].items():
                assert q['episode_id']==eid and len(q['actions'])==q['steps']<=500
                assert 'S' not in q['actions'][:-1] and q['actions'].startswith(s['prefix_actions'])
                assert q['success'] in (0,1) and 0<=q['spl']<=q['success']+1e-6
                assert 0<=q['moves']<=52
                if a=='live':assert bool(q['moves'])==(s['b'] is not None)
                if not s['alarm']:continue
                t=s['t'];h=q['handback']
                assert t+q['moves']==h and h<q['steps']
                if q['moves']:
                    assert q['actions'][t:h]==q['plan'] and q['slots']==sample_before(s['b'])
                    checkpoint=next(v for v in s['checks'] if v['t']==s['b'])
                    assert set(q['slots'])<=set(checkpoint['frames'])
                    if a=='live':assert stop_turn(s['rewind'],s['angle'])==q['plan']==s['plan']
        finally:
            archive=record_events(temp,folder)
    if controls is None:once(folder/'actions_only.json',feedback(s))
    s.update(eid=eid,block=block,pid=os.getpid(),gpu=gpu,started=mark,ended=utc(),
             archive=archive,experiment_seconds=time.perf_counter()-start)
    save(folder/'scored.json',s)
    print('SCORED',block,eid,flush=True)


def native(world,expert,s):
    """One de novo native run, after learning, with no intervention or judge."""
    started=time.perf_counter()
    t=s['t']
    world.reset()
    assert s['alarm'] and world.instruction==s['instruction']
    n=expert.open(world.instruction,[],None)
    moves=[]
    ctx=hashlib.sha256()
    ctx.update(bytes([255]))
    ctx.update(world.image().tobytes())
    pending=None
    when=None
    try:
        while not world.done:
            i=len(moves)
            p=n.propose(world.obs,i)
            if i==t:
                pending=p['actions'][:]
                when=time.perf_counter()
            a=p['actions'][0]
            world.step(ACTIONS.index(a))
            moves.append(a)
            if i<t:
                ctx.update(bytes([ACTIONS.index(a)]))
                ctx.update(world.image().tobytes())
        now=time.perf_counter()
        matched=bool(len(moves)>t and letters(moves[:t])==s['prefix_actions'] and
                     pending==s['pending'] and ctx.hexdigest()==s['prefix'])
        return dict(world.score(),matched=matched,actions=letters(moves),steps=len(moves),
            prefix=ctx.hexdigest(),pending=pending,elapsed=now-started,from_alarm=now-when if when else None)
    finally:n.close()
