"""Three-block queue. A worker keeps one GPU-resident expert across all three blocks."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SPLIT=HERE.parent.parent/'evo_recovery_v001/run_20261218_m192_01'
sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter, freeze, resident, claim, save, utc
from core.evo_recovery.m192_client import LocalReader
from core.evo_continuation.episode import Reentry, hash_json
from core.evo_continuation.evolution import update

BLOCKS=['pilot','expand','confirm']


def read(path):
    return json.loads(path.read_bytes())


def groups():
    blocks=[(SPLIT/(b+'.txt')).read_text().split() for b in BLOCKS]
    assert list(map(len,blocks))==[20,30,50] and len(set(sum(blocks,[])))==100
    return blocks


def checkpoint(k): return OUT/f'G{k}.json'


def transition(k,ids,old):
    """Use only paired terminal success, the event label and the physical action count."""
    if k>=2: raise ValueError('No adaptation on confirm')
    dest=checkpoint(k+1)
    with (OUT/'update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if dest.exists(): return True
        ready=[OUT/BLOCKS[k]/('episode-'+i)/'scored.json' for i in ids]
        if not all(p.is_file() for p in ready): return False
        batch=[]
        for path in ready:
            r=read(path)
            if r['policy_digest']!=hash_json(old) or r['block']!=BLOCKS[k]:
                raise RuntimeError('Mixed generation')
            if r['context'] is not None:
                assert set(r['available'])==set(r['outcomes'])
                batch.append((r['context'],{a:{key:o[key] for key in ('success','moves','local')}
                                          for a,o in r['outcomes'].items()}))
        new=update(old,batch)
        save(dest,new)
        save(OUT/f'update{k+1}.json',dict(utc=utc(),previous=hash_json(old),current=hash_json(new),
             episodes=len(ready),opportunities=len(batch),changed=new!=old))
        return True


def archive(src,folder):
    """Save only decision, review and verifier evidence images. Every action remains available."""
    dest=folder/f'trace-{os.getpid()}-{time.time_ns()}.tar'
    tmp=dest.with_suffix('.part')
    with tarfile.open(tmp,'w') as f:
        for log in sorted(src.rglob('events.jsonl')):
            keep=set()
            for line in log.read_text().splitlines():
                rec=json.loads(line)
                if rec['kind']=='inference': keep.update(rec.get('frames',[]))
            for i in sorted(keep):
                img=log.parent/'rgb'/f'{i:04d}.png'
                f.add(img,arcname=img.relative_to(src))
        for path in sorted(src.rglob('*.json*')):
            f.add(path,arcname=path.relative_to(src))
    tmp.replace(dest)
    return dest.name


def evaluate(world,expert,reader,memory,k,eid,folder,gpu):
    with tempfile.TemporaryDirectory(prefix='evo-nav-',dir='/tmp') as td:
        local=Path(td)
        started=utc()
        start=time.monotonic()
        agent=Reentry(local,world(eid),expert,reader)
        try:
            result=agent.run(memory,k<2)
            assert hash_json(memory)==result['policy_digest']
            for o in result['outcomes'].values():
                assert o['episode_id']==eid and o['steps']==len(o['actions'])<=500
                assert o['success'] in (0,1) and 0<=o['spl']<=o['success']
            result.update(eid=eid,block=BLOCKS[k],pid=os.getpid(),gpu=gpu,started=started,
                          experiment_seconds=time.monotonic()-start)
        finally:
            artifact=archive(local,folder)
        result.update(archive=artifact,ended=utc())
        save(folder/'scored.json',result)
        print('SCORED',BLOCKS[k],eid,result['choice'],{a:o['success'] for a,o in result['outcomes'].items()},flush=True)


def wait_port(service):
    deadline=time.monotonic()+10800
    while time.monotonic()<deadline:
        file=service/'status.json'
        if file.exists():
            status=read(file)
            if status['phase']=='ready': return status['port']
            if status['phase']!='loading': raise RuntimeError('Service stopped')
        time.sleep(5)
    raise TimeoutError('No local supervisor')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--service',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    blocks=groups()
    files=list((ROOT/'core/evo_continuation').glob('*.py'))+[HERE/'run.py',HERE/'serve.py',
            ROOT/'tests/test_evo_continuation.py']+[SPLIT/(b+'.txt') for b in BLOCKS]
    freeze(OUT,files,dict(seed=100,supervisor_seed=2,blocks=blocks,budget=500,external_limit=12,
                          expert=args.expert,reader='Qwen3.8-27B-FP8',max_actual_interventions=1))
    if not checkpoint(0).exists(): save(checkpoint(0),{})
    port=wait_port(OUT/args.service)
    reader_python=str(ROOT.parents[2]/'envs/qwen27b-vllm/bin/python')
    with resident(args,sum(blocks,[]),OUT) as (world,expert,progress), LocalReader(reader_python,port) as reader:
        import torch
        for k,ids in enumerate(blocks):
            memory=read(checkpoint(k))
            while True:
                for eid in ids:
                    folder=OUT/BLOCKS[k]/('episode-'+eid)
                    if (folder/'scored.json').exists(): continue
                    with claim(folder) as active:
                        if not active: continue
                        failures=list(folder.glob('failure-*.json'))
                        if len(failures)>=2:
                            raise RuntimeError(f'Two failed attempts on {eid}, see {folder}')
                        progress('running',block=BLOCKS[k],eid=eid,port=port,policy=hash_json(memory))
                        try:
                            evaluate(world,expert,reader,memory,k,eid,folder,args.gpu)
                        except Exception as exc:
                            save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',
                                 dict(utc=utc(),error=repr(exc)[:500]))
                            raise
                        torch.cuda.empty_cache()
                if k==2 or transition(k,ids,memory): break
                progress('waiting_for_block',block=BLOCKS[k])
                time.sleep(10)

if __name__=='__main__': main()
