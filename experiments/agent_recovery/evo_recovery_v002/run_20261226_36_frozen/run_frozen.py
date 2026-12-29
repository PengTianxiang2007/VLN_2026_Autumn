"""Evaluate only the final, sealed training generation. Execute selected trajectory before controls."""
import argparse
from contextlib import ExitStack
import os
import time
from fixed import (HERE,OUT,ROOT,HOLD,LONG,BASE,TRAIN,MANIFEST,SPLITS,CONTROLS,rows,bank,digest,read,
                   threshold,train,folder)
from scripts.evo_workers import enter,freeze,claim,resident,save,utc
from scripts.evo_episodes import run_one
from scripts.evo_train_env import segment_only,drop_metrics
from core.evo_resume.judge import FrozenJudge
from core.evo_continuation.episode import hash_json


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int,required=True)
    parser.add_argument('--stage',required=True,choices=SPLITS)
    parser.add_argument('--seal',required=True)
    parser.add_argument('--worker',action='store_true')
    parser.set_defaults(expert='streamvln')
    args=parser.parse_args()
    enter(HERE/'run_frozen.py',args)
    assert args.seal==digest(train.checkpoint(train.K))
    state=bank()
    assert state==read(train.checkpoint(train.K))
    stage=args.stage
    dest=OUT/stage
    metadata=rows(stage)
    ids=[q['eid'] for q in metadata]
    benchmark='opennav100' if stage=='open' else stage
    files,code=train.base.resources()
    files+=[HERE/n for n in ('fixed.py','run_frozen.py','start.sh','partition.csv')]
    files+=[HERE/'score_frozen.py',HERE.parent/'paired.py',HERE.parent/'geometry.py',
            TRAIN/'report_train.py',ROOT/'backbone/streamvln/streamvln/rxr_dataset.py',
            ROOT/'scripts/evo_episodes.py',ROOT/'scripts/evo_train_env.py',ROOT/'tests/test_evo_episodes.py',
           ROOT/'backbone/streamvln/config/vln_rxr.yaml',HOLD/'partition.csv',LONG/'partition.csv',LONG/'split.py',
           BASE/'partition.py',TRAIN/'learn_scenes.py',train.SPEC,train.checkpoint(train.K),train.SPLIT/'partition.csv']
    protocol=dict(expert=args.expert,stage=stage,seed=100,benchmark=benchmark,budget=500,episodes=ids,manifest=MANIFEST,
        judge='MOON Judge 1500',source=code,tau=2.54,window=3,policy=hash_json(state),theta=threshold(state),
        seal=args.seal,controls=CONTROLS,opportunities=1,external_limit=52)
    # Require the same upstream judge, backbone, metric exclusion and controller as training.
    trained=read(train.OUT/'launch.json')
    assert trained['protocol']['source']==code
    for name,wanted in trained['snapshot'].items():
        if name.startswith(('core/','scripts/','backbone/','experiments/deviation_progress/')):
            assert digest(ROOT/name)==wanted,name
    freeze(dest,files,protocol)
    launch=read(dest/'launch.json')
    for name in trained['snapshot'].keys()&launch['snapshot'].keys():
        assert trained['snapshot'][name]==launch['snapshot'][name],name
    log=dest/f'judge-{args.gpu}-{os.getpid()}.log'
    with ExitStack() as stack:
        with segment_only():
            make_world,expert,progress=stack.enter_context(resident(args,ids,dest,benchmark=benchmark))
        drop_metrics(expert)
        import torch
        progress('loading_judge')
        with FrozenJudge(log) as judge:
            print('RESIDENT',judge.info,flush=True)
            for meta in metadata:
                e=meta['eid']
                path=folder(stage,e)
                if (path/'scored.json').exists():continue
                with claim(path) as ok:
                    if not ok:continue
                    progress('running',block=stage,eid=e,judge=judge.info,policy=hash_json(state))
                    if len(list(path.glob('failure-*.json')))>=2:raise RuntimeError('Inspect repeated technical failure')
                    try:
                        run_one(make_world,expert,judge,state,stage,e,path,args.gpu,controls=CONTROLS)
                    except Exception as ex:
                        save(path/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(utc=utc(),error=repr(ex)[:900]))
                        raise
                    torch.cuda.empty_cache()
            print('JUDGE_PEAK_MIB',judge.peak,flush=True)


if __name__=='__main__':main()
