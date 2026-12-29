"""Preregistered two development blocks followed by a read-only transfer block."""
import argparse
import csv
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
WATCH=HERE.parent/'run_20261226_02_reentry'
sys.path.insert(0,str(ROOT))
from core.evo_handoff.agent import Handoff
from core.evo_handoff.rules import update,feedback_record,best_fixed
from core.evo_continuation.episode import hash_json
from core.evo_recovery.m192_client import LocalReader
from scripts.evo_workers import enter,resident,claim,freeze,digest,save,utc

spec=importlib.util.spec_from_file_location('prior_queue',WATCH/'run.py')
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)

STAGES=('first','second','holdout')


def read(path):return json.loads(path.read_bytes())


def groups():
    assert digest(HERE/'development.txt')=='f533a9affd62e745941930adf026965ee83785590fb4092a9b69a34060b1ae90'
    assert digest(HERE/'holdout.txt')=='2b3805688d75658611eecde8419e5762c769e2894ceb49214118e5dba7a5cafe'
    with (HERE/'partition.csv').open() as f:parts=list(csv.DictReader(f))
    assert len(parts)==len({r['path'] for r in parts})==len({r['eid'] for r in parts})==197
    order=lambda rows:[r['eid'] for r in sorted(rows,key=lambda x:(x['scene'],int(x['eid'])))]
    dev=[r for r in parts if r['split']=='development']
    hold=[r for r in parts if r['split']=='holdout']
    assert order(dev)==(HERE/'development.txt').read_text().split()
    assert order(hold)==(HERE/'holdout.txt').read_text().split()
    return [order(dev[:48]),order(dev[48:]),order(hold)]


def checkpoint(k):return OUT/('G%d.json'%k)


def scores(k,ids):
    ready=[OUT/STAGES[k]/('episode-'+i)/'scored.json' for i in ids]
    if not all(f.is_file() for f in ready):return None
    return [read(f) for f in ready]


def transition(k,blocks,memory):
    if k not in (0,1):raise ValueError('No update from the transfer cohort')
    with (OUT/'update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        dest=checkpoint(k+1)
        if dest.is_file():return True
        rows=scores(k,blocks[k])
        if rows is None:return False
        assert all(s['policy_digest']==hash_json(memory) and s['block']==STAGES[k] for s in rows)
        pairs=[feedback_record(s) for s in rows if s['context'] is not None]
        new=update(memory,pairs)
        info=dict(utc=utc(),prior=hash_json(memory),current=hash_json(new),episodes=len(rows),opportunities=len(pairs))
        if k==1:
            all_dev=scores(0,blocks[0])+rows
            terminal=update({},[feedback_record(s) for s in all_dev if s['context'] is not None],feedback=False)
            save(OUT/'controls.json',dict(fixed=best_fixed(all_dev),terminal=terminal,
                 policy=hash_json(new),created=utc(),development_ids=blocks[0]+blocks[1]))
        save(OUT/f'update{k+1}.json',info)
        save(dest,new)
        return True


def evaluate(world,expert,reader,policy,k,eid,folder,gpu):
    with tempfile.TemporaryDirectory(prefix='handoff-r2r-',dir='/tmp') as td:
        temp=Path(td)
        start=time.perf_counter()
        utc0=utc()
        agent=Handoff(temp,world(eid),expert,reader)
        try:
            s=agent.run(policy,matched=True)
            assert list(s['outcomes'])[0]==s['choice']
            assert set(s['outcomes'])==set(s['available']) and 'A' in s['outcomes']
            assert s['policy_digest']==hash_json(policy)
            for a,v in s['outcomes'].items():
                assert v['episode_id']==eid and v['steps']==len(v['actions'])<=500
                assert v['actions'].startswith(s['prefix_actions']) and 'S' not in v['actions'][:-1]
                assert v['success'] in (0,1) and 0<=v['spl']<=v['success']+1e-6
                assert 0<=v['moves']<=64 and (v['moves']>0)==(a in ('K','T'))
            if 'K' in s['outcomes']:
                a,b=[s['outcomes'][arm] for arm in ('K','T')]
                assert a['handback']==b['handback'] and a['actions'][:a['handback']]==b['actions'][:b['handback']]
            s.update(eid=eid,block=STAGES[k],pid=os.getpid(),gpu=gpu,started=utc0,
                     experiment_seconds=time.perf_counter()-start)
        finally:
            artifact=prior.archive(temp,folder)
        s.update(archive=artifact,ended=utc())
        save(folder/'scored.json',s)
        print('SCORED',STAGES[k],eid,flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--reader-dir',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    blocks=groups()
    files=[HERE/n for n in ['run.py','partition.py','partition.csv','holdout.txt','development.txt']]
    files+=[WATCH/'run.py',WATCH/'serve.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    files+=[ROOT/'tests'/n for n in ['test_evo_handoff.py','test_evo_transfer.py','test_evo_continuation.py']]
    for d in ['evo_continuation','evo_handoff']:files+=list((ROOT/'core'/d).glob('*.py'))
    freeze(OUT,files,dict(blocks=blocks,seed=100,budget=500,expert=args.expert,benchmark='r2r',
            reader='Qwen3.8-27B-FP8',supervisor_seed=2,external_limit=64,opportunities_per_task=1))
    if not checkpoint(0).is_file():save(checkpoint(0),{})
    port=prior.wait_port(Path(args.reader_dir))
    client=str(ROOT.parents[2]/'envs/qwen27b-vllm/bin/python')
    with resident(args,sum(blocks,[]),OUT,benchmark='r2r') as (world,expert,progress),LocalReader(client,port) as reader:
        import torch
        for k,ids in enumerate(blocks):
            policy=read(checkpoint(k))
            if k==2:
                controls=read(OUT/'controls.json')
                assert controls['policy']==hash_json(policy)
                assert not set(ids)&set(controls['development_ids'])
            while True:
                for eid in ids:
                    folder=OUT/STAGES[k]/('episode-'+eid)
                    if (folder/'scored.json').is_file():continue
                    with claim(folder) as ok:
                        if not ok:continue
                        if len(list(folder.glob('failure-*.json')))>=2:
                            raise RuntimeError('Two failed attempts on '+eid)
                        progress('running',block=STAGES[k],eid=eid,port=port,policy=hash_json(policy))
                        try:evaluate(world,expert,reader,policy,k,eid,folder,args.gpu)
                        except Exception as exc:
                            save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',
                                 dict(utc=utc(),error=repr(exc)[:500]))
                            raise
                        torch.cuda.empty_cache()
                if k==2 or transition(k,blocks,policy):break
                progress('waiting_for_block',block=STAGES[k])
                time.sleep(10)


if __name__=='__main__':main()
