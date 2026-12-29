"""Repeat the current observation at #38's exact two handoffs."""
from pathlib import Path
import argparse
import os
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BASE=HERE.parent
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PAIR=BASE/'run_20261226_38_semantic'
BEFORE=OUT.parent/PAIR.name
sys.path[:0]=[str(PAIR),str(ROOT),str(BASE)]
from execute import (physical,POSITIONS,REPLAY,digest,save,enter,freeze,resident,claim,utc,read)
CASES='44f7167cabaaa576bcfdc583acf8da33f0f8948599115411b6ccbc416a03fbbd'
PAIR_HASH='94180b4f3478c39528992dd6fc1fc51b2adee8353c6246f22bbe9465c236d434'


def validate(q,pos,z):
    ref=BEFORE/'episodes'/('episode-'+q['eid'])
    p=q['points'][pos]
    h=p['h']
    assert z['state']=='restored' and z['label']=='repeat' and z['command']==q['original']
    assert z['h']==h and z['episode_id']==q['eid'] and z['scene']==q['scene']
    assert z['prelude']==p['actions'] and z['point']['goal_dist']>=3
    assert z['observed_hashes']==[z['point']['rgb']]*8
    assert z['slots']==physical.sample_before(q['t'])
    assert 0<len(z['actions'])<=500-h
    v={'R':z}
    for name,arm in [('H','prefix'),('C','original')]:
        r=v[name]=read(ref/(pos+'_'+arm+'_full.json'))
        assert r['label']==arm and r['state']=='restored'
        assert r['observed_hashes']==(r['prefix_hashes'] if name=='H' else [])
        for k in ('episode_id','scene','h','command','point','slots','prefix_hashes','prelude'):assert r[k]==z[k]
        assert r['xyz'][:h+1]==z['xyz'][:h+1]
    return v


def settings():
    assert digest(BEFORE/'cases.json')==CASES and digest(PAIR/'paired.csv')==PAIR_HASH
    assert digest(REPLAY)=='0ab6efeacf92a7d40e87efd2122fbc7f1e5c048b823c41585682a4982c22b298'
    files=[HERE/p for p in ('repeat.py','start.sh','report_repeat.py')]+[PAIR/'execute.py',
           PAIR/'prepare_pair.py',REPLAY,ROOT/'scripts/evo_replay.py',BASE/'geometry.py',BASE/'paired.py',
           BASE/'run_20261226_04_crossed/report.py',BASE/'run_20261226_19_subgoal/subgoal.py']
    for name in ('evo_handoff','evo_continuation','evo_recovery'):
        files.extend((ROOT/'core'/name).glob('*.py'))
    return dict(cases=CASES,pairs=PAIR_HASH,seed=100,benchmark='r2r',budget=500,expert='streamvln',
                count=86,positions=list(POSITIONS),input='repeat',text='full',
                files={str(f.relative_to(ROOT)):digest(f) for f in sorted(files)})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int)
    parser.add_argument('--sha')
    parser.add_argument('--worker',action='store_true')
    parser.set_defaults(expert='streamvln')
    args=parser.parse_args()
    d=HERE/'design.json'
    if args.gpu is None:
        payload=settings()
        if not d.exists():
            assert not (OUT/'launch.json').exists()
            save(d,dict(utc=utc(),config=payload))
        assert read(d)['config']==payload
        print(read(d)['utc'],digest(d))
        return
    enter(HERE/'repeat.py',args)
    spec=settings()
    assert digest(d)==args.sha and read(d)['config']==spec
    tasks=read(BEFORE/'cases.json')
    assert len(tasks)==len({r['eid'] for r in tasks})==86
    freeze(OUT,[d]+[ROOT/k for k in spec['files']],dict(spec,seal=args.sha))
    with resident(args,[r['eid'] for r in tasks],OUT,benchmark='r2r') as (world,expert,info):
        import torch
        for r in tasks:
            e=r['eid']
            dst=OUT/'episodes'/('episode-'+e)
            with claim(dst) as ok:
                if not ok:continue
                for pos in POSITIONS:
                    info('running',eid=e,arm=pos)
                    out=dst/(pos+'.json')
                    if not out.exists():
                        p=dict(r['points'][pos],original=r['original'])
                        z=physical.rollout(world(e),expert,p,'restored','repeat')
                        validate(r,pos,z)
                        save(out,z)
                        torch.cuda.empty_cache()
                    else:validate(r,pos,read(out))
                save(dst/'scored.json',dict(seed=100,eid=e,scene=r['scene'],pid=os.getpid(),
                     gpu=args.gpu,utc=utc(),seal=args.sha))
                print('SCORED',e,flush=True)


if __name__=='__main__':main()
