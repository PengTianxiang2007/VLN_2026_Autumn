"""Evaluate only the final, sealed training generation. Execute selected trajectory before controls."""
import argparse
from contextlib import ExitStack
import os
import time
from locked import (HERE,OUT,ROOT,STATIC,TRAIN,MANIFEST,SPLITS,rows,bank,digest,read,
                    train,folder,hash_json)
from scripts.evo_workers import enter,freeze,claim,resident,save,utc
from scripts.evo_reconsider import run_one
from scripts.evo_train_env import segment_only,drop_metrics
from core.evo_resume.judge import FrozenJudge


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int,required=True)
    parser.add_argument('--stage',required=True,choices=SPLITS)
    parser.add_argument('--seal',required=True)
    parser.add_argument('--worker',action='store_true')
    parser.set_defaults(expert='streamvln')
    args=parser.parse_args()
    enter(HERE/'run_release.py',args)
    assert args.seal==digest(train.checkpoint(train.K))
    assert read(HERE/'decision.json')['seal']==args.seal
    assert read(HERE/'decision.json')['design']==digest(HERE/'design.json')
    for name,expected in read(HERE/'design.json')['source'].items():assert digest(ROOT/name)==expected,name
    state=bank()
    assert state==read(train.checkpoint(train.K))
    stage=args.stage
    dest=OUT/stage
    metadata=rows(stage)
    ids=[q['eid'] for q in metadata]
    benchmark='opennav100' if stage=='open' else stage
    files,code=train.resources()
    files+=[HERE/n for n in ('locked.py','run_release.py','start.sh','score_release.py','seal.py','design.json','decision.json')]
    files+=[STATIC/'fixed.py',STATIC/'partition.csv',TRAIN/'report_release.py',train.checkpoint(train.K),
            HERE.parent/'paired.py',HERE.parent/'geometry.py',STATIC/'score_frozen.py',
            HERE.parent/'run_20261226_35_scenes/learn_scenes.py',HERE.parent/'run_20261226_35_scenes/report_train.py',
            HERE.parent/'run_20261226_24_rxr/split.py', ROOT/'backbone/streamvln/streamvln/rxr_dataset.py',
            ROOT/'backbone/streamvln/config/vln_rxr.yaml']
    protocol=dict(expert=args.expert,stage=stage,seed=100,benchmark=benchmark,budget=500,episodes=ids,manifest=MANIFEST,
        judge='MOON Judge 1500',source=code,tau=2.54,window=3,policy=hash_json(state),decisions=train.decisions(state),
        seal=args.seal,controls=None,opportunities=1,external_limit=52)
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
                        run_one(make_world,expert,judge,state,stage,e,path,args.gpu)
                    except Exception as ex:
                        save(path/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(utc=utc(),error=repr(ex)[:900]))
                        raise
                    torch.cuda.empty_cache()
            print('JUDGE_PEAK_MIB',judge.peak,flush=True)


if __name__=='__main__':main()
