"""Real matched handbacks. Only the already observed prompt and preemption enter the worker."""
import argparse
import fcntl
import hashlib
import os
import random
import time
from allocation import HERE,BASE,ROOT,OUT,LOG,STAGES,sealed,read,save,digest,utc,transition,result_path
from scripts.evo_workers import enter,freeze,resident,claim
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_recovery import ACTIONS


def arms(r):
    opts={'S':(r['correction'],r['S']),'T':(r['correction'],r['T']),
          'F':(r['correction'],r['instruction'])}
    if r['cell']=='different':opts.update(nowS=('',r['S']),nowT=('',r['T']))
    return opts


def execute(world,expert,r,back,text):
    start=time.perf_counter()
    world.reset()
    assert world.instruction==r['instruction'] and r['instruction'].endswith(text)
    t=r['t']
    work=r['before']+back
    h=len(work)
    ids=sample_before(r['b'])
    prefix=hashlib.sha256()
    memory=[]
    for i in range(h+1):
        a='SFLR'.index(work[i-1]) if i else 255
        if i:
            assert a!=0
            world.step(a)
            assert not world.done
        image=world.image()
        prefix.update(bytes([a]))
        prefix.update(image.tobytes())
        if i in ids:memory.extend([(i,image)]*ids.count(i))
        if i==t:
            assert prefix.hexdigest()==r['fingerprint']
            mark=time.perf_counter()
    assert [v for v,_ in memory]==ids
    point=dict(rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
               depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest(),prefix=prefix.hexdigest(),
               slots=ids,history=[hashlib.sha256(v.tobytes()).hexdigest() for _,v in memory],
               rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest())
    n=None
    try:
        with expert.isolate():
            n=WithHistory(expert,text,h,memory)
            p=n.propose(world.obs,h)
            assert p['generated'] and p['frames']==ids+[h]
        first=p['actions'][:]
        seq=list(work)
        while not world.done:
            code=ACTIONS.index(p['actions'][0])
            seq.append('SFLR'[code])
            world.step(code)
            if not world.done:p=n.propose(world.obs,len(seq))
        score=world.score()
        end=time.perf_counter()
        assert h<len(seq)<=500 and 'S' not in seq[:-1] and 0<=h-t<=52
        return dict(score,initial=first,point=point,command=text,actions=''.join(seq),
                   moves=h-t,handback=h,steps=len(seq),elapsed=end-mark,total_seconds=end-start)
    finally:
        if n:n.close()


def trial(args,w,expert,progress,r,folder,choice):
    import torch
    e=r['eid']
    saved={}
    states={}
    names={}
    hist=None
    aliases={}
    sealed(folder/'commit.json',choice)
    for key,(back,text) in arms(r).items():
        if (back,text) in names:
            aliases[key]=names[(back,text)]
            continue
        names[(back,text)]=key
        p=folder/(key+'.json')
        if not p.exists():
            progress('running',eid=e,arm=key,block=r['block'])
            save(p,execute(w(e),expert,r,back,text))
            torch.cuda.empty_cache()
        q=read(p)
        assert q['point']==states.setdefault(back,q['point'])
        fingerprint=(q['point']['history'],q['point']['rng'])
        if hist is None:hist=fingerprint
        assert fingerprint==hist
        assert q['episode_id']==e and q['command']==text
        assert q['actions'].startswith(r['before']+back)
        saved[key]=q['success']
    assert len(saved) in (1,2,4,5)
    save(folder/'scored.json',dict(eid=e,block=r['block'],seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),
                                 commit=digest(folder/'commit.json'),success=saved,alias=aliases))
    print('SCORED',r['block'],e,flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',required=True,type=int)
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.add_argument('--part',choices=('dev','eval'),required=True)
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'execute.py',args)
    part=args.part
    root=OUT/part
    assert digest(root/'inputs.json')==args.sha
    data=read(root/'inputs.json')
    ids=[r['eid'] for r in data if r['cell']]
    assert len(data)==(97 if part=='dev' else 300) and ids
    files=[HERE/n for n in ('execute.py','allocation.py','cursor.py','start.sh')]
    files+=[LOG/'partition.csv',BASE/'paired.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for n in ('evo_continuation','evo_handoff','evo_bridge'):files+=list((ROOT/'core'/n).glob('*.py'))
    if part=='eval':
        assert all(digest(ROOT/q)==s for q,s in read(OUT/'dev/launch.json')['snapshot'].items())
        files.extend([OUT/'dev/G2.json',root/'assigned-2.json'])
    freeze(root,files,dict(stage=part,budget=500,benchmark='r2r',seed=100,inputs=args.sha,episodes=ids,
                           expert=args.expert,trigger='MIA',visible='prealarm'))
    with (root/'one.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with resident(args,ids,root,benchmark='r2r') as (w,expert,progress):
            for k in ([0,1] if part=='dev' else [2]):
                assigned={a['eid']:a for a in read(root/f'assigned-{k}.json')['assignments']}
                for r in data:
                    if not r['cell'] or (k<2 and r['block']!=STAGES[k]):continue
                    e=r['eid']
                    dest=result_path(part,e)
                    with claim(dest) as ok:
                        if ok:trial(args,w,expert,progress,r,dest,assigned[e])
                if k<2:assert transition(data,k)


if __name__=='__main__':main()
