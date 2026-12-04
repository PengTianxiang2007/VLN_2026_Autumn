"""Run the full English Guide cohort with the frozen online-500 evaluator."""
from contextlib import ExitStack
import signal
import socket
import urllib.request
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from argparse import Namespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
WT = Path('/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn')
sys.path.insert(0, str(WT))
from experiments.deviation_progress.rxr30_v006.run_20261201_online_qwen400_01 import run as original
base = original.baseline
frozen = base.OUT

def state(phase, **info):
    base.write_json(OUT/'status.json', dict(phase=phase, planned=3669, pid=os.getpid(), utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), **info))

MODEL = 'route53-qwen27b'
PORT = 46491
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def ready():
    try:
        with LOCAL.open(f'http://127.0.0.1:{PORT}/v1/models', timeout=2) as reply:
            return MODEL in [v['id'] for v in json.load(reply)['data']]
    except (OSError, ValueError, KeyError):
        return False

def claim(stack, gpu):
    lock = stack.enter_context(open(f'/tmp/vln_2026_gpu_{gpu}.lock', 'a'))
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        raise RuntimeError(f'GPU {gpu} project lock held') from exc
    total = int(subprocess.check_output(['nvidia-smi', '-i', str(gpu), '--query-gpu=memory.total',
                                         '--format=csv,noheader,nounits'], text=True))
    base.check_gpu(gpu, total - 1024)

def stop_owned(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()

def deploy(stack):
    spec = WT / 'outputs/model_services/rxr30_qwen_full_20261130T032224Z/gpu0.json'
    command = base.read(spec)['command']
    command[command.index('--port') + 1] = str(PORT)
    env = {k:v for k,v in os.environ.items() if 'proxy' not in k.lower()}
    env.update(CUDA_VISIBLE_DEVICES='0', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               VLLM_NO_USAGE_STATS='1', TOKENIZERS_PARALLELISM='false', OMP_NUM_THREADS='4')
    log = stack.enter_context((OUT/'qwen-service.log').open('a'))
    proc = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    stack.callback(stop_owned, proc)
    state('loading_qwen_gpu0', service_pid=proc.pid)
    while not ready():
        if proc.poll() is not None:
            raise RuntimeError(f'Qwen exited {proc.returncode}; see qwen-service.log')
        time.sleep(5)

def run():
    dataset = Path('/mnt/nas/gezuhao/shared_dataset/Resource_Peng/assets/StreamVLN/rxr/val_unseen/val_unseen_guide.json.gz')
    digest = hashlib.sha256(dataset.read_bytes()).hexdigest()
    source = base.read(original.HERE/'episodes.json')
    assert digest == source['dataset_sha256']
    with gzip.open(dataset) as f:
        rows = [dict(episode_id=str(e['episode_id']), scene_id=e['scene_id'], trajectory_id=e['trajectory_id'], language=e['instruction']['language']) for e in json.load(f)['episodes'] if e['instruction']['language'] in ('en-US','en-IN')]
    ids = {r['episode_id'] for r in rows}
    assert len(ids) == len(rows) == 3669
    assert {str(e['episode_id']) for e in base.read(original.HERE/'cohort500.json')['episodes']} <= ids
    manifest = HERE/'episodes.json'
    base.write_json(manifest, dict(dataset_sha256=digest, habitat_seed=100, episodes=rows))
    pilot = base.read(frozen.parent/'run_20261201_online_qwen2_01/plan.json')
    os.environ['STREAMVLN_VENV'] = str(Path(pilot['command'][0]).parent.parent)
    args = Namespace(backbone='streamvln',benchmark='rxr',gpu=1,sim_gpu=None,mode='physical',resume=None,episodes=0,output=str(OUT/'online'))
    cmd,env,cwd,_ = base.build_command(args)
    cmd[cmd.index('streamvln/streamvln_eval_rxr.py')] = str(frozen/'source/streamvln_eval_rxr.py')
    cmd.extend(['--capture_manifest',str(manifest),'--paired_timing_seed','100','--qwen_supervision',str(frozen/'config.json')])
    env['PYTHONPATH'] = str(frozen/'source/runtime') + os.pathsep + env['PYTHONPATH']
    base.write_json(OUT/'protocol.json',dict(command=cmd,cwd=str(cwd),frozen_protocol=base.read(frozen/'protocol.json'),manifest=str(manifest),count=3669,current_git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))
    for attempt in (1, 2):
        with ExitStack() as stack:
            while True:
                try:
                    claim(stack, 1)
                    reuse_service = ready()
                    if not reuse_service:
                        claim(stack, 0)
                        with socket.socket() as probe:
                            if probe.connect_ex(('127.0.0.1', PORT)) == 0:
                                raise RuntimeError(f'Qwen port {PORT} occupied')
                    break
                except (RuntimeError, BlockingIOError) as exc:
                    stack.close()
                    state('waiting_for_model_gpus', reason=str(exc))
                    time.sleep(30)
            if not reuse_service:
                deploy(stack)
            with (OUT/'online/run.log').open('a') as log:
                worker = subprocess.Popen(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                stack.callback(stop_owned, worker)
                state('navigating',worker_pid=worker.pid,attempt=attempt)
                if worker.wait()==0:break
    else:raise RuntimeError('Navigation failed twice; see online/run.log')
    result=original.report(list(original.measurements(OUT)),manifest,3669)
    base.write_json(OUT/'summary3669.json',result)
    state('completed',scored=result['scored'])

if __name__=='__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    with (OUT/'queue.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:run()
        except Exception as exc:
            state('failed',reason=repr(exc))
            raise
