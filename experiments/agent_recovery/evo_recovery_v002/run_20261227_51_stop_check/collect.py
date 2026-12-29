"""Resident experiments with a single outcome channel and a separate diagnostic stage."""
import argparse
from collections import Counter
from contextlib import ExitStack
import fcntl
import os
import time
from prepare import BASE,HERE,ROOT,OUT,TEST,DEV,read_csv,digest
from policy import empty,decisions,pooled,explore,decide,update,feedback
from checker import run,reference
from core.evo_continuation.episode import hash_json
from scripts.evo_workers import enter,utc,freeze,claim,save,resident
from scripts.evo_train_env import training_worlds,drop_metrics,segment_only
from scripts.evo_episodes import read,once

STAGES=('train','open','r2r','rxr')
TRAIN='23e0cbd353583e262a421578b1145286ac017b9c7366330dcbef14e6c8aca001'
VALID='0f543a0c4a0ad547c43786bf42dca575c93221f547d8d16868de09ced5fa743e'


def cases(stage):
    train=stage=='train'
    path=HERE/'train.csv' if train else TEST/'partition.csv'
    assert digest(path)==(TRAIN if train else VALID)
    rows=[v for v in read_csv(path) if train or v['block']==stage]
    assert len(rows)==len(set(r['eid'] for r in rows))==(380 if train else 100)
    return rows


def check_files():
    files=[HERE/q for q in ('prepare.py','policy.py','checker.py','collect.py','score_check.py',
                              'test_check.py','start.sh','train.csv')]
    files.extend([DEV/'prepare_train.py',DEV/'partition.csv',TEST/'partition.csv',BASE/'paired.py',
                  BASE/'geometry.py',BASE/'run_20261226_24_rxr/split.py',
                  BASE/'run_20261226_05_transfer/partition.py', ROOT/'scripts/evo_workers.py',
                  ROOT/'scripts/evo_episodes.py',ROOT/'scripts/evo_train_env.py',
                  ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py',
                  ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py',
                  ROOT/'backbone/streamvln/config/vln_r2r.yaml',ROOT/'backbone/streamvln/config/vln_rxr.yaml',
                  ROOT/'backbone/streamvln/streamvln/rxr_dataset.py'])
    for d in ('evo_recovery','evo_handoff','evo_continuation'):
        files.extend((ROOT/'core'/d).glob('*.py'))
    return files,hash_json({str(f.relative_to(ROOT)):digest(f) for f in files})


def checkpoint(k):
    return OUT/'train'/f'G{k}.json'


def path(stage,eid):
    return OUT/stage/'episodes'/('episode-'+eid)


def signals(rows):
    events=[]
    for q in rows:
        event=read(path('train',q['eid'])/'terminal.json')
        if event is not None:events.append(event)
    return events


def publish(k,rows):
    with (OUT/'train/update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if checkpoint(k+1).is_file():return True
        assert len(rows)==95 and all(int(r['block'])==k for r in rows)
        if not all((path('train',r['eid'])/'scored.json').is_file() for r in rows):return False
        events=signals(rows)
        old=read(checkpoint(k))
        new=update(old,events)
        info=dict(utc=utc(),k=k,policy=decisions(new),pooled=pooled(new),before=hash_json(old),after=hash_json(new),
                  events=Counter(q['context']+'/'+q['choice'] for q in events),signal=hash_json(events))
        save(OUT/'train'/f'update{k+1}.json',info)
        save(checkpoint(k+1),new)
        print('FROZEN',k+1,info['policy'],info['events'],flush=True)
        return True


def validate(row,bank,s,stage):
    lock=s['lock']
    fs=stage=='train'
    assert fs==s['training'] and lock['policy']==hash_json(bank)
    assert lock['flip']==(fs and explore(int(row['block']),row['scene'],row['eid']))
    assert lock['choice']==decide(bank,lock['context'],lock['disagree'],lock['flip'])
    assert lock['t']==len(lock['prefix']) and 'S' not in lock['prefix']
    if lock['reason']=='checked':
        assert lock['stop_source']=='native'
        assert len(lock['slots'])==8 and lock['slots'][-1]<lock['t']
        assert lock['disagree']==(not lock['probe'].startswith('S'))
        assert 0<lock['t']<499
    else:assert not lock['disagree'] and not lock['slots']
    if lock['reason']!='cap':
        assert lock['context']==('current' if lock['issued']==lock['t'] else 'queued')
        assert 0<=lock['issued']<=lock['t']
        assert lock['original_block'][:lock['t']-lock['issued']+1]==lock['prefix'][lock['issued']:]+'S'
    assert list(s['outcomes'])[0]==lock['choice']
    assert len(s['outcomes'])==1+int(not fs and lock['disagree'])
    for k,q in s['outcomes'].items():
        assert q['episode_id']==row['eid'] and q['scene']==row['scene']
        assert q['actions'].startswith(lock['prefix']) and len(q['actions'])==q['steps']<=500
        assert q['success'] in (0,1) and 0<=q['spl']<=q['success']+1.e-6
        assert 'S' not in q['actions'][:-1]
        if k=='stop':assert q['actions']==lock['prefix']+('' if lock['reason']=='cap' else 'S')
        else:
            assert k=='continue' and lock['disagree']
            assert q['actions'][lock['t']]==lock['probe'][0]!='S'


def work(rows,stage,world,expert,progress,bank,gpu):
    import torch
    train=stage=='train'
    for row in rows:
        e=row['eid']
        dest=path(stage,e)
        if (dest/'scored.json').is_file():continue
        with claim(dest) as ok:
            if not ok:continue
            flip=train and explore(int(row['block']),row['scene'],e)
            mark=utc()
            progress('running',eid=e,block=row['block'],stage=stage)
            start=time.perf_counter()
            try:
                s=run(world(e),expert,bank,flip,lambda q:once(dest/'commit.json',q),training=train,
                      send=lambda ev:once(dest/'terminal.json',ev))
                s.update(seed=100,eid=e,gpu=gpu,stage=stage,block=row['block'],pid=os.getpid(),started=mark,ended=utc())
                validate(row,bank,s,stage)
                assert read(dest/'commit.json')==s['lock']
                save(dest/'scored.json',s)
                print('SCORED',stage,e,flush=True)
            except Exception as ex:
                save(dest/f'failure-{time.time_ns()}.json',dict(utc=utc(),seconds=time.perf_counter()-start,error=repr(ex)[:700]))
                raise
            torch.cuda.empty_cache()


def training_controls(rows,world,progress):
    assert checkpoint(4).is_file()
    for row in rows:
        e=row['eid']
        src=path('train',e)
        if read(src/'commit.json')['choice']=='stop':continue
        dst=src/'reference'
        with claim(dst) as ok:
            if not ok:continue
            progress('native',eid=e)
            rec=read(src/'scored.json')
            start=time.perf_counter()
            try:
                result=reference(world(e),rec)
                save(dst/'scored.json',result)
                print('REFERENCE',e,flush=True)
            except Exception as ex:
                save(dst/f'failure-{time.time_ns()}.json',dict(utc=utc(),seconds=time.perf_counter()-start,error=repr(ex)[:700]))
                raise


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--stage',choices=STAGES,default='train')
    cli.add_argument('--gpu',type=int)
    cli.add_argument('--seal')
    cli.add_argument('--state')
    cli.add_argument('--worker',action='store_true')
    cli.set_defaults(expert='streamvln')
    args=cli.parse_args()
    files,fp=check_files()
    if args.gpu is None:
        print(fp,{k:len(cases(k)) for k in STAGES})
        return
    enter(HERE/'collect.py',args)
    stage=args.stage
    train=stage=='train'
    dest=OUT/stage
    rows=cases(stage)
    ids=[r['eid'] for r in rows]
    assert args.seal==fp
    bank=empty()
    if not train:
        assert (TEST/'summary.json').is_file()
        assert digest(checkpoint(4))==args.state
        assert read(OUT/'train/launch.json')['protocol']['seal']==fp
        bank=read(checkpoint(4))
        files.append(checkpoint(4))
    freeze(dest,files,dict(expert=args.expert,budget=500,seed=100,stage=stage,seal=fp,
                           episodes=ids,initial=hash_json(bank),state=bank))
    if train:
        with (dest/'update.lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            once(checkpoint(0),empty())
        with training_worlds(args,ids,dest) as (world,expert,progress):
            for k in range(4):
                if checkpoint(k+1).exists():continue
                subset=[r for r in rows if int(r['block'])==k]
                bank=read(checkpoint(k))
                while True:
                    work(subset,stage,world,expert,progress,bank,args.gpu)
                    if publish(k,subset):break
                    progress('waiting_for_block',block=k)
                    time.sleep(6)
            training_controls(rows,world,progress)
    else:
        benchmark='opennav100' if stage=='open' else stage
        with ExitStack() as stack:
            with segment_only():
                world,expert,progress=stack.enter_context(resident(args,ids,dest,benchmark=benchmark))
            drop_metrics(expert)
            work(rows,stage,world,expert,progress,bank,args.gpu)


if __name__=='__main__':main()
