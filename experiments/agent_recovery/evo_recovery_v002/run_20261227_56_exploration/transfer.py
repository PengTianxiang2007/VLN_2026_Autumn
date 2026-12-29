"""Bind #56 to a single command per #36 task using pre-intervention records only."""
from contextlib import ExitStack
import argparse
from collections import Counter
import os
from explore import (OUT,ROOT,HERE,PRIOR,KEYS,read,digest,once,save,freeze,claim,utc,
    enter,run_one,hash_json,threshold,train,state,fixed)
from core.evo_turnback.controller import action
from scripts.evo_workers import resident
from scripts.evo_train_env import segment_only,drop_metrics

RESULT=OUT/'held'
ASSIGN=RESULT/'assignment.json'
SRC=['transfer.py','measure.py','audit_exploration.py','test_transfer.py','held.sh']
SPEC=HERE/'transfer_design.json'


def design():
    return dict(population=fixed.MANIFEST,prior=PRIOR,allocation=digest(OUT/'design.json'),
          code={name:digest(HERE/name) for name in SRC},reference={'live':60,**fixed.CONTROLS},
          primary='r2r',base='live',endpoint='success',direction='two-sided',by='scene',seed=100)


def choose(c,theta):
    """The first execution of an identical command in #36 can be reused exactly."""
    if c is None:return dict(plan='A',source='live')
    assert set(c)==KEYS and action(c['whole'],60)==c['plan']
    candidates={'live':60,**fixed.CONTROLS}
    cmd=action(c['whole'],theta)
    for a,rule in candidates.items():
        if action(c['whole'],rule)==cmd:return dict(plan=cmd,source=a)
    return dict(plan=cmd,source='fresh')


def manifest():
    assert design()==read(SPEC)
    s=read(OUT/'sealed.json')
    theta=threshold(read(state(4)))
    assert s['policy']==digest(state(4)) and theta==s['theta']
    assert digest(train.checkpoint(4))==PRIOR and threshold(read(train.checkpoint(4)))==60
    tasks={}
    for row in fixed.rows():
        stage,e=row['block'],row['eid']
        r=fixed.folder(stage,e)
        assert (r/'scored.json').is_file(),'Do not open partial #36 data'
        file=r/'commit.json'
        c=read(file) if file.is_file() else None
        if c:assert c['policy']==hash_json(read(train.checkpoint(4)))
        pick=choose(c,theta)
        tasks.setdefault(stage,{})[e]=dict(pick,pre=hash_json(c))
    assert set(tasks)==set(fixed.SPLITS) and all(len(g)==100 for g in tasks.values())
    return dict(policy=s['policy'],theta=theta,design=digest(SPEC),tasks=tasks)


def folder(stage,e):return RESULT/stage/f'episode-{e}'


def run(a):
    enter(HERE/'transfer.py',a)
    assert a.sha==digest(ASSIGN) and read(ASSIGN)==manifest()
    stage=a.stage
    ids=[e for e,v in read(ASSIGN)['tasks'][stage].items() if v['source']=='fresh']
    if not ids:return
    dest=RESULT/stage
    policy=read(state(4))
    log=read(fixed.OUT/stage/'launch.json')
    files,code=train.base.resources()
    assert code==log['protocol']['source']
    for name,f in log['snapshot'].items():
        assert digest(ROOT/name)==f
        files.append(ROOT/name)
    files+=[HERE/name for name in SRC]+[SPEC,state(4),ASSIGN,HERE/'explore.py']
    benchmark='opennav100' if stage=='open' else stage
    freeze(dest,files,dict(ids=ids,stage=stage,expert='streamvln',budget=500,seed=100,
                      decisions=a.sha,policy=digest(state(4)),source=code,benchmark=benchmark))
    with ExitStack() as stack:
        with segment_only():
            world,expert,progress=stack.enter_context(resident(a,ids,dest,benchmark=benchmark))
        drop_metrics(expert)
        judge=stack.enter_context(train.FrozenJudge(dest/f'judge-{a.gpu}-{os.getpid()}.log'))
        import torch
        for e in ids:
            path=folder(stage,e)
            with claim(path) as ok:
                if not ok:continue
                progress('running',block=stage,eid=e,judge=judge.info,policy=hash_json(policy))
                train.attempted(path,run_one,world,expert,judge,policy,stage,e,path,a.gpu)
                torch.cuda.empty_cache()
        print('JUDGE_PEAK_MIB',judge.peak,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['design','seal','run'])
    p.add_argument('--sha')
    p.add_argument('--gpu',type=int)
    p.add_argument('--worker',action='store_true')
    p.add_argument('--stage',choices=fixed.SPLITS)
    p.set_defaults(expert='streamvln')
    a=p.parse_args()
    if a.mode=='design':
        if not SPEC.exists():assert not (fixed.HERE/'summary.json').exists() and not state(4).exists()
        once(SPEC,design())
        print('DESIGN',digest(SPEC))
    elif a.mode=='seal':
        assert digest(SPEC)==a.sha
        RESULT.mkdir(exist_ok=True)
        d=manifest()
        once(ASSIGN,d)
        if not (RESULT/'published.json').exists():
            save(RESULT/'published.json',dict(utc=utc(),sha=digest(ASSIGN)))
        assert read(RESULT/'published.json')['sha']==digest(ASSIGN)
        print('G4',d['theta'],'SHA',digest(ASSIGN))
        for s,b in d['tasks'].items():print(s,Counter(v['source'] for v in b.values()))
    else:
        assert a.gpu is not None and a.stage is not None
        run(a)
