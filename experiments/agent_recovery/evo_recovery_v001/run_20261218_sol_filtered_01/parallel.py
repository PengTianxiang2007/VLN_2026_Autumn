"""Run one more resident StreamVLN worker against the existing Qwen endpoint."""
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace

import resident as engine
from core.evo_recovery.memory import save

def main():
    gpu, service = int(sys.argv[1]), sys.argv[2]
    assert gpu in (5, 7) and Path(service).name == service
    server = engine.OUT / service
    port = int((server/'port').read_text())
    if '--worker' not in sys.argv:
        engine.check_gpu(gpu, 30000)
        env = engine.model_environment('streamvln', gpu)
        env['CUDA_VISIBLE_DEVICES'] = subprocess.check_output(
            ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'], text=True).strip()
        argv = [str(engine.model_python('streamvln')), '-Bu', str(Path(__file__).resolve()),
                *sys.argv[1:], '--worker']
        os.chdir(engine.model_root('streamvln'))
        os.execve(argv[0], argv, env)

    def status(phase, **fields):
        row = dict(phase=phase, gpu=gpu, pid=os.getpid(), utc=time.strftime('%FT%TZ',time.gmtime()), **fields)
        tmp = engine.OUT / f'gpu{gpu}.tmp'
        tmp.write_text(json.dumps(row, indent=2)+'\n')
        tmp.replace(engine.OUT/f'gpu{gpu}.json')
        print(row, flush=True)

    def record_launch(path, data):
        assert path.name=='launch.json'
        save(path,dict(data, gpu=gpu, qwen_gpu=1, shared_supervisor=True))
    # Reuse the frozen runner, changing only worker-specific status and launch metadata.
    engine.status,engine.save = status,record_launch
    signal.signal(signal.SIGTERM,engine.terminate)
    with engine.reserve(gpu,30000):
        status('loading_streamvln',service=service)
        import habitat
        from core.evo_recovery.experts import Experts
        from core.evo_recovery.habitat import cohort
        from core.evo_recovery.m192_client import LocalReader
        expert = Experts('streamvln',100)
        stages = engine.cohorts()
        if sys.argv[4] == 'first_release':
            # Restrict scheduling only. The policy is blind to the group and reference scores.
            selected = (engine.HERE/'first_release.txt').read_text().split()
            allowed = stages['pilot'] + stages['expand']
            assert selected and len(selected)==len(set(selected)) and set(selected)<=set(allowed)
            stages['first_release'] = selected
            engine.cohorts = lambda: stages
        settings = SimpleNamespace(mode='online', expert='streamvln', benchmark='opennav100',
            ids=stages['pilot']+stages['expand'], budget=500, seed=100, max_interventions=3, max_moves=24)
        config,dataset = cohort(settings)
        episodes = {str(e.episode_id): e for e in dataset.episodes}
        python = str(engine.ROOT.parents[2]/'env/qwen27b-vllm/bin/python')
        with habitat.Env(config=config,dataset=dataset) as env, LocalReader(python,port) as reader:
            task = ' '.join(sys.argv[3:5])
            while task != 'quit':
                try:
                    version,stage = task.split()
                    if not engine.re.fullmatch('sol[0-9]{2}',version) or stage not in stages:
                        raise ValueError('Unexpected version or development group')
                    with (engine.OUT/(version+'.lock')).open('a') as lock:
                        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
                        primary = json.loads((engine.OUT/'status.json').read_text())
                        if primary['phase']=='running' and primary.get('version')==version:
                            raise ValueError('Already active on GPU 0')
                        engine.evaluate(version,stage,env,episodes,expert,reader,settings,service)
                except Exception as exc:
                    traceback.print_exc()
                    status('failed',task=task,error=str(exc)[:500])
                task = input('version stage or quit> ').strip()
    status('closed')

if __name__=='__main__':
    main()
