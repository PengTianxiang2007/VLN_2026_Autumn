"""Within-episode position-by-command crossover. No outcome is consulted to select arms."""
import argparse
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import read,run_arm
from scripts.evo_native import native_trial

SHA='a449ff056b3bcacbde82b36bdddd1ae886e9b80c16e267274edf51dc3026858a'
ARMS=('original','early','late')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int,required=True)
    parser.add_argument('--worker',action='store_true')
    parser.set_defaults(expert='streamvln')
    args=parser.parse_args()
    enter(HERE/'run.py',args)
    assert digest(OUT/'anchors.json')==SHA
    tasks=read(OUT/'anchors.json')
    assert len(tasks)==len({x['eid'] for x in tasks})==109
    f=HERE.parent/'run_20261226_03_oracle'
    files=[HERE/n for n in ['run.py','anchors.py','manifest.csv']]
    files+=[ROOT/'scripts/evo_replay.py',ROOT/'scripts/evo_native.py']
    files+=[f/n for n in ['align.py','fetch_alignment.py','prepare.py']]
    files.append(HERE.parent/'run_20261226_05_transfer/partition.py')
    freeze(OUT,files,dict(seed=100,budget=500,anchors=SHA,arms=list(ARMS),expert=args.expert,benchmark='r2r'))
    with resident(args,[x['eid'] for x in tasks],OUT,benchmark='r2r') as (make_world,expert,update):
        import torch
        for r in tasks:
            eid=r['eid']
            dest=OUT/'episodes'/('episode-'+eid)
            with claim(dest) as ok:
                if not ok:continue
                summary={}
                points=r['points']
                for stage,p in points.items():
                    folder=dest/stage
                    folder.mkdir(exist_ok=True)
                    state=dict(p,original=r['original'],early=points['early']['text'],late=points['late']['text'])
                    assert len(set(state[k] for k in ARMS))==3
                    trials={}
                    for arm in ARMS:
                        target=folder/(arm+'.json')
                        if not target.is_file():
                            update('running',source=r['src'],episode=eid,position=stage,arm=arm)
                            save(target,run_arm(make_world(eid),expert,state,arm))
                            torch.cuda.empty_cache()
                        v=read(target)
                        trials[arm]=v
                        assert v['episode_id']==eid and v['scene']==r['scene'] and v['label']==arm
                        assert v['point']==trials['original']['point']
                        assert v['xyz'][:p['h']+1]==trials['original']['xyz'][:p['h']+1]
                    if stage=='early':before=trials['original']['xyz'][:p['h']+1]
                    else:assert before==trials['original']['xyz'][:len(before)]
                    summary[stage]={k:v['success'] for k,v in trials.items()}
                target=BASE/f'episode-{eid}/result.json' if r['src']=='open' else dest/'native.json'
                if not target.exists():
                    assert r['src']=='extra'
                    update('running',source=r['src'],episode=eid,arm='native')
                    save(target,native_trial(make_world(eid),expert))
                    torch.cuda.empty_cache()
                b=read(target)
                assert (eid,r['scene'],r['original'],100,500,'native',args.expert)==(
                    b['episode_id'],b['scene'],b['instruction'],b['seed'],b['budget'],b['mode'],b['expert'])
                score=dict(eid=eid,seed=100,scene=r['scene'],source=r['src'],success=summary,
                           native=b['success'],native_spl=b['spl'],native_source=str(target.relative_to(ROOT)),
                           utc=utc(),gpu=args.gpu,pid=os.getpid())
                save(dest/'scored.json',score)
                print('SCORED',eid,r['src'],summary,flush=True)


if __name__=='__main__':main()
