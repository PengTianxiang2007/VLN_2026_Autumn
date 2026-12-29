"""Use one GPU per model, with both models hot across development versions."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback
from urllib.parse import urlparse

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
NATIVE=OUT.parent/'run_20261218_native_repeat_01'
SCREEN=NATIVE/'screen'
SOL=HERE.parent/'run_20261218_m192_sol_high_01'
SPLIT=HERE.parent/'run_20261218_m192_01'
sys.path[:0]=[str(ROOT),str(SOL)]
from core.paths import model_environment, model_root, model_python
from core.evo_recovery.service import local_server, reserve, terminate
from core.evo_recovery.memory import save
from scripts.evaluate import check_gpu

def status(phase, **fields):
    data=dict(phase=phase,pid=os.getpid(),utc=time.strftime('%FT%TZ',time.gmtime()),**fields)
    temp=OUT/f'status-{os.getpid()}.tmp'
    temp.write_text(json.dumps(data,indent=2)+'\n')
    temp.replace(OUT/'status.json')
    print(json.dumps(data),flush=True)

def cohorts():
    stages={s:(SCREEN/(s+'.txt')).read_text().split() for s in ('pilot','expand')}
    ids=stages['pilot']+stages['expand']
    assert ids and ids==(SCREEN/'development.txt').read_text().split()
    assert len(set(ids))==len(ids) and set(ids)<=set((SPLIT/'development.txt').read_text().split())
    assert not set(ids).intersection((SPLIT/'confirm.txt').read_text().split())
    return stages

def controller(version):
    if not re.fullmatch('sol[0-9]{2}',version):
        raise ValueError('Expected solNN')
    path=SOL/'run.py' if version=='sol01' else HERE/(version+'.py')
    spec=importlib.util.spec_from_file_location('policy_'+version,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if (mod.MODEL,mod.EFFORT)!=('gpt-6.2-sol','high'):
        raise ValueError('Incorrect Recovery model')
    return mod.SolEpisode,path

def evaluate(version,stage,env,episodes,expert,reader,settings,service):
    import torch
    from core.evo_recovery.habitat import World
    policy,file=controller(version)
    ids=cohorts()[stage]
    base=OUT/version
    base.mkdir(exist_ok=True)
    if (base/'early_stop.json').exists():
        raise ValueError('This version has already early-stopped')
    done={f.parent.name.split('-')[1] for f in base.glob('batch-*/episode-*/result.json')}
    if stage=='expand' and not set(cohorts()['pilot'])<=done:
        raise ValueError('Finish the eligible pilot before expansion')
    src=base/'source'
    src.mkdir(exist_ok=True)
    for f in [file,HERE/'metrics.py',SOL/'run.py']:
        if (src/f.name).exists() and (src/f.name).read_bytes()!=f.read_bytes():
            raise ValueError('Use a fresh version for changed source')
        if not (src/f.name).exists():
            shutil.copy2(f,src/f.name)
    pending=[i for i in ids if i not in done]
    if not pending:
        status('idle',version=version,stage=stage,reason='already scored')
        return
    tag='batch-'+time.strftime('%Y%m%dT%H%M%S',time.gmtime())
    batch=base/tag
    batch.mkdir()
    save(batch/'launch.json',dict(version=version,policy=policy.version,mode='online',
         detector='M192',model='gpt-6.2-sol',effort='high',stage=stage,ids=pending,
         gpu=0,qwen_gpu=1,service=service,seed=settings.seed,budget=settings.budget,
         max_moves=settings.max_moves,max_interventions=settings.max_interventions,
         sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
    for j,i in enumerate(pending):
        status('running',version=version,batch=tag,stage=stage,current=i,
               scored=j+len(ids)-len(pending),scheduled=len(ids))
        # No baseline, prior run answers or final metrics are passed into the episode.
        policy(batch/f'episode-{i}',World(env,episodes[i],settings.seed),expert,reader,None,settings).run()
        torch.cuda.empty_cache()
        subprocess.run([sys.executable,'-B',str(HERE/'metrics.py'),version,stage],check=True)
        if (base/'early_stop.json').exists():
            status('idle',version=version,stage=stage,reason='early_stop')
            return
    status('idle',version=version,stage=stage,reason='stage_complete')

def navigate(run):
    from types import SimpleNamespace
    from core.evo_recovery.experts import Experts
    from core.evo_recovery.habitat import cohort
    from core.evo_recovery.m192_client import LocalReader
    signal.signal(signal.SIGTERM,terminate)
    with reserve(0,30000):
        status('loading_streamvln',service=run.name)
        import habitat
        expert=Experts('streamvln',100)
        while not (run/'selected').exists():
            if os.getppid()==1:
                raise RuntimeError('Supervisor launcher no longer exists')
            time.sleep(1)
        s=cohorts()
        settings=SimpleNamespace(mode='online',expert='streamvln',benchmark='opennav100',
            ids=s['pilot']+s['expand'],budget=500,seed=100,max_interventions=3,max_moves=24)
        cfg,ds=cohort(settings)
        episodes={str(e.episode_id):e for e in ds.episodes}
        with habitat.Env(config=cfg,dataset=ds) as env:
            while not (run/'port').exists():
                if os.getppid()==1:
                    raise RuntimeError('Supervisor launcher no longer exists')
                time.sleep(1)
            port=int((run/'port').read_text())
            python=str(ROOT.parents[2]/'env/qwen27b-vllm/bin/python')
            with LocalReader(python,port) as reader:
                task='sol01 pilot'
                while True:
                    if task.strip()=='quit':
                        return
                    if task.strip():
                        try:
                            version,stage=task.split()
                            evaluate(version,stage,env,episodes,expert,reader,settings,run.name)
                        except Exception as exc:
                            traceback.print_exc()
                            status('failed',task=task,error=str(exc)[:500])
                    task=input('version stage or quit> ')

def launch():
    OUT.mkdir(exist_ok=True,parents=True)
    lock=(OUT/'resident.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    signal.signal(signal.SIGTERM,terminate)
    transition='--after-native' in sys.argv
    if transition:
        from transition import finish_gpu0,wait_gpu1
        status('waiting_for_round2')
        finish_gpu0()
    else:
        cohorts()
    run=OUT/time.strftime('service-%Y%m%dT%H%M%S',time.gmtime())
    run.mkdir()
    check_gpu(0,30000)
    env=model_environment('streamvln',0)
    env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(
        ['nvidia-smi','-i','0','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    argv=[str(model_python('streamvln')),'-Bu',str(HERE/'resident.py'),'worker',str(run)]
    status('starting',service=run.name)
    proc=subprocess.Popen(argv,env=env,cwd=model_root('streamvln'))
    try:
        if transition:
            wait_gpu1()
            subprocess.run([sys.executable,'-B',str(HERE.parent/'run_20261218_native_repeat_01/screen.py')],check=True)
        cohorts()
        (run/'selected').touch()
        check_gpu(1,41000)
        with local_server(1,'route53-qwen27b',run,kv_bytes=10*1024**3,max_seqs=14,eager_read=True) as url:
            tmp=run/'port.tmp'
            tmp.write_text(str(urlparse(url).port))
            tmp.replace(run/'port')
            if proc.wait()!=0:
                raise RuntimeError('See resident.log')
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()
    status('closed')

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='worker':
        navigate(Path(sys.argv[2]))
    else:
        launch()
