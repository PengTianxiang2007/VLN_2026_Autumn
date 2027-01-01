"""Read-only model checks and guarded transfer from the live RxR lanes."""
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time

from design import OLD, RXR, PRIOR, OUT, HERE, SOURCE, TARGET, read, check, save, utc
from scripts.evo_workers import claim
from scripts.v3b_pool import broker
from core.paths import model_environment, model_python, model_root
import service

EXPERT = 'asenavln'
PAIRS = ((3,5),(2,7),(1,6))


def allocated():
    values = subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid,used_memory',
              '--format=csv,noheader,nounits'],text=True,timeout=20)
    jobs = {}
    for line in values.splitlines():
        uid,pid,mem = [v.strip() for v in line.split(',')]
        jobs[uid,int(pid)] = int(mem)
    return jobs



def verify_release(info):
    # Let each original owner shut down its own services. Never signal GPU PIDs.
    expected = {p for r in info.values() for p in (r['nav_pid'],r['server'])}
    deadline = time.monotonic()+240
    while expected:
        live = {pid for _,pid in allocated()}
        expected.intersection_update(live)
        if not expected or time.monotonic()>deadline:
            break
        time.sleep(5)
    save(OUT/'release.json',dict(utc=utc(),pending=sorted(expected),verified=not expected))
    return not expected


def launch(script,args,folder,nav,uid,directory):
    env = model_environment(EXPERT,nav)
    env['TRITON_CACHE_DIR'] = str(Path(env['XDG_CACHE_HOME'])/'triton')
    env.update(CUDA_VISIBLE_DEVICES=uid,V3B_POOL_RUNTIME=str(directory))
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/f'client-{time.time_ns()}.log').open('xb') as log:
        return subprocess.Popen([str(model_python(EXPERT)),'-Bu',str(HERE/script),*args,str(os.getpid())],
                  env=env,cwd=model_root(EXPERT),stdin=subprocess.DEVNULL,stdout=log,stderr=log)


def close(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=40)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()



