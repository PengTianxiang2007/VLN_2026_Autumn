"""One observed outcome per handoff. Fitting never reads test or native scores."""
import argparse
import csv
from collections import Counter
from pathlib import Path
import fcntl
import os
from random import Random
import sys
import time

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = BASE.parents[2]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE = BASE/'run_20261226_44_reconsider'
sys.path.insert(0, str(BASE/'run_20261226_42_interface_train'))
import design as d
from design import digest, read, save, once, table, hash_json, utc, BLOCKS
from core import evo_boundary as rule
from paired import describe, compact

SALT='evo-input-60-v1'


def history_files():
    return d.names()+[ROOT/'core/evo_boundary.py', HERE/'positions.py', HERE/'train.py',
                     HERE/'start.sh', HERE/'test_boundary.py', HERE/'selection.csv', OUT/'manifest.json',
                     SOURCE/'summary.json', SOURCE/'paired.csv']


def signature():
    m=read(OUT/'manifest.json')
    assert digest(SOURCE/'summary.json')==m['source'] and digest(SOURCE/'paired.csv')==m['baseline']
    assert digest(OUT/'positions.json')==m['positions'] and digest(HERE/'selection.csv')==m['candidates']
    return dict(salt=SALT,seed=100,expert='streamvln',budget=500,blocks=BLOCKS,split='train',
                positions=m['positions'],observations='one terminal bit and logged assignment',
                code={str(p.relative_to(ROOT)):digest(p) for p in sorted(history_files())})


def seal():
    s=signature()
    once(HERE/'design.json',s)
    once(OUT/'G0.json', rule.empty())
    print(utc(),'design',digest(HERE/'design.json'))


def assignments(data,k,bank):
    labels=[]
    for i,r in enumerate(sorted((v for v in data if v['block']==k), key=d.order)):
        state=d.YAW[i%2]
        _,beta=d.keys(r,state)
        # Different salt from both the orientation and the yaw sign. One ticket per route.
        ticket=Random(f"{SALT}/{r['scene']}/{r['eid']}").randrange(6)
        arm,p6=rule.draw(bank,beta,first=k==0,ticket=ticket)
        labels.append(dict(stage=k,i=i,eid=r['eid'],state=state,angle=beta,
                           ticket=ticket,arm=arm,p6=p6))
    return dict(policy=hash_json(bank),labels=labels)


def task(q):
    return OUT/f"block{q['stage']}"/('episode-'+q['eid'])


def snapshot(bank):
    choices=rule.fit(bank)
    return dict(bank=bank,choices=choices,policy=hash_json(bank),
                pooled=rule.WARM if sum(bank)>0 else rule.COLD)


def release(bank,plan):
    """Update from feedback files alone. Require the completion marker of every planned task."""
    assert hash_json(bank)==plan['policy'] and plan['labels']
    stream=[]
    for a in plan['labels']:
        folder=task(a)
        assert (folder/'scored.json').is_file()
        o=read(folder/'feedback.json')
        assert o[:3]==[a['angle'],a['arm'],a['p6']] and len(o)==4
        stream.append(o)
    result=rule.update(bank,stream)
    return dict(previous=plan['policy'],feedback=hash_json(stream),n=len(stream),**snapshot(result))


def perform(world,expert,row,a,policy,gpu):
    folder=task(a)
    with d.claim(folder) as ok:
        if not ok:raise RuntimeError(f'Unexpected concurrent writer for {folder}')
        once(folder/'commit.json',dict(assignment=a,policy=policy))
        started=utc()
        q=d.roll(world(row['eid']),expert,row,a['state'],a['arm'])
        assert (q['arm'],q['angle'],q['seed'])==(a['arm'],a['angle'],100)
        once(folder/'feedback.json',[q['angle'],q['arm'],a['p6'],q['success']])
        save(folder/'scored.json',dict(gpu=gpu,pid=os.getpid(),started=started,ended=utc(),
             commit=digest(folder/'commit.json'),feedback=digest(folder/'feedback.json'),result=q))
        print('SCORED',a['stage'],row['eid'],flush=True)


def run(args):
    d.enter(HERE/'train.py',args)
    s=signature()
    assert s==read(HERE/'design.json') and args.sha==digest(HERE/'design.json')
    data=read(OUT/'positions.json')
    ids=[r['eid'] for r in data]
    assert len(set(ids))==len(ids)==read(OUT/'manifest.json')['n']
    d.freeze(OUT,history_files()+[HERE/'design.json'],
             dict(s,episodes=ids,seal=args.sha))
    with (OUT/'train.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with d.training_worlds(args,ids,OUT) as (world,expert,progress):
            import torch
            for k in range(BLOCKS):
                bank=read(OUT/f'G{k}.json')
                plan=assignments(data,k,bank)
                log=OUT/f'choices-{k}.json'
                if not log.exists():save(log,dict(plan,utc=utc()))
                assert read(log)==dict(plan,utc=read(log)['utc'])
                planned={q['eid']:q for q in plan['labels']}
                for r in data:
                    if r['block']!=k:continue
                    a=planned[r['eid']]
                    folder=task(a)
                    if (folder/'scored.json').exists():continue
                    progress('running',eid=a['eid'],block=k)
                    try:perform(world,expert,r,a,plan['policy'],args.gpu)
                    except Exception as ex:
                        folder.mkdir(exist_ok=True,parents=True)
                        save(folder/f'failure-{time.time_ns()}.json',dict(utc=utc(),error=repr(ex)[:600]))
                        raise
                    torch.cuda.empty_cache()
                state=release(bank,plan)
                out=OUT/f'update{k+1}.json'
                if not out.exists():save(out,dict(state,utc=utc()))
                assert read(out)==dict(state,utc=read(out)['utc'])
                once(OUT/f'G{k+1}.json',state['bank'])
                print('RELEASED',k+1,state['n'],state['choices'],flush=True)


def totals(rows):
    return dict(native=describe(rows,'native'),chosen=describe(rows,'chosen'),
                win=sum(q['chosen']>q['native'] for q in rows),
                loss=sum(q['chosen']<q['native'] for q in rows),
                allocation=dict(Counter(q['arm'] for q in rows)),
                moves=sum(q['moves'] for q in rows),seconds=sum(q['since_takeover'] for q in rows),
                experiments=sum(q['elapsed'] for q in rows),failed_attempts=sum(q['failures'] for q in rows))


def audit():
    assert signature()==read(HERE/'design.json')
    launch=read(OUT/'launch.json')
    assert launch['protocol']['seal']==digest(HERE/'design.json')
    assert all(digest(ROOT/p)==sha for p,sha in launch['snapshot'].items())
    data=read(OUT/'positions.json')
    assert launch['protocol']['episodes']==[q['eid'] for q in data]
    with (SOURCE/'paired.csv').open() as f:prior={q['eid']:q for q in csv.DictReader(f)}
    bank=rule.empty()
    rows=[]
    trace=[snapshot(bank)]
    timing=''
    for k in range(BLOCKS):
        assert read(OUT/f'G{k}.json')==bank
        plan=assignments(data,k,bank)
        log=read(OUT/f'choices-{k}.json')
        assert log==dict(plan,utc=log['utc']) and log['utc']>=timing
        rec=read(OUT/f'update{k+1}.json')
        assert rec==dict(release(bank,plan),utc=rec['utc'])
        timing=rec['utc']
        for a in plan['labels']:
            folder=task(a)
            s=read(folder/'scored.json')
            assert log['utc']<=s['started']<=s['ended']<=timing
            assert read(folder/'commit.json')==dict(assignment=a,policy=plan['policy'])
            assert s['commit']==digest(folder/'commit.json') and s['feedback']==digest(folder/'feedback.json')
            v=s['result']
            e=a['eid']
            orig=prior[e]
            assert int(orig['block'])==k and int(orig['seed'])==100
            assert (v['episode_id'],v['seed'],v['scene'],v['arm'],v['state'])==(e,100,orig['scene'],a['arm'],a['state'])
            beta=rule.sector(v['correction'])[1]
            assert beta==a['angle']==v['angle']
            assert read(folder/'feedback.json')==[beta,a['arm'],a['p6'],v['success']]
            assert v['moves']==len(v['correction'])==v['handback']-v['t']
            rows.append(dict(a,seed=100,scene=v['scene'],route=orig['route'],preferred=rule.fit(bank)[beta//15],
                native=int(orig['native']),native_spl=float(orig['native_spl']),
                chosen=v['success'],chosen_spl=v['spl'],takeovers=1,moves=v['moves'],total_moves=v['moves'],
                since_takeover=v['since_takeover'],elapsed=v['elapsed'],t=v['t'],handback=v['handback'],
                steps=v['handback']+len(v['actions']),failures=len(list(folder.glob('failure-*.json'))),
                sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None))
        bank=rec['bank']
        assert read(OUT/f'G{k+1}.json')==bank
        trace.append(rec)
    assert len(rows)==len({q['eid'] for q in rows})==len(data)
    results=dict(trace=trace,all=totals(rows),blocks=[totals([q for q in rows if q['stage']==k]) for k in range(BLOCKS)])
    table(HERE/'paired.csv',rows)
    once(HERE/'summary.json',results)
    once(HERE/'decisions.json',dict(sha=digest(HERE/'design.json'),angles=list(rule.ANGLES),
         choices=[t['choices'] for t in trace],pool=trace[-1]['pooled'],state=bank,policy=hash_json(bank)))
    for i,r in enumerate(trace):print('G',i,''.join('H' if k==rule.WARM else 'C' for k in r['choices']))
    for v in results['blocks']+[results['all']]:print(compact(v['native']),compact(v['chosen']),v['moves'])
    print(utc(),'final',digest(HERE/'decisions.json'))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=('seal','run','audit'))
    p.add_argument('--gpu',type=int)
    p.add_argument('--sha')
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    if args.command=='run':run(args)
    elif args.command=='seal':seal()
    else:audit()
