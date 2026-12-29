"""No reference geometry in any orientation choice, including the handoff after return."""
import argparse
import hashlib
import math
import os
import time
from stages import HERE,BASE,OLD,FACE,ROOT,OUT,digest,read,save
from core.evo_turnback.orient import intervene
from core.evo_handoff.stream import sample_before,WithHistory
from scripts.evo_workers import enter,freeze,resident,claim,utc
from scripts.evo_replay import ACTIONS


def branch(world,expert,r,key):
    start=time.perf_counter()
    world.reset()
    assert world.instruction==r['instruction']
    t=r['t']
    b=r['b']
    correction=r['back'] if key=='R' else ''
    base=r['before']+correction
    memory=[]
    ids=sample_before(b)
    prefix=hashlib.sha256()
    prefix.update(bytes([255]))
    prefix.update(world.image().tobytes())
    for i,c in enumerate(base):
        if i==t:
            assert prefix.hexdigest()==r['prefix']
            trigger=time.perf_counter()
        memory.extend([(i,world.image()) for _ in range(ids.count(i))])
        a='SFLR'.index(c)
        assert a>0
        world.step(a)
        assert not world.done
        prefix.update(bytes([a]))
        prefix.update(world.image().tobytes())
    if key=='R':assert correction and prefix.hexdigest()==r['approach']
    else:
        assert prefix.hexdigest()==r['prefix']
        trigger=time.perf_counter()
    assert [x for x,_ in memory]==ids and max(ids)<b
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    before=pos()
    turns,edge,calls='',None,0
    orient=time.perf_counter()
    if key!='W':
        turns,edge,calls=intervene(world,expert,len(base))
        ref=r['arrival_turn'] if key=='R' else r['alarm_turn']
        assert turns==ref['turn'] and edge==ref['edge'],(r['eid'],key,turns,edge,ref)
    duration=time.perf_counter()-orient
    assert math.dist(before,pos())<1e-5
    command=base+turns
    h=len(command)
    assert 0<h<500 and h-t<=64
    state=dict(xyz=pos(),rgb=hashlib.sha256(world.image().tobytes()).hexdigest(),
        depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest(),start=prefix.hexdigest(),
        memory=[hashlib.sha256(im.tobytes()).hexdigest() for _,im in memory])
    n=None
    try:
        with expert.isolate():
            n=WithHistory(expert,r['instruction'],h,memory)
            p=n.propose(world.obs,h)
            assert p['frames']==ids+[h] and p['generated']
        first=p['actions'][:]
        seq=list(command)
        while not world.done:
            a=ACTIONS.index(p['actions'][0])
            seq.append('SFLR'[a])
            world.step(a)
            if not world.done:p=n.propose(world.obs,len(seq))
        result=world.score()
        end=time.perf_counter()
        assert h<len(seq)<=500 and 'S' not in seq[:-1]
        return dict(result,steps=len(seq),moves=h-t,handback=h,actions=''.join(seq),slots=ids,turn=turns,
                 first_nonturn=edge,calls=calls,initial=first,point=state,steer_seconds=duration,
                 elapsed=end-trigger,total_seconds=end-start)
    finally:
        if n:n.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--worker',action='store_true')
    p.add_argument('--sha',required=True)
    p.add_argument('--stage',choices=('dev','eval'),required=True)
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'execute.py',args)
    dest=OUT/args.stage
    tasks=dest/'cases.json'
    assert digest(tasks)==args.sha
    data=[r for r in read(tasks) if r['plans']]
    assert data and len({q['eid'] for q in data})==len(data)
    files=[HERE/f for f in ('execute.py','stages.py','start.sh')]
    files+=[OLD/'run.py',FACE/'prefixes.py',ROOT/'core/evo_turnback/orient.py',BASE/'paired.py',
        ROOT/'scripts/evo_replay.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ('evo_continuation','evo_handoff','evo_resume'):files+=list((ROOT/'core'/d).glob('*.py'))
    if args.stage=='eval':
        assert all(digest(ROOT/f)==h for f,h in read(OUT/'dev/launch.json')['snapshot'].items())
    freeze(dest,files,dict(seed=100,budget=500,expert=args.expert,benchmark='r2r',
          stage=args.stage,manifest=args.sha,turn_limit=12))
    with resident(args,[r['eid'] for r in data],dest,benchmark='r2r') as (world,expert,progress):
        import torch
        for r in data:
            e=r['eid']
            f=dest/'episodes'/('episode-'+e)
            with claim(f) as ok:
                if not ok:continue
                summary={}
                images=None
                for key in r['plans']:
                    path=f/(key+'.json')
                    if not path.is_file():
                        progress('running',block=r['block'],eid=e,arm=key)
                        save(path,branch(world(e),expert,r,key))
                        torch.cuda.empty_cache()
                    q=read(path)
                    if images is None:images=q['point']['memory']
                    assert images==q['point']['memory'] and e==q['episode_id']
                    summary[key]=q['success']
                save(f/'scored.json',dict(eid=e,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),success=summary))
                print('SCORED',r['block'],e,flush=True)


if __name__=='__main__':main()
