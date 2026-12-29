"""One change to #35. Randomize the action used to collect one observation per task."""
import argparse
from collections import Counter
from contextlib import ExitStack
import os
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'run_20261226_36_frozen'))
import fixed
from fixed import ROOT,train,digest,read,threshold,empty,update
from scripts.evo_episodes import once,run_one
from scripts.evo_workers import enter,freeze,claim,utc,save
from core.evo_turnback.arc import EPS,experience,stop_turn
from core.evo_continuation.episode import hash_json

OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PRIOR='0b9cbdfec9a32a1a060d8f83f89798847645f885e9e5efc89671aa97fa6bbdba'
KEYS={'t','b','prefix','whole','plan','policy','pending'}


def sample(rows):
    """Consume exactly one draw per rank, including those in the first block."""
    rng=random.Random(100)
    draws=[rng.randrange(3) for _ in range(len(rows))]
    assert sorted(int(r['rank']) for r in rows)==list(range(len(rows)))
    assert all(int(r['rank'])//train.N==int(r['block']) for r in rows)
    return {r['eid']:int(r['block'])>0 and draws[int(r['rank'])]==0 for r in rows}


def prepare():
    assert digest(train.checkpoint(train.K))==PRIOR
    assert digest(fixed.HERE/'partition.csv')==fixed.MANIFEST
    prior=read(train.OUT/'launch.json')
    rows=train.rows()
    draws=sample(rows)
    groups=train.groups()
    assert prior['protocol']['groups']==groups
    # Read only pre-intervention information. No final labels or post-intervention trajectories.
    alarms=[]
    for k,ids in enumerate(groups):
        bank=read(train.checkpoint(k))
        used={}
        for file in sorted((train.OUT/f'round{k}').glob('episode-*/commit.json')):
            eid=file.parent.name.split('-')[1]
            c=read(file)
            assert set(c)==KEYS and c['policy']==hash_json(bank) and eid in ids
            assert (c['b'] is not None)==bool(c['whole'])
            assert (stop_turn(c['whole'],threshold(bank)) if c['whole'] else 'D')==c['plan']
            used[eid]=c
        alarms.append(used)
    assert sum(map(len,alarms))==202 and sum(bool(c['whole']) for a in alarms for c in a.values())==175
    return dict(prior=PRIOR,prior_code=digest(train.OUT/'launch.json'),seed=100,groups=groups,
                split=train.PART,explore=draws,alarms=alarms,reference=fixed.MANIFEST)


def target(k,e):return OUT/f'round{k}/episode-{e}'
def state(k):return OUT/f'G{k}.json'


def assign(used,explore,bank):
    theta=0 if explore else threshold(bank)
    whole=used['whole'] if used else ''
    old=used['plan'] if used else 'A'
    cmd=stop_turn(whole,theta) if whole else old
    return dict(explore=explore,theta=theta,old=old,plan=cmd,new=old!=cmd)


def block_plan(d,k,bank):
    jobs={e:assign(d['alarms'][k].get(e),d['explore'][e],bank) for e in d['groups'][k]}
    return dict(bank=hash_json(bank),k=k,greedy=threshold(bank),jobs=jobs)


def trace(d,k,plan):
    """Only the selected observation can be read. Drift never changes the assignment."""
    fresh=[]
    for e,r in plan['jobs'].items():
        pre=d['alarms'][k].get(e)
        if not pre or not pre['whole']:
            assert not r['new'] and r['plan'] in ('A','D')
            continue
        folder=target(k,e) if r['new'] else train.path(k,e)
        drift=[]
        if r['new']:
            assert (folder/'scored.json').is_file()
            f=folder/'commit.json'
            now=read(f) if f.is_file() else {}
            drift=[s for s in ('t','b','prefix','whole','pending') if s not in now or now[s]!=pre[s]]
            if now:
                assert now['policy']==(hash_json(empty()) if r['explore'] else plan['bank'])
                if not drift:assert now['plan']==r['plan']
            cmd=now.get('plan','A')
        else:
            assert pre==read(folder/'commit.json') and pre['plan']==r['plan']
            cmd=r['plan']
        v=read(folder/'actions_only.json')
        if v is None:
            assert cmd in ('A','D') and drift
            alpha,label=None,'missing'
        else:
            assert set(v)=={'correction','after'} and v['correction']==cmd and 'F' in cmd
            assert len(cmd)<=52 and 1<=len(v['after'])<=32
            alpha,label=experience(**v)
        valid=label in ('revisit','away')
        fresh.append(dict(eid=e,actual=cmd,drift=drift,signal=hash_json(v),alpha=alpha,label=label,
                          lower=valid and alpha+EPS<plan['greedy'],below60=valid and alpha+EPS<60))
    return fresh


def summarize(plan,observed,bank):
    rows=[(t['alpha'],t['label']) for t in observed if t['label']!='missing']
    new=update(bank,rows)
    src=plan['greedy']
    at=lambda b:([0]+b)[src//15]
    movement=sum((1 if v['label']=='revisit' else -1) for v in observed if v['lower'])
    assert movement==at(new)-at(bank)
    return dict(block=plan['k'],theta=src,selected=threshold(new),n=len(plan['jobs']),
        random=sum(r['explore'] for r in plan['jobs'].values()),
        new=sum(r['new'] for r in plan['jobs'].values()),drift=sum(bool(v['drift']) for v in observed),
        labels=Counter(t['label'] for t in observed),physical=len(rows),below=sum(t['lower'] for t in observed),
        below60=sum(t['below60'] for t in observed),delta=movement,before=hash_json(bank),after=hash_json(new),
        plan=hash_json(plan),log=hash_json(observed)),new


def roll(d,execute=None,verify=False):
    bank=empty()
    if not verify:once(state(0),bank)
    stats=[]
    for k in range(train.K):
        assert bank==read(state(k))
        plan=block_plan(d,k,bank)
        f=OUT/f'plan{k}.json'
        if not verify:once(f,plan)
        assert read(f)==plan
        todo=[e for e,j in plan['jobs'].items() if j['new'] and not (target(k,e)/'scored.json').exists()]
        if todo and not execute:
            assert not verify
            print('PENDING',k,plan['greedy'],len(todo),flush=True)
            break
        for e in todo:
            execute(k,e,empty() if plan['jobs'][e]['explore'] else bank)
        observed=trace(d,k,plan)
        info,bank=summarize(plan,observed,bank)
        if k==0:assert bank==read(train.checkpoint(1))
        for file,item in ((OUT/f'trace{k}.json',observed),(OUT/f'update{k+1}.json',info),(state(k+1),bank)):
            if not verify:once(file,item)
            assert read(file)==item
        stats.append(info)
        print('G',k+1,info['selected'],'new',info['new'],'lower',info['below'],info['labels'],
              'drift',info['drift'],digest(state(k+1)),flush=True)
    if len(stats)==train.K:
        f=OUT/'sealed.json'
        info=dict(policy=digest(state(train.K)),theta=threshold(bank),
                  design=digest(OUT/'design.json'),evidence=hash_json(stats))
        if not f.is_file() and not verify:save(f,dict(info,utc=utc()))
        assert read(f)==dict(info,utc=read(f)['utc'])
    return stats


def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['seal','train','verify'])
    p.add_argument('--gpu',type=int)
    p.add_argument('--worker',action='store_true')
    p.add_argument('--design')
    p.set_defaults(expert='streamvln')
    a=p.parse_args()
    if a.mode=='train':
        assert a.gpu is not None
        enter(HERE/'explore.py',a)
    d=prepare()
    if a.mode=='seal':
        OUT.mkdir(parents=True,exist_ok=True)
        once(OUT/'design.json',d)
        print('DESIGN',digest(OUT/'design.json'),sum(d['explore'].values()),flush=True)
    else:
        assert d==read(OUT/'design.json') and a.design==digest(OUT/'design.json')
    if a.mode=='verify':
        roll(d,verify=True)
        return
    files,code=train.base.resources()
    prior=read(train.OUT/'launch.json')
    assert prior['protocol']['source']==code
    for name,sha in prior['snapshot'].items():assert digest(ROOT/name)==sha,name
    files+=[ROOT/name for name in prior['snapshot']]
    files+=[HERE/n for n in ('explore.py','test_explore.py','start.sh')]
    files+=[fixed.HERE/'fixed.py',fixed.HERE/'partition.csv',OUT/'design.json']
    freeze(OUT,files,dict(prior=PRIOR,design=digest(OUT/'design.json'),seed=100,
          split=train.PART,reference=fixed.MANIFEST,source=code,randomization='randrange(3)==0, blocks 2-4'))
    if a.mode=='seal':
        roll(d)
        return
    ids=[e for k,b in enumerate(d['alarms']) for e,v in b.items() if v['whole']]
    with ExitStack() as stack:
        world,expert,progress=stack.enter_context(train.training_worlds(a,ids,OUT))
        progress('loading_judge')
        judge=stack.enter_context(train.FrozenJudge(OUT/f'judge-{a.gpu}-{os.getpid()}.log'))
        print('RESIDENT',judge.info,flush=True)
        import torch
        def execute(k,e,policy):
            dest=target(k,e)
            with claim(dest) as ok:
                if not ok:raise RuntimeError('Use one worker for this small intervention.')
                progress('running',block=f'round{k}',eid=e,judge=judge.info,policy=hash_json(policy))
                train.attempted(dest,run_one,world,expert,judge,policy,k,e,dest,a.gpu)
                torch.cuda.empty_cache()
        roll(d,execute)
        print('JUDGE_PEAK_MIB',judge.peak,flush=True)


if __name__=='__main__':main()
