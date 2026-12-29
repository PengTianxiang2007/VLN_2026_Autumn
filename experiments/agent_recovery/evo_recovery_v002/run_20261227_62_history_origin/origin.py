"""Visual controls. Keep target pose, target instruction and memory slots fixed."""
from pathlib import Path
from collections import defaultdict
from hashlib import sha256
import argparse
import gzip
import json
import math
import os
import sys
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=BASE/'run_20261226_37_replication'
sys.path[:0]=[str(OLD),str(ROOT),str(BASE)]
import run as replay
from run import (read,save,digest,utc,enter,freeze,resident,claim,fingerprint,
                 ACTIONS,WithHistory,sample_before)
from paired import table

SOURCE=replay.INPUT/'prefixes.json'
DATA=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
SEAL=HERE/'design.json'
ADDED=('S','F','X')
EXISTING=dict(C='original',H='prefix',R='repeat')

def old_file(e,k='H'):
    return replay.OUT/'episodes'/('episode-'+e)/('restored_'+EXISTING[k]+'.json')

def tasks():
    assert digest(SOURCE)=='7c83f1c3353a14d68a8312b11e4f351c7b8eb9589158f75ce5d288a933b905f2'
    data=read(SOURCE)
    assert len(data)==len(set(v['eid'] for v in data))==106
    return data

def assignment(data):
    with gzip.open(DATA,'rt') as f:
        loc={str(v['episode_id']):v['start_position'] for v in json.load(f)['episodes']}
    by=defaultdict(list)
    for r in data:by[r['scene']].append(r)
    alt={}
    for scene,q in sorted(by.items()):
        q.sort(key=lambda r:(r['t'],int(r['eid'])))
        def match(k):
            return [(a,b,math.dist(loc[a['eid']],loc[b['eid']])) for a,b in zip(q,q[k:]+q[:k])]
        def score(k):
            pairs=match(k)
            return (sum(d<.5 for a,b,d in pairs),sum(abs(a['t']-b['t']) for a,b,d in pairs),k)
        shift=min(range(1,len(q)),key=score)
        for a,b,d in match(shift):
            assert a['eid']!=b['eid'] and a['scene']==b['scene']==scene
            alt[a['eid']]=dict(eid=a['eid'],donor=b['eid'],scene=scene,t=a['t'],
                    other_t=b['t'],shift=shift,separation_m=d)
    assert sorted(alt)==sorted(r['donor'] for r in alt.values())
    return [alt[r['eid']] for r in data]

def design():
    assert digest(OLD/'run.py')=='0ab6efeacf92a7d40e87efd2122fbc7f1e5c048b823c41585682a4982c22b298'
    assert digest(OLD/'paired.csv')=='49f40038f8db4cc519bf5eea14de668de08f1b27eec44a04722bc58d92d0206a'
    files=[HERE/f for f in ('origin.py','start.sh','report_origin.py','pairing.csv')]
    files+=[OLD/'run.py',OLD/'paired.csv',BASE/'paired.py',BASE/'geometry.py',
           BASE/'run_20261227_49_stopping/stopping.py',BASE/'run_20261226_04_crossed/report.py',
           ROOT/'scripts/evo_workers.py',ROOT/'scripts/evo_replay.py',
           ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ['evo_continuation','evo_recovery','evo_handoff']:
        files+=list((ROOT/'core'/d).glob('*.py'))
    return dict(source=digest(SOURCE),tasks=digest(DATA),seed=100,expert='streamvln',budget=500,
        benchmark='r2r',added=list(ADDED),old=EXISTING,arms=318,
        files={str(f.relative_to(ROOT)):digest(f) for f in sorted(files)})

def rgb(pic):
    return sha256(pic.tobytes()).hexdigest()

def collect(world,meta,seq):
    """Source replay only needs pictures up to the last occupied source slot."""
    world.reset()
    assert world.instruction==meta['original']
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    ids=sample_before(meta['t'])
    xyz=[pos()]
    if not seq:seq=meta['actions'][:ids[-1]]
    obs={}
    start=None
    for i,a in enumerate(seq):
        if i in ids:obs[i]=world.image()
        world.step(a)
        if i+1==meta['t']:start=time.monotonic()
        xyz.append(pos())
        assert not world.done
    if len(seq) in ids:obs[len(seq)]=world.image()
    views=[obs[i] for i in ids]
    return views,xyz,start

def submit(meta,donor,arm):
    assert arm in ADDED
    role=meta if arm=='S' else donor
    return role['eid'],(sample_before(role['t']) if arm=='F' else [0]*8)

def assert_old(z,old,meta,other,donor,arm):
    h=meta['h']
    for key in ('episode_id','scene','command','point','slots','prefix_hashes','h','prelude'):
        assert z[key]==old[key],(meta['eid'],key)
    assert z['xyz'][:h+1]==old['xyz'][:h+1]
    assert z['prelude']==meta['actions'] and z['slots']==sample_before(meta['t'])
    src,ids=submit(meta,donor,arm)
    assert z['source']==src and z['addresses']==ids
    hashes=old['prefix_hashes'] if arm=='S' else other['prefix_hashes']
    assert z['observed_hashes']==(hashes if arm=='F' else [hashes[0]]*8)
    assert z['label']==arm and 0<len(z['actions'])<=500-h
    assert old['episode_id']!=other['episode_id']==donor['eid']
    assert old['scene']==other['scene']==meta['scene']

def rollout(world,expert,r,donor,borrowed,arm):
    tic=time.monotonic()
    source,address=submit(r,donor,arm)
    own,xyz,start=collect(world,r,r['actions'])
    h=r['h']
    assert start is not None and len(xyz)==h+1
    point=fingerprint(world)
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    slots=sample_before(r['t'])
    pictures=borrowed if arm=='F' else [own[0] if arm=='S' else borrowed[0]]*8
    seen=[rgb(pic) for pic in pictures]
    hashes=[rgb(pic) for pic in own]
    hand=time.monotonic()
    session=None
    try:
        with expert.isolate():
            session=WithHistory(expert,r['original'],h,list(zip(slots,pictures)))
            plan=session.propose(world.obs,h)
            assert plan['generated'] and plan['frames']==slots+[h]
        initial=plan['actions'][:]
        actions=[]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            actions.append(a)
            world.step(a)
            xyz.append(pos())
            if not world.done:plan=session.propose(world.obs,h+len(actions))
        score=world.score()
        end=time.monotonic()
        return dict(score,command=r['original'],label=arm,point=point,slots=slots,
             source=source,addresses=address,observed_hashes=seen,prefix_hashes=hashes,h=h,prelude=r['actions'],
             initial=initial,xyz=xyz,actions=actions,intervention_seconds=end-start,handback_seconds=end-hand,
             elapsed=end-tic)
    finally:
        if session is not None:session.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--seal',action='store_true')
    p.add_argument('--gpu',type=int)
    p.add_argument('--sha')
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    if not args.seal:enter(HERE/'origin.py',args)
    data=tasks()
    roster={r['eid']:r for r in data}
    pairing=assignment(data)
    if args.seal:
        if not SEAL.exists():
            assert not (OUT/'launch.json').exists()
            table(HERE/'pairing.csv',pairing)
            save(SEAL,dict(utc=utc(),protocol=design(),assignment=pairing))
        assert design()==read(SEAL)['protocol'] and pairing==read(SEAL)['assignment']
        print('scenes',len({d['scene'] for d in pairing}),'close',sum(d['separation_m']<.5 for d in pairing))
        print(read(SEAL)['utc'],digest(SEAL))
        return
    assert digest(SEAL)==args.sha
    protocol=design()
    assert read(SEAL)['assignment']==pairing and read(SEAL)['protocol']==protocol
    freeze(OUT,[SEAL,SOURCE]+[ROOT/f for f in protocol['files']],dict(protocol,seal=args.sha))
    with resident(args,list(roster),OUT,benchmark='r2r') as (make,expert,info):
        import torch
        for pair in pairing:
            e,d=pair['eid'],pair['donor']
            dest=OUT/'episodes'/('episode-'+e)
            with claim(dest) as ok:
                if not ok:continue
                start=time.monotonic()
                info('running',eid=e,arm='source')
                old,other=read(old_file(e)),read(old_file(d))
                t=time.monotonic()
                borrowed,_,_=collect(make(d),roster[d],None)
                source_time=time.monotonic()-t
                assert [rgb(a) for a in borrowed]==other['prefix_hashes']
                hashes={}
                for arm in ADDED:
                    info('running',eid=e,arm=arm)
                    path=dest/(arm+'.json')
                    if not path.exists():
                        z=rollout(make(e),expert,roster[e],roster[d],borrowed,arm)
                        assert_old(z,old,roster[e],other,roster[d],arm)
                        save(path,z)
                        torch.cuda.empty_cache()
                    assert_old(read(path),old,roster[e],other,roster[d],arm)
                    hashes[arm]=digest(path)
                save(dest/'scored.json',dict(utc=utc(),eid=e,donor=d,seed=100,seal=args.sha,pid=os.getpid(),
                    gpu=args.gpu,hashes=hashes,donor_seconds=source_time,elapsed=time.monotonic()-start))
                print('SCORED',e,flush=True)
if __name__=='__main__':main()
