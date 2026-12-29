"""Run live M192. Positive intervention limits enable fixed10 STOP recovery."""
import argparse
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from common import EXPERTS, DATASETS, HERE, tasks
from core.paths import model_environment, model_root, model_python

# Match the intervention budget in scripts/run_m192_recovery.py. Physical
# corrections remain opt-in. The historical timing launcher explicitly passes 0.
DEFAULT_INTERVENTIONS=3

def config(expert, group, rows, *, max_interventions=DEFAULT_INTERVENTIONS, max_moves=0):
    return SimpleNamespace(expert=EXPERTS[expert],benchmark=DATASETS[group],seed=100,
          budget=500,ids=[r['episode'] for r in rows],mode='online',
          max_interventions=max_interventions,max_moves=max_moves)

def dataset(cfg, rows):
    from core.evo_recovery.habitat import cohort
    settings, ds = cohort(cfg)
    assert len(rows)==len(ds.episodes)>0
    for ep,c in zip(ds.episodes,rows):
        assert str(ep.episode_id)==c['episode'] and Path(ep.scene_id).stem==c['scene'],(c,ep.scene_id)
        assert ep.instruction.instruction_text.strip()==c['instruction'],(c,ep.instruction.instruction_text)
    return settings, ds

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('expert',choices=EXPERTS)
    parser.add_argument('session',help='Session directory or check')
    parser.add_argument('socket',nargs='?')
    parser.add_argument('--max-interventions',type=int,default=DEFAULT_INTERVENTIONS,
                        help='STOP recovery budget per episode. Zero keeps the passive timing panel.')
    parser.add_argument('--max-moves',type=int,default=0,help='Physical moves per recovery.')
    parser.add_argument('--internal',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    expert,mode=args.expert,args.session
    if mode!='check' and not args.socket:
        parser.error('Supply the live detector socket')
    if min(args.max_interventions,args.max_moves)<0 or (args.max_moves and not args.max_interventions):
        parser.error('Invalid recovery limits')
    name=EXPERTS[expert]
    if not args.internal:
        gpu='' if mode=='check' else os.environ['CUDA_VISIBLE_DEVICES']
        env=model_environment(name)
        env['CUDA_VISIBLE_DEVICES']=gpu
        os.chdir(model_root(name))
        cmd=[str(model_python(name)),'-Bu',str(HERE/'nav.py'),*sys.argv[1:],'--internal']
        os.execve(cmd[0],cmd,env)
    if mode=='check':
        for g in DATASETS:
            rows=[c for c in tasks() if c['expert']==expert and c['group']==g]
            dataset(config(expert,g,rows),rows)
            print('matched',expert,g,len(rows))
        return
    from runner import run
    run(expert,Path(mode),args.socket,config,dataset,max_interventions=args.max_interventions,
        max_moves=args.max_moves)

if __name__=='__main__': main()
