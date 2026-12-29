"""Counterbalance instruction order and the order of a single bag of simulator images."""
import argparse
import copy
import csv
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=BASE/'run_20261226_32b_prompt'
sys.path[:0]=[str(ROOT),str(BASE),str(OLD)]
from probe import probe,sha,HEADER,CODES,ACTIONS
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_episodes import once,read
from core.evo_handoff.stream import sample_before

SLOTS=sample_before(24)
SCANS={'L':SLOTS,'R':[(-i)%24 for i in SLOTS]}
SOURCE=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
CIRCLE='Turn {} in a complete circle.'
SECOND='Then turn {} in a complete circle.'
WALK='Walk straight ahead.'
DIRECTIONS={'L':'left','R':'right'}


def schedule():
    for order in ('LR','RL'):
        a,b=map(DIRECTIONS.get,order)
        whole=' '.join((CIRCLE.format(a),SECOND.format(b),WALK))
        for j,last in enumerate(order):
            suffix=WALK if j else SECOND.format(b)+' '+WALK
            for label,text in [('full',whole),('suffix',suffix)]:
                yield dict(order=order,kind=label,stage=j+1,last=last,instruction=text,
                           target='forward' if j else b)
        yield dict(order=order,kind='repeat',stage=0,last='copy',instruction=whole,target=None)


def selection():
    assert digest(SOURCE)=='d173d8028537f30ab652dc5d24ead737e2b6010b6a4599f974351685710d18e8'
    assert digest(HERE/'sites.csv')=='170e85dea5325cf7a5b3b709046855871650d29241201eb3110d883ae598b042'
    with (HERE/'sites.csv').open() as f:
        rows=sorted((r for r in csv.DictReader(f) if r['status']=='ready'),
                    key=lambda r:(r['scene'],int(r['eid'])))
    assert len(rows)==len(set(r['eid'] for r in rows))==51
    return rows


def plan():
    files=[HERE/name for name in ['scan.py','sites.py','measure.py','sites.csv','start.sh']]
    files.extend((OLD/'probe.py',BASE/'paired.py',BASE/'geometry.py',BASE/'run_20261226_04_crossed/report.py',
                  ROOT/'core/evo_handoff/stream.py',ROOT/'scripts/evo_episodes.py',ROOT/'scripts/evo_replay.py',
                  ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py'))
    return files,dict(files={str(p.relative_to(ROOT)):digest(p) for p in files},
            episodes=[r['eid'] for r in selection()],schedule=list(schedule()),rotations=SCANS,
            clock=24,slots=SLOTS,header=HEADER,seed=100,budget=500,source=digest(SOURCE),
            expert='streamvln',source_phases=2,task='first decision only')


def panorama(world):
    import numpy as np
    from habitat_sim.utils.common import quat_rotate_vector
    world.reset()
    obs=copy.deepcopy(world.obs)
    def pose():
        s=world.env.sim.get_agent_state()
        return s.position.copy(),quat_rotate_vector(s.rotation,np.array([0.,0.,-1.]))
    origin,front=pose()
    views={}
    stamps=[]
    for j in range(49):
        if j:
            world.step(2 if j<=24 else 3)
            assert not world.done
        if j%3:continue
        idx=j%24 if j<=24 else (-j)%24
        image=world.image()
        pos,bearing=pose()
        if j<24:views[idx]=image,bearing
        original,direction=views[idx]
        pixel=float(np.abs(np.asarray(image,dtype=float)-np.asarray(original,dtype=float)).mean())
        stamps.append(dict(step=j,idx=idx,image=sha(image),depth=sha(world.obs['depth']),
             rgb_absdiff=pixel,direction=bearing.tolist(),position=pos.tolist(),
             position_delta=float(np.linalg.norm(pos-origin)),
             direction_delta=float(np.linalg.norm(bearing-direction))))
    assert max(q['position_delta'] for q in stamps)<1e-4
    assert max(q['direction_delta'] for q in stamps)<1e-3
    assert sorted(views)==SLOTS and len(stamps)==17
    assert sha(obs['depth'])==stamps[0]['depth']
    return obs,stamps,{k:v[0] for k,v in views.items()}


def observe(world,expert,codes):
    start=time.perf_counter()
    obs,stamps,images=panorama(world)
    out=[]
    for cond in schedule():
        history=[images[i] for i in SCANS[cond['last']]] if cond['stage'] else [images[0]]*8
        w=SimpleNamespace(instruction=cond['instruction'],obs=copy.deepcopy(obs),image=lambda:images[0].copy())
        v=probe(w,expert,24,SLOTS,history,'real',1,codes)
        assert codes[ACTIONS.index(v['initial'][0])]==v['first']
        assert v['slots']==SLOTS and v['n_images']==9 and v['memory_index']==1
        out.append(dict(cond,images=list(map(sha,history)),record=v))
    for order in ('LR','RL'):
        fixed=[q for q in out if q['order']==order and q['kind']!='suffix']
        assert len(fixed)==3 and len(set(q['instruction'] for q in fixed))==1
        assert all(len(set(q['record'][k] for q in fixed))==1 for k in ('source_sha','args'))
    for k in ('conjunction','rng_before_template'):
        assert len(set(q['record'][k] for q in out))==1
    assert len(out)==10
    return dict(images=stamps,observations=out,seconds=time.perf_counter()-start)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['seal','run'])
    p.add_argument('--sha')
    p.add_argument('--gpu',type=int)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    a=p.parse_args()
    if a.command=='run':enter(HERE/'scan.py',a)
    files,s=plan()
    if a.command=='seal':
        once(HERE/'design.json',s)
        print(utc(),'signature',digest(HERE/'design.json'))
        return
    assert read(HERE/'design.json')==s and digest(HERE/'design.json')==a.sha
    freeze(OUT,files+[HERE/'design.json'],dict(s,seal=a.sha))
    with resident(a,s['episodes'],OUT,benchmark='r2r') as (w,expert,progress):
        tokenizer=expert.policy.tokenizer
        assert tokenizer.encode("<|im_start|>assistant\n",add_special_tokens=False)==HEADER
        ids=[tokenizer.encode(x,add_special_tokens=False) for x in CODES]
        assert all(len(v)==1 for v in ids)
        codes=[v[0] for v in ids]
        for row in selection():
            e=row['eid']
            folder=OUT/'episodes'/('episode-'+e)
            with claim(folder) as ok:
                if not ok:continue
                progress('running',eid=e)
                try:
                    world=w(e)
                    assert Path(world.episode.scene_id).stem==row['scene']
                    q=observe(world,expert,codes)
                    save(folder/'scored.json',dict(q,seed=100,eid=e,scene=row['scene'],
                         gpu=a.gpu,pid=os.getpid(),codes=codes,signature=a.sha,utc=utc()))
                except Exception as exc:
                    save(folder/f'failure-{time.time_ns()}.json',dict(utc=utc(),error=repr(exc)[:600]))
                    raise
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
