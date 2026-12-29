"""One resident expert per card, shared local sub-instruction reader. Update only after completed development blocks."""
import argparse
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
from core.evo_bridge.agent import Bridge
from core.evo_bridge.choice import evidence,update,fixed
from core.evo_bridge.reader import connect
ADAPTER=ROOT/'experiments/deviation_progress/opennav100/run_20261215_moon_mia_01'
from core.evo_continuation.episode import hash_json
from scripts.evo_workers import enter,resident,claim,freeze,digest,save,utc
from core.paths import resource_root

PREVIOUS=HERE.parent/'run_20261226_02_reentry/run.py'
spec=importlib.util.spec_from_file_location('prior_archive',PREVIOUS)
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)

STAGES=('first','second','open','transfer','holdout')
PARTITION='c0fd5beefc5aac3e49ce17cb0b70b32fbdd291d72074c01aae2f55df7ae092c0'


def read(p):return json.loads(p.read_bytes())


def groups():
    assert digest(HERE/'partition.csv')==PARTITION
    with (HERE/'partition.csv').open() as f:rows=list(csv.DictReader(f))
    blocks=[[r['eid'] for r in rows if r['stage']==stage] for stage in STAGES]
    assert list(map(len,blocks))==[48,49,100,100,100] and len(set(sum(blocks,[])))==397
    return blocks


def path(k,eid):return OUT/STAGES[k]/('episode-'+eid)


def checkpoint(k):return OUT/f'G{min(k,2)}.json'


def scores(k,ids):
    files=[path(k,e)/'scored.json' for e in ids]
    return [read(f) for f in files] if all(f.is_file() for f in files) else None


def transition(k,blocks,bank):
    if k not in (0,1):raise ValueError('Training blocks only')
    with (OUT/'update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        target=checkpoint(k+1)
        if target.is_file():return True
        rows=scores(k,blocks[k])
        if rows is None:return False
        assert all(s['policy_digest']==hash_json(bank) and s['block']==STAGES[k] for s in rows)
        pairs=[evidence(s) for s in rows if s['context']]
        new=update(bank,pairs)
        if k==1:
            data=scores(0,blocks[0])+rows
            all_pairs=[evidence(s) for s in data if s['context']]
            assert new==update({},all_pairs)
            save(OUT/'controls.json',dict(policy=hash_json(new),fixed=fixed(all_pairs),
                terminal=update({},all_pairs,'terminal'),local=update({},all_pairs,'local'),
                dev=[s['eid'] for s in data],utc=utc()))
        save(OUT/f'update{k+1}.json',dict(previous=hash_json(bank),current=hash_json(new),
             n=len(rows),paired=len(pairs),utc=utc()))
        save(target,new)
        return True


def evaluate(world,expert,judge,bank,k,eid,folder,gpu):
    start=time.perf_counter()
    mark=utc()
    with tempfile.TemporaryDirectory(prefix='evo-bridge-',dir='/tmp') as td:
        temp=Path(td)
        try:
            s=Bridge(temp,world(eid),expert,judge).run(bank,matched=True)
            assert list(s['outcomes'])[0]==s['choice'] and set(s['outcomes'])==set(s['available'])
            assert s['policy_digest']==hash_json(bank) and s['seed']==100 and 'A' in s['outcomes']
            for arm,v in s['outcomes'].items():
                assert v['episode_id']==eid and v['steps']==len(v['actions'])<=500
                assert v['actions'].startswith(s['prefix_actions']) and 'S' not in v['actions'][:-1]
                assert v['success'] in (0,1) and 0<=v['spl']<=v['success']+1e-6
                assert 0<=v['moves']<=52 and (v['moves']>0)==(arm in ('H','P'))
            if 'P' in s['outcomes']:
                p,h=[s['outcomes'][key] for key in ('P','H')]
                assert p['handback']==h['handback'] and p['gap']==h['gap']
                assert p['actions'][:p['handback']]==h['actions'][:h['handback']]
                assert bool(h['slots'])==(h['gap']<=25.)
                if not h['slots']:assert p['actions']==h['actions']
        finally:
            archive=prior.archive(temp,folder)
    s.update(archive=archive,eid=eid,block=STAGES[k],pid=os.getpid(),gpu=gpu,started=mark,ended=utc(),
             experiment_seconds=time.perf_counter()-start)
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
    files=[HERE/s for s in ('split.py','partition.csv','run.py','start.sh','serve.sh','report.py','geometry_audit.py')]
    files+=[PREVIOUS,ROOT/'scripts/evo_mia.py',ROOT/'tests/test_evo_bridge.py',
            ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    files+=[ADAPTER/s for s in ('env.sh','prepare.py','replay.py','upstream.sha256','weights.json')]
    for d in ['evo_continuation','evo_handoff','evo_bridge']:files+=list((ROOT/'core'/d).glob('*.py'))
    upstream=resource_root()/'software/opennav-judges'
    code={p.name:digest(p) for p in sorted(upstream.glob('mia*.py'))}
    assert 'mia_eval_m1_static_qa.py' in code
    freeze(OUT,files,dict(blocks=blocks,seed=100,budget=500,expert=args.expert,benchmark='r2r',
            judge='Route2Step MIA',judge_seed=100,source=code,external_limit=52,opportunities=1))
    if not checkpoint(0).is_file():save(checkpoint(0),{})
    judge=connect(args.reader_dir)
    assert judge.info['script']==digest(ROOT/'scripts/evo_mia.py')
    assert judge.info['replay']==digest(ADAPTER/'replay.py')
    with resident(args,sum(blocks,[]),OUT,benchmark='r2r') as (make_world,expert,progress):
        import torch
        for k,ids in enumerate(blocks):
            bank=read(checkpoint(k))
            if k>=2:
                controls=read(OUT/'controls.json')
                assert controls['policy']==hash_json(bank) and not set(ids)&set(controls['dev'])
            while True:
                for eid in ids:
                    folder=path(k,eid)
                    if (folder/'scored.json').is_file():continue
                    with claim(folder) as ok:
                        if not ok:continue
                        if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Repeated failure')
                        progress('running',eid=eid,block=STAGES[k],judge=judge.info,policy=hash_json(bank))
                        try:evaluate(make_world,expert,judge,bank,k,eid,folder,args.gpu)
                        except Exception as ex:
                            save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(error=repr(ex)[:500],utc=utc()))
                            raise
                        torch.cuda.empty_cache()
                if k>=2 or transition(k,blocks,bank):break
                progress('waiting_for_block',block=STAGES[k])
                time.sleep(10)


if __name__=='__main__':main()
