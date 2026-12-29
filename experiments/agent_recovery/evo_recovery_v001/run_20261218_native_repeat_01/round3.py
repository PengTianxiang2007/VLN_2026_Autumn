"""Third native run on GPU 1. Scores are never used for navigation."""
import json
import os
import signal
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0,str(ROOT))
from core.paths import resource_root, model_python, model_environment, model_root
from core.evo_recovery.service import reserve,terminate
from scripts.run_evo_recovery import cohort, World, Experts, run_case
from core.evo_recovery.memory import save

def update(phase,**fields):
    obj=dict(phase=phase,worker=os.getpid(),utc=time.strftime('%FT%TZ',time.gmtime()),gpu=1,**fields)
    tmp=OUT/'status3.tmp'
    tmp.write_text(json.dumps(obj,indent=2)+'\n')
    tmp.replace(OUT/'status3.json')
    print(json.dumps(obj),flush=True)

def main():
    if '--worker' not in sys.argv:
        env=model_environment('streamvln',1)
        env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(['nvidia-smi','-i','1','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
        os.chdir(model_root('streamvln'))
        python=str(model_python('streamvln'))
        os.execve(python,[python,'-Bu',str(HERE/'round3.py'),'--worker'],env)
    signal.signal(signal.SIGTERM,terminate)
    manifest=resource_root()/'assets/StreamVLN/opennav100/episodes.json'
    episodes=json.loads(manifest.read_text())['episodes']
    ids=[str(r['episode_id']) for r in sorted(episodes,key=lambda r:r['scene_id'])]
    assert len(ids)==len(set(ids))==100
    cfg=SimpleNamespace(ids=ids,benchmark='opennav100',expert='streamvln',mode='native',budget=500,seed=100,gpu=1)
    with reserve(1,30000):
        update('loading')
        import habitat
        import torch
        config,ds=cohort(cfg)
        if not (OUT/'launch3.json').exists():
            save(OUT/'launch3.json',dict(vars(cfg),rounds=[3],commit=subprocess.check_output(
                ['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()))
            src=OUT/'source3'
            shutil.copytree(ROOT/'core/evo_recovery',src,ignore=shutil.ignore_patterns('__pycache__'))
            for file in [Path(__file__),ROOT/'core/rxr_handoff.py',ROOT/'scripts/run_evo_recovery.py',
                         model_root('streamvln')/'streamvln/streamvln_eval_rxr.py']:
                shutil.copyfile(file,src/file.name)
        assert read_args(OUT/'launch3.json')==vars(cfg)
        expert=Experts(cfg.expert,cfg.seed)
        for k in (3,):
            rd=OUT/'native3'
            rd.mkdir(exist_ok=True)
            with habitat.Env(config=config,dataset=ds) as env:
                for j,ep in enumerate(ds.episodes):
                    i=str(ep.episode_id)
                    folder=rd/f'episode-{i}'
                    if (folder/'result.json').exists():
                        row=json.loads((folder/'result.json').read_bytes())
                        assert row['episode_id']==i and row['seed']==100 and row['mode']=='native'
                        continue
                    if folder.exists():
                        folder.rename(rd/f'incomplete-{i}-{time.time_ns()}')
                    update('running',round=k,scored=j,current=i)
                    result=run_case(cfg,folder,World(env,ep,cfg.seed),expert,None,None)
                    assert result['episode_id']==i and not (result['model_calls'] or result['takeovers'])
                    torch.cuda.empty_cache()
            assert len(list(rd.glob('episode-*/result.json')))==100
            update('round_done',round=k,scored=100)
        update('completed',scored=100)
        while not (OUT/'handover1').exists() and len(list((OUT/'round2').glob('episode-*/result.json')))<100:
            time.sleep(2)

def read_args(path):
    data=json.loads(path.read_text())
    return {k:v for k,v in data.items() if k not in ('rounds','commit')}

if __name__=='__main__':
    try:
        main()
    except BaseException as exc:
        if not isinstance(exc,BlockingIOError):
            update('stopped',error=str(exc)[:300])
        raise
