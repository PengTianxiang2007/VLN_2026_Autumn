"""Finish only the GPU-0 pass of the initial sequential job. GPU 1 owns pass 3."""
import json
import os
from pathlib import Path
import signal
import time

HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent/'run_20261218_native_repeat_01'
DATA=HERE.parents[3]/'outputs'/NATIVE.relative_to(HERE.parents[2])

def read(p):
    return json.loads(p.read_bytes())

def active(pid,entry):
    try:
        cmdline=Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        return str(NATIVE/entry).encode() in cmdline and b'--worker' in cmdline
    except FileNotFoundError:
        return False

def finish_gpu0():
    # This run was originally launched with two serial passes before the user
    # assigned the second of them to another worker. Never stop any other job.
    info=read(DATA/'status.json')
    pid=info['worker']
    last=read(DATA/'launch.json')['ids'][-1]
    result=DATA/'round2'/f'episode-{last}'/'result.json'
    while active(pid,'native.py'):
        info=read(DATA/'status.json')
        if info.get('round')==3 or info['phase']=='round_done':
            break
        if info.get('scored',0)==99:
            if result.exists() and result.read_bytes().endswith(b'\n'):
                break
            time.sleep(0.1)
        else:
            time.sleep(10)
    files=list((DATA/'round2').glob('episode-*/result.json'))
    if len(files)!=100 or read(result)['episode_id']!=last:
        raise RuntimeError('Round 2 incomplete; inspect native.log')
    if active(pid,'native.py'):
        assert read(DATA/'status.json')['worker']==pid
        os.kill(pid,signal.SIGTERM)
        while active(pid,'native.py'):
            time.sleep(.25)
    (DATA/'round2_complete.json').write_text(json.dumps(dict(worker=pid,scored=len(files),
             source='round2',round3_owner='GPU 1 native3',utc=time.strftime('%FT%TZ',time.gmtime())))+'\n')

def wait_gpu1():
    while True:
        info=read(DATA/'status3.json')
        if info['phase']=='completed':
            if not active(info['worker'],'round3.py'):
                return
        elif info['phase']=='stopped' or not active(info['worker'],'round3.py'):
            raise RuntimeError('Round 3 incomplete; inspect native3.log')
        time.sleep(1)
