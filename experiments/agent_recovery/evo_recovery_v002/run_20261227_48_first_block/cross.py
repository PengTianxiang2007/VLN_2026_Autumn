"""Matched decoder interventions under the same physical correction as 13 / 43."""
import argparse
from contextlib import ExitStack
import os
import time

from first import HERE,OUT,LINK,IDS,ARMS,YAW,CELLS,tasks,files,signature,reference,check,launch,read
from scripts.evo_train_env import segment_only,drop_metrics
from scripts.evo_workers import enter,resident,freeze,claim,save,utc


def episode(path,r,world,expert,progress):
    import torch
    e=r['eid']
    output,refs={},{}
    for view in YAW:
        tokens={}
        for cell in CELLS:
            m,b=cell
            key=view+'_'+cell
            ref=refs[key]=view+'_'+reference(cell,tokens)
            dest=path/(ref+'.json')
            if key==ref:
                if not dest.is_file():
                    progress('running',eid=e,arm=key)
                    result=launch(world(e),expert,r,view,m,None if m==b else tokens[b])
                    save(dest,result)
                    torch.cuda.empty_cache()
                q=output[key]=read(dest)
                assert q['first']['forced']==(m!=b)
            else:
                q=output[key]=output[ref]
            if m==b:
                tokens[b]=q['first']['tokens']
            assert (q['episode_id'],q['scene'],q['seed'])==(e,r['scene'],100)
            assert q['state']==view and q['arm']==ARMS[m]
            common=output['aligned_CC']
            assert all(q[k]==common[k] for k in ('before','before_turns','slots','hashes'))
            assert q['point']['rng']==common['point']['rng']
            assert q['xyz'][:r['h']+7]==common['xyz'][:r['h']+7]
            if m!=b:
                check(q,output[view+'_'+m*2],output[view+'_'+b*2])
            else:
                check(q,q,q)
    assert len(output)==len(refs)==14
    return dict(eid=e,scene=r['scene'],pid=os.getpid(),utc=utc(),seed=100,refs=refs,
                success={k:q['success'] for k,q in output.items()})


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--stage',choices=list(LINK),required=True)
    p.add_argument('--seal',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'cross.py',args)
    assert args.seal==signature()
    rows=tasks(args.stage,execute=True)
    dest=OUT/args.stage
    ids=[r['eid'] for r in rows]
    protocol=dict(stage=args.stage,expert=args.expert,seed=100,budget=500,benchmark='r2r',
                  manifest=IDS[args.stage],seal=args.seal,ids=ids,arms=ARMS,views=list(YAW),cells=list(CELLS))
    freeze(dest,files(),protocol)
    with ExitStack() as stack:
        with segment_only():
            world,expert,progress=stack.enter_context(resident(args,ids,dest,benchmark='r2r'))
        drop_metrics(expert)
        for r in rows:
            e=r['eid']
            path=dest/'episodes'/('episode-'+e)
            with claim(path) as ok:
                if not ok:
                    continue
                if len(list(path.glob('failure-*.json')))>=2:
                    raise RuntimeError('Inspect earlier failures for '+e)
                start=time.perf_counter()
                try:
                    rec=episode(path,r,world,expert,progress)
                except Exception as ex:
                    save(path/f'failure-{os.getpid()}-{time.time_ns()}.json',
                         dict(utc=utc(),error=repr(ex)[:800],seconds=time.perf_counter()-start))
                    raise
                save(path/'scored.json',dict(rec,gpu=args.gpu))
                print('SCORED',args.stage,e,flush=True)


if __name__=='__main__':
    main()
