"""One assigned physical handoff per training route. No unchosen continuation may run."""
import argparse
import fcntl
import os
import time
from design import (ROOT,BASE,HERE,OUT,SOURCE,read,digest,utc,enter,claim,freeze,BLOCKS,checkpoint,roll,
                    task,controller,observations,empty,update,once,save,publish,names,training_worlds,hash_json)


def release(k,rows,all_items):
    with (OUT/'update.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if checkpoint(k+1).is_file():return True
        if not all((task(k,r['eid'])/'scored.json').exists() for r in rows):return False
        old=read(checkpoint(k))
        labels=publish(k,rows,old)
        data=observations(k,labels)
        new=empty()
        for key,arms in old.items():
            for arm,q in arms.items():new[key][arm]=list(q)
        update(new,data)
        r=dict(generation=k+1,from_policy=hash_json(old),policy=hash_json(new),observations=len(data),
               digest=hash_json(data),**controller(new))
        once(OUT/f'update{k+1}.json',r)
        if k+1<BLOCKS:publish(k+1,[v for v in all_items if v['block']==k+1],new)
        log=OUT/f'released-{k+1}.json'
        if not log.is_file():save(log,dict(utc=utc(),policy=r['policy']))
        assert read(log)['policy']==r['policy']
        once(checkpoint(k+1),new)
        print('RELEASED',k+1,len(data),r['choices'],flush=True)
        return True


def perform(w,expert,r,choice,p,folder,gpu):
    e,k=r['eid'],r['block']
    assert choice['eid']==e and choice['stage']==k
    assert read(OUT/f'published-{k}.json')['payload']==digest(OUT/f'choices-{k}.json')
    label=dict(assignment=choice,policy=hash_json(p))
    once(folder/'commit.json',label)
    start=utc()
    v=roll(w(e),expert,r,choice['state'],choice['arm'])
    assert (v['sector'],v['angle'])==(choice['sector'],choice['angle'])
    once(folder/'feedback.json',[choice['sector'],choice['arm'],v['success']])
    save(folder/'scored.json',dict(gpu=gpu,pid=os.getpid(),started=start,ended=utc(),
                 commit=digest(folder/'commit.json'),feedback=digest(folder/'feedback.json'),result=v))
    print('SCORED',k,e,flush=True)


def main():
    a=argparse.ArgumentParser()
    a.add_argument('--gpu',required=True,type=int)
    a.add_argument('--sha',required=True)
    a.add_argument('--worker',action='store_true')
    a.set_defaults(expert='streamvln')
    args=a.parse_args()
    enter(HERE/'learn_interface.py',args)
    manifest=read(OUT/'manifest.json')
    assert args.sha==manifest['positions']==digest(OUT/'positions.json')
    assert digest(HERE/'selection.csv')==manifest['candidates']
    assert digest(SOURCE/'summary.json')==manifest['source']
    assert digest(SOURCE/'paired.csv')==manifest['baseline']
    data=read(OUT/'positions.json')
    ids=[r['eid'] for r in data]
    assert ids and len(set(ids))==len(ids)==manifest['n']
    files=names()+[HERE/'selection.csv',OUT/'manifest.json',SOURCE/'summary.json']
    freeze(OUT,files,dict(split='train',seed=100,expert=args.expert,budget=500,episodes=ids,
        positions=args.sha,blocks=BLOCKS,observations='one binary terminal success',threshold=45))
    with training_worlds(args,ids,OUT) as (w,expert,progress):
        import torch
        for k in range(BLOCKS):
            if checkpoint(k+1).is_file():continue
            rows=[q for q in data if q['block']==k]
            policy=read(checkpoint(k))
            ledger=read(OUT/f'choices-{k}.json')
            assert ledger['policy']==policy
            planned={v['eid']:v for v in ledger['labels']}
            assert set(planned)=={r['eid'] for r in rows}
            while True:
                for r in rows:
                    e=r['eid']
                    folder=task(k,e)
                    if (folder/'scored.json').exists():continue
                    with claim(folder) as ok:
                        if not ok:continue
                        if len(list(folder.glob('failure-*.json')))>=2:raise RuntimeError('Inspect technical failure')
                        progress('running',eid=e,block=k)
                        try:perform(w,expert,r,planned[e],policy,folder,args.gpu)
                        except Exception as err:
                            save(folder/f'failure-{time.time_ns()}.json',dict(error=repr(err)[:600],utc=utc()))
                            raise
                        torch.cuda.empty_cache()
                if release(k,rows,data):break
                progress('await_block',block=k)
                time.sleep(3)


if __name__=='__main__':main()
