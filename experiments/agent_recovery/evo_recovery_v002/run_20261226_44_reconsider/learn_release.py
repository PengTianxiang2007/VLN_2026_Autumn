"""One real continuation per route. Native controls start only after G4 is sealed."""
from collections import Counter
import argparse
import csv
import fcntl
import importlib.util
import os
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SPLIT=HERE.parent/'run_20261226_34_train'
SPEC=HERE.parent/'run_20261226_28_arc/online.py'
sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter,claim,save,freeze,digest,utc
from scripts.evo_episodes import native,once,read
from scripts.evo_reconsider import run_one
from scripts.evo_train_env import training_worlds
from core.evo_resume.judge import FrozenJudge
from core.evo_continuation.episode import hash_json
from core.evo_reconsider.policy import choose,empty,update,explore,CONTEXTS,pooled
from core.paths import resource_root
spec=importlib.util.spec_from_file_location('enrolled28',SPEC)
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
PART='a685f95b8f6d4e56ec8fefe4169a09e5d2e30a2a17fdbd978054628b61ce02b9'
N=384
K=4


def rows():
    p=SPLIT/'partition.csv'
    assert digest(p)==PART
    with p.open() as f:raw=list(csv.DictReader(f))
    items=raw[K*N:]
    for field in ('eid','route'):
        assert not {v[field] for v in raw[:K*N]} & {v[field] for v in items}
    items=[dict(v,block=str(int(v['block'])-K)) for v in items]
    assert len(items)==len({r['eid'] for r in items})==len({r['route'] for r in items})==K*N
    assert sorted(int(r['rank']) for r in items)==list(range(K*N,2*K*N))
    return items


def groups():
    items=rows()
    return [[v['eid'] for v in items if int(v['block'])==k] for k in range(K)]


def path(k,e):return OUT/f'round{k}/episode-{e}'
def checkpoint(k):return OUT/f'G{k}.json'


def signals(k,ids):
    fresh=[]
    for e in ids:
        v=read(path(k,e)/'terminal.json')
        if v is None:continue
        assert set(v)=={'context','choice','success'}
        fresh.append(v)
    return fresh


def decisions(bank):
    return {c:choose(bank,c,True) for c in CONTEXTS}


def resources():
    files,code=base.resources()
    files+=[SPLIT/n for n in ['partition.csv','selection.json','assets.json','prepare_train.py']]
    files+=[HERE/'start.sh',HERE/'learn_release.py',SPEC,HERE.parent/'run_20261226_05_transfer/partition.py',
            ROOT/'scripts/evo_episodes.py',ROOT/'scripts/evo_train_env.py',ROOT/'scripts/evo_reconsider.py',
            ROOT/'tests/test_evo_reconsider.py']
    files+=list((ROOT/'core/evo_reconsider').glob('*.py'))
    return files,code


def publish(k,ids,bank):
    with (OUT/'update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if checkpoint(k+1).exists():return True
        if not all((path(k,e)/'scored.json').is_file() for e in ids):return False
        assert bank==read(checkpoint(k))
        examples=signals(k,ids)
        new=update(bank,examples)
        info=dict(utc=utc(),block=k,n=len(ids),before=hash_json(bank),after=hash_json(new),
               events=Counter(v['context']+'/'+v['choice'] for v in examples),
               previous=decisions(bank),chosen=decisions(new),pooled=pooled(new),
               log=hash_json(examples))
        save(OUT/f'update{k+1}.json',info)
        save(checkpoint(k+1),new)
        print('FROZEN',k+1,decisions(new),info['events'],flush=True)
        return True


def attempted(folder,func,*args,**kwargs):
    if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError(f'Inspect before retrying {folder.name}')
    try:func(*args,**kwargs)
    except Exception as exc:
        save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(error=repr(exc)[:900],utc=utc()))
        raise


def complete(world,expert,k,e,folder,gpu):
    locked=digest(checkpoint(K))
    s=read(path(k,e)/'scored.json')
    assert s['alarm'] and s['eid']==e and s['block']==k
    started=utc()
    result=native(world(e),expert,s)
    save(folder/'scored.json',dict(eid=e,block=k,gpu=gpu,pid=os.getpid(),seed=100,seal=locked,
                                  started=started,ended=utc(),original=result))
    print('CONTROL',k,e,flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'learn_release.py',args)
    jobs=groups()
    assert [len(r) for r in jobs]==[N]*K
    assignments={r['eid']:explore(int(r['block']),r['scene'],r['eid']) for r in rows()}
    files,code=resources()
    data=resource_root()/'assets/StreamVLN/r2r/train/train.json.gz'
    assert digest(data)==read(SPLIT/'selection.json')['train_gzip']
    freeze(OUT,files,dict(split='r2r/train',seed=100,budget=500,expert=args.expert,groups=jobs,
        judge='MOON Judge 1500',source=code,tau=2.54,window=3,policy='reconsider',observation='one binary outcome',salt='evonav-release-v1',flips=assignments,
        opportunities=1,external_limit=52,control_after=K))
    with (OUT/'update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        once(checkpoint(0),empty())
    log=OUT/f'judge-{args.gpu}-{os.getpid()}.log'
    with training_worlds(args,sum(jobs,[]),OUT) as (world,expert,progress):
        import torch
        if not checkpoint(K).exists():
            progress('loading_judge')
            with FrozenJudge(log) as judge:
                print('RESIDENT',judge.info,flush=True)
                for k,ids in enumerate(jobs):
                    if checkpoint(k+1).exists():continue
                    bank=read(checkpoint(k))
                    remainder=ids
                    while True:
                        for e in remainder:
                            dest=path(k,e)
                            if (dest/'scored.json').is_file():continue
                            with claim(dest) as ok:
                                if not ok:continue
                                progress('running',eid=e,block=f'round{k}',judge=judge.info,policy=hash_json(bank))
                                attempted(dest,run_one,world,expert,judge,bank,k,e,dest,args.gpu,flip=assignments[e],train=True)
                                torch.cuda.empty_cache()
                        if publish(k,ids,bank):break
                        progress('waiting_for_block',block=f'round{k}')
                        time.sleep(6)
                        remainder=[e for e in ids if not (path(k,e)/'scored.json').is_file()]
                print('JUDGE_PEAK_MIB',judge.peak,flush=True)
        assert checkpoint(K).is_file()
        for k,ids in enumerate(jobs):
            for e in ids:
                if not (path(k,e)/'commit.json').exists():continue
                dest=path(k,e)/'control'
                if (dest/'scored.json').is_file():continue
                with claim(dest) as ok:
                    if not ok:continue
                    progress('native',block='control',eid=e)
                    attempted(dest,complete,world,expert,k,e,dest,args.gpu)
                    torch.cuda.empty_cache()


if __name__=='__main__':main()
