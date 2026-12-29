"""Execute the sealed action first in each orientation, then the fully matched controls."""
import argparse
from contextlib import ExitStack
import os
import time
from allocate import (HERE,ROOT,BASE,OUT,dev,positions,assign,read,digest,save,YAW,utc,TRAIN,INPUT)
from scripts.evo_workers import resident,freeze,claim,enter
from scripts.evo_train_env import segment_only,drop_metrics


def verify():
    status=read(OUT/'published.json')
    assert status['choices']==digest(OUT/'choices.json')
    assert status['positions']==digest(OUT/'positions.json')
    assert status['checkpoint']==digest(dev.checkpoint(4))
    tasks=positions()
    assert tasks==read(OUT/'positions.json')
    chosen=read(OUT/'choices.json')
    assert chosen==assign(read(dev.checkpoint(4)),tasks)
    return tasks,{(a['eid'],a['state']):a['chosen'] for a in chosen['committed']}


def obtain(r,chosen,folder,world,expert,progress):
    import torch
    e=r['eid']
    results={}
    for state in YAW:
        first=chosen[e,state]
        for arm in (first,*(a for a in dev.ARMS if a!=first)):
            label=state+'_'+arm
            path=folder/(label+'.json')
            if not path.is_file():
                progress('running',eid=e,arm=label)
                trial=dev.roll(world(e),expert,r,state,arm)
                save(path,trial)
                torch.cuda.empty_cache()
            v=read(path)
            assert (v['episode_id'],v['scene'],v['arm'],v['state'])==(e,r['scene'],arm,state)
            results[label]=v
            prev=next(iter(results.values()))
            assert v['point']==results[state+'_'+first]['point']
            assert v['through_turns']==results[state+'_'+first]['through_turns']
            assert v['xyz'][:r['h']+7]==prev['xyz'][:r['h']+7]
            assert all(v[k]==prev[k] for k in ['before','slots','hashes'])
            assert v['point']['rng']==prev['point']['rng']
    assert len(results)==6
    return dict(eid=e,seed=100,pid=os.getpid(),utc=utc(),order=list(results),
                success={k:v['success'] for k,v in results.items()})


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'evaluate_interface.py',args)
    assert args.sha==digest(OUT/'choices.json')
    data,choices=verify()
    ids=[r['eid'] for r in data]
    files=dev.names()+[HERE/q for q in ('allocate.py','evaluate_interface.py','start.sh')]
    files+=[OUT/'positions.json',OUT/'choices.json',dev.checkpoint(4),TRAIN/'report_interface.py',INPUT/'eval.csv']
    train=read(dev.OUT/'launch.json')['snapshot']
    assert all(digest(ROOT/k)==v for k,v in train.items())
    freeze(OUT,files,dict(benchmark='r2r',seed=100,expert=args.expert,budget=500,episodes=ids,
            choices=args.sha,policy=digest(dev.checkpoint(4)),arms=list(dev.ARMS),states=list(dev.YAW)))
    with ExitStack() as stack:
        with segment_only():world,expert,progress=stack.enter_context(resident(args,ids,OUT,benchmark='r2r'))
        drop_metrics(expert)
        for r in data:
            e=r['eid']
            folder=OUT/'episodes'/('episode-'+e)
            with claim(folder) as ok:
                if not ok:continue
                if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Inspect failures')
                try:res=obtain(r,choices,folder,world,expert,progress)
                except Exception as err:
                    save(folder/f'failure-{time.time_ns()}.json',dict(utc=utc(),error=repr(err)[:600]))
                    raise
                save(folder/'scored.json',res)
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
