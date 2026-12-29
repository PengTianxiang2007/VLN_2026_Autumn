"""Read-only deployment of the transfer checkpoint on OpenNav-100."""
import argparse
import os
from pathlib import Path
import sys
import time
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE=HERE.parent/'run_20261226_05_transfer'
sys.path.insert(0,str(SOURCE))
import run as train
import report as score
from scripts.evo_workers import enter,resident,freeze,claim,save,utc
from core.evo_recovery.m192_client import LocalReader
from core.evo_continuation.episode import hash_json


def locked_policy():
    ids=sum(train.prior.groups(),[])
    blocks=train.groups()
    assert len(ids)==len(set(ids))==100 and not set(ids)&set(sum(blocks,[]))
    if not train.checkpoint(2).exists():raise RuntimeError('wait for the pre-registered end of development')
    chunks=score.load_records(blocks=blocks[:2],stages=train.STAGES[:2])
    assert list(map(len,chunks))==[48,49]
    controls=score.replay_updates(chunks)
    policy=train.read(train.checkpoint(2))
    assert controls and hash_json(policy)==controls['policy']
    return ids,controls,policy


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--reader-dir',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run_open.py',args)
    ids,controls,policy=locked_policy()
    files=[HERE/'run_open.py',HERE/'start.sh',HERE/'report_open.py',SOURCE/'run.py',SOURCE/'report.py',
            SOURCE/'partition.csv',SOURCE/'partition.py',SOURCE/'development.txt',SOURCE/'holdout.txt',
            train.checkpoint(2),train.OUT/'controls.json',train.WATCH/'run.py',train.WATCH/'serve.py',
            HERE.parent/'paired.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ('evo_continuation','evo_handoff'):files+=list((ROOT/'core'/d).glob('*.py'))
    freeze(OUT,files,dict(ids=ids,seed=100,budget=500,expert=args.expert,benchmark='opennav100',
        reader='Qwen3.8-27B-FP8',supervisor_seed=2,external_limit=64,opportunities_per_task=1,
        policy=controls['policy'],development_ids=controls['development_ids'],updates=False))
    port=train.prior.wait_port(Path(args.reader_dir))
    client=str(ROOT.parents[2]/'envs/qwen27b-vllm/bin/python')
    # evaluate uses the cohort name only for logging and the scored metadata.
    train.STAGES=('open',)
    with resident(args,ids,OUT) as (world,expert,progress),LocalReader(client,port) as reader:
        import torch
        for eid in ids:
            folder=OUT/'open'/('episode-'+eid)
            if (folder/'scored.json').is_file():continue
            with claim(folder) as ok:
                if not ok:continue
                if len(list(folder.glob('failure-*.json')))>=2:
                    raise RuntimeError('Two failed attempts on '+eid)
                progress('running',block='open',eid=eid,port=port,policy=controls['policy'])
                try:train.evaluate(world,expert,reader,policy,0,eid,folder,args.gpu)
                except Exception as exc:
                    save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(utc=utc(),error=repr(exc)[:500]))
                    raise
                torch.cuda.empty_cache()


if __name__=='__main__':main()
