"""One real path per episode. A block transition reads action-only records, never task rewards."""
import argparse
from collections import Counter
import csv
import fcntl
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
sys.path.insert(0,str(ROOT))
from core.evo_turnback.arc import empty,threshold,update,experience,stop_turn
from core.evo_turnback.controller import Turnback,feedback
from core.evo_resume.judge import FrozenJudge,ADAPTER
from core.evo_continuation.episode import hash_json
from scripts.evo_workers import enter,resident,claim,freeze,digest,save,utc
from core.paths import resource_root

PREVIOUS=HERE.parent/'run_20261226_02_reentry/run.py'
spec=importlib.util.spec_from_file_location('arc_archive',PREVIOUS)
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
SHA='48c250fcd23c439add1a207dd0b07541134a182c9ef746bb4c12285d08ae5c21'


def read(p):return json.loads(p.read_bytes())


def groups():
    assert digest(HERE/'partition.csv')==SHA
    with (HERE/'partition.csv').open() as f:r=list(csv.DictReader(f))
    blocks=[[q['eid'] for q in r if int(q['block'])==k] for k in range(4)]
    assert list(map(len,blocks))==[46,46,46,45] and len(set(sum(blocks,[])))==183
    return blocks


def path(k,eid):return OUT/f'round{k}'/('episode-'+eid)


def checkpoint(k):return OUT/f'G{k}.json'


def experiences(k,ids):
    rows=[read(path(k,e)/'actions_only.json') for e in ids]
    assert all(not r or (set(r)=={'correction','after'} and 1<=len(r['after'])<=32
               and 'F' in r['correction'] and len(r['correction'])<=52) for r in rows)
    return [experience(**r) for r in rows if r]


def transition(k,blocks,bank):
    with (OUT/'update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if checkpoint(k+1).is_file():return True
        ids=blocks[k]
        if not all((path(k,e)/'scored.json').is_file() for e in ids):return False
        rows=experiences(k,ids)
        after=update(bank,rows)
        all_rows=[x for i in range(k+1) for x in experiences(i,blocks[i])]
        assert after==update(empty(),all_rows)
        save(OUT/f'update{k+1}.json',dict(utc=utc(),before=hash_json(bank),after=hash_json(after),
           routes=len(ids),events=Counter(v for _,v in rows),cumulative=Counter(v for _,v in all_rows),
           previous=threshold(bank),chosen=threshold(after),log=hash_json(all_rows)))
        save(checkpoint(k+1),after)
        print('FROZEN',k+1,threshold(after),Counter(v for _,v in rows),flush=True)
        return True


def evaluate(world,expert,judge,bank,k,eid,folder,gpu):
    mark=utc()
    start=time.perf_counter()
    def commit(c):
        p=folder/'commit.json'
        if p.exists():assert c==read(p)
        else:save(p,c)
    with tempfile.TemporaryDirectory(prefix='evo-arc-',dir='/tmp') as td:
        temp=Path(td)
        try:
            s=Turnback(temp,world(eid),expert,judge).run(bank,commit=commit)
            assert list(s['outcomes'])==['live'] and not s['aliases'] and s['policy']==hash_json(bank)
            assert s['seed']==100 and s['angle']==threshold(bank)
            q=s['outcomes']['live']
            assert q['episode_id']==eid and q['steps']==len(q['actions'])<=500
            assert q['actions'].startswith(s['prefix_actions']) and 'S' not in q['actions'][:-1]
            assert q['success'] in (0,1) and 0<=q['spl']<=q['success']+1e-6
            assert 0<=q['moves']<=52 and (q['moves']>0)==(s['b'] is not None)
            assert s['alarm']==(folder/'commit.json').is_file()
            if s['alarm']:
                assert s['checks'][-1]['alarm'] and s['t']+q['moves']==q['handback']
                assert read(folder/'commit.json')['policy']==hash_json(bank)
            if q['moves']:
                assert stop_turn(s['rewind'],s['angle'])==s['plan']==q['actions'][s['t']:q['handback']]
                assert len(q['slots'])==8 and max(q['slots'])<s['b']<s['t']
        finally:
            archive=prior.archive(temp,folder)
    save(folder/'actions_only.json',feedback(s))
    s.update(archive=archive,eid=eid,block=k,pid=os.getpid(),gpu=gpu,started=mark,ended=utc(),
             experiment_seconds=time.perf_counter()-start)
    save(folder/'scored.json',s)
    print('SCORED',k,eid,flush=True)


def resources():
    files=[PREVIOUS,ROOT/'scripts/evo_moon.py',ROOT/'tests/test_evo_arc.py',ROOT/'tests/test_evo_turnback_controller.py',
         ROOT/'tests/test_evo_resume.py',ROOT/'tests/test_evo_continuation.py',
         ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    files+=[ADAPTER/s for s in ('env.sh','prepare.py','replay.py','upstream.sha256','weights.json')]
    files+=[ROOT/'core/evo_turnback'/s for s in ('__init__.py','revisit.py','arc.py','controller.py')]
    for d in ['evo_continuation','evo_handoff','evo_resume']:files+=list((ROOT/'core'/d).glob('*.py'))
    upstream=resource_root()/'software/opennav-judges/moon'
    code={str(x.relative_to(upstream)):digest(x) for x in sorted(upstream.rglob('*.py'))}
    assert 'monitor/score.py' in code
    return files,code


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'online.py',args)
    blocks=groups()
    files,code=resources()
    files+=[HERE/s for s in ('split.py','partition.csv','online.py','start.sh')]
    files+=[HERE.parent/'run_20261226_05_transfer/partition.py']
    freeze(OUT,files,dict(blocks=blocks,seed=100,budget=500,expert=args.expert,benchmark='r2r',
         judge='MOON Judge 1500',tau=2.54,window=3,source=code,external_limit=52,opportunities=1,
         alternatives=False,observation=32,policy='angular threshold'))
    if not checkpoint(0).is_file():save(checkpoint(0),empty())
    log=OUT/f'judge-{args.gpu}-{os.getpid()}.log'
    with resident(args,sum(blocks,[]),OUT,benchmark='r2r') as (make_world,expert,progress):
        import torch
        progress('loading_judge')
        with FrozenJudge(log) as judge:
            print('RESIDENT',judge.info,flush=True)
            for k,ids in enumerate(blocks):
                bank=read(checkpoint(k))
                if checkpoint(k+1).is_file():continue
                while True:
                    for e in ids:
                        folder=path(k,e)
                        if (folder/'scored.json').is_file():continue
                        with claim(folder) as ok:
                            if not ok:continue
                            if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Repeated failure')
                            progress('running',eid=e,block=f'round{k}',judge=judge.info,policy=hash_json(bank))
                            try:evaluate(make_world,expert,judge,bank,k,e,folder,args.gpu)
                            except Exception as ex:
                                save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(error=repr(ex)[:500],utc=utc()))
                                raise
                            torch.cuda.empty_cache()
                    if transition(k,blocks,bank):break
                    progress('waiting_for_block',block=f'round{k}')
                    time.sleep(7)
            print('JUDGE_PEAK_MIB',judge.peak,flush=True)


if __name__=='__main__':main()
