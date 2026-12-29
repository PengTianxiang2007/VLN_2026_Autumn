"""Run the very same six continuations as #43 on locked held-out tasks."""
import argparse
from contextlib import ExitStack
import time
from held_positions import (HERE,ROOT,BASE,OUT,PRE,STAGES,sources,read,save,digest,
                          YAW,ARMS,utc,verify,dev)
from evaluate_interface import obtain
from scripts.evo_workers import resident,freeze,claim,enter
from scripts.evo_train_env import segment_only,drop_metrics


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--stage',choices=STAGES,required=True)
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'run_held.py',args)
    stage=args.stage
    data,choices=verify(stage,args.sha)
    first={(r['eid'],r['state']):r['chosen'] for r in choices}
    ids=[r['eid'] for r in data]
    if not ids:print('No eligible cases');return
    dest=OUT/stage
    files=sources()[0]+[dest/'positions.json',dest/'choices.json',OUT/'seal.json',
                        dev.checkpoint(4),HERE/'selection.csv']
    freeze(dest,files,dict(benchmark=stage,seed=100,expert=args.expert,budget=500,episodes=ids,
              seal=args.sha,policy=digest(dev.checkpoint(4)),arms=list(ARMS),states=list(YAW)))
    with ExitStack() as stack:
        with segment_only():
            world,expert,progress=stack.enter_context(resident(args,ids,dest,benchmark=stage))
        drop_metrics(expert)
        for r in data:
            e=r['eid']
            folder=dest/'episodes'/('episode-'+e)
            with claim(folder) as ok:
                if not ok:continue
                if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Inspect failures')
                try:res=obtain(r,first,folder,world,expert,progress)
                except Exception as err:
                    save(folder/f'failure-{time.time_ns()}.json',dict(utc=utc(),error=repr(err)[:600]))
                    raise
                items={k:digest(folder/(k+'.json')) for k in res['order']}
                assert len(items)==6 and res['seed']==100
                res.update(hashes=items,stage=stage,seal=args.sha)
                save(folder/'scored.json',res)
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
