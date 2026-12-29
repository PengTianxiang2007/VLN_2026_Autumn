"""The paired suffix, swapped suffix, and full instruction at two real recovery points."""
import argparse
import importlib.util
import time
import sys
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
REPLAY=HERE.parent/'run_20261226_37_replication'/'run.py'
spec=importlib.util.spec_from_file_location('physical',REPLAY)
physical=importlib.util.module_from_spec(spec)
spec.loader.exec_module(physical)
from scripts.evo_workers import digest,save,enter,freeze,resident,claim,utc
from paired import read
POSITIONS=('early','late')
HIST=('prefix','original')
WORDS=POSITIONS+('full',)


def payload(path,make_world,expert,q,info):
    import torch
    eid=q['eid']
    words={j:q['points'][j]['text'] for j in POSITIONS}
    words['full']=q['original']
    assert len(set(words.values()))==3
    assert q['original'].endswith(words['early']) and words['early'].endswith(words['late'])
    common={}
    t=q['t']
    for position in POSITIONS:
        p=dict(q['points'][position],original=q['original'])
        assert t==p['t'] and t<p['h']<500 and p['h']-t<=64 and p['goal_dist']>=3
        same={}
        for mode in HIST:
            for label,cmd in words.items():
                arm=f'{position}_{mode}_{label}'
                output=path/(arm+'.json')
                if not output.exists():
                    info('running',eid=eid,arm=arm)
                    r=physical.rollout(make_world(eid),expert,p,'restored',mode,cmd)
                    save(output,dict(r,position=position,text_arm=label))
                    torch.cuda.empty_cache()
                r=read(output)
                assert r['episode_id']==eid and r['scene']==q['scene']
                assert r['label']==mode and r['command']==cmd and r['text_arm']==label and r['position']==position
                assert r['prelude']==p['actions']
                assert r['point']==same.setdefault('point',r['point'])
                assert r['xyz'][:p['h']+1]==same.setdefault('trajectory',r['xyz'][:p['h']+1])
                assert r['point']['rng']==common.setdefault('rng',r['point']['rng'])
                assert r['prefix_hashes']==common.setdefault('hashes',r['prefix_hashes'])
                assert r['xyz'][:t+1]==common.setdefault('xyz',r['xyz'][:t+1])
                yield arm,r['success']


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',required=True,type=int)
    p.add_argument('--sha',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'execute.py',args)
    manifest=OUT/'cases.json'
    assert digest(manifest)==args.sha
    cases=read(manifest)
    assert len(cases)==len(set(r['eid'] for r in cases))>0
    files=[HERE/n for n in ['start.sh','selection.csv','execute.py','prepare_pair.py']]
    files.extend([REPLAY,ROOT/'scripts/evo_replay.py',HERE.parent/'geometry.py',HERE.parent/'paired.py',
               ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py',
               HERE.parent/'run_20261226_04_crossed/anchors.py',HERE.parent/'run_20261226_19_subgoal/subgoal.py'])
    for d in ('evo_continuation','evo_handoff'):files+=list((ROOT/'core'/d).glob('*.py'))
    freeze(OUT,files,dict(benchmark='r2r',seed=100,expert=args.expert,budget=500,sha=args.sha,
           stages=list(POSITIONS),modes=list(HIST),labels=list(WORDS)))
    with resident(args,[q['eid'] for q in cases],OUT,benchmark='r2r') as (world,expert,info):
        for q in cases:
            e=q['eid']
            path=OUT/'episodes'/('episode-'+e)
            with claim(path) as ok:
                if not ok:continue
                now=time.monotonic()
                arms=dict(payload(path,world,expert,q,info))
                assert len(arms)==12
                save(path/'scored.json',dict(seed=100,eid=e,scene=q['scene'],pid=os.getpid(),gpu=args.gpu,
                     utc=utc(),seconds=time.monotonic()-now,success=arms))
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
