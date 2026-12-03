"""Continue the paired handoff run on two independent, stateful policies."""
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import run_rxr_branch_handoff as h

OUT=h.OUT
PAR=OUT/'parallel'
def worker(gpu):
    mode=('original','rewritten')[gpu]
    source=h.read(h.SOURCE/'manifest.json')
    endpoint,key=h.online.credentials()
    os.environ['JEV_API_KEY']=key
    cfg=dict(h.DEFAULTS,model=h.MODEL,reasoning_effort='medium',movement_budget=h.CAP,jev_endpoint=endpoint)
    ready=PAR/'service/ready.json' if gpu and not os.environ.get('RXR_SHARE_GPU0') else h.service
    url='http://127.0.0.1:'+str(h.read(ready)['port'])
    for eid in h.read(OUT/'plan.json')['ids']:
        dest=OUT/eid
        shared=dest/'first'
        if (dest/mode/'score.json').exists() or (dest/(mode+'_technical.json')).exists():continue
        if gpu:
            while not (shared/'handoff.json').exists() and not (dest/'technical.json').exists():time.sleep(1)
        if (dest/'technical.json').exists():continue
        dest.mkdir(exist_ok=True)
        env=None
        try:
            data=h.read(Path(source['dataset'])/(eid+'.json'))
            det=h.abl.reviewdir('full',eid,source)
            alarm=h.read(det/'outcome.json');frame=alarm['alarm_available_frame'];f=data['frames'][frame]
            case=dict(episode_id=eid,parent=h.read(det/'review/codex/session.json')['thread_id'],rollback_target=alarm['rollback_target'],alarm_available_frame=frame,pose=f['pose'],image=str(Path(source['image_root'])/f['path']),original=source['episodes'][eid]['original'])
            # Each lane sees only its own physical GPU, at local CUDA index zero.
            env,episodes=h.abl.create_env(source,eid,0);ep=episodes[eid]
            if not gpu and not (shared/'handoff.json').exists():
                h.save(PAR/'gpu0.json',dict(episode_id=eid,phase='shared_correction',utc=h.now()))
                h.correct(env,ep,shared,case,data['instruction_en'],'Use the frozen prefix review in this thread.',h.CAP,True)
            if not h.read(shared/'handoff.json')['declared']:
                env.current_episode=ep;env.reset()
            h.save(PAR/f'gpu{gpu}.json',dict(episode_id=eid,phase=mode,utc=h.now()))
            # The first GPU1 trial can overlap the old scheduler's exit. Publish atomically.
            staging=PAR/(eid+'_'+mode)
            h.arm(env,ep,staging,case,shared,data['instruction_en'],mode,cfg,url)
            if gpu and eid==first:
                while not (PAR/'transition.json').exists():time.sleep(.2)
            staging.rename(dest/mode)
        except Exception:
            name='technical.json' if not gpu and not (shared/'handoff.json').exists() else mode+'_technical.json'
            h.save(dest/name,dict(error=traceback.format_exc(),utc=h.now()))
        finally:
            if env:env.close()
    h.save(PAR/f'done{gpu}.json',dict(utc=h.now()))

def transition():
    old=h.read(OUT/'launcher.json')['pid']
    fd=os.pidfd_open(old)
    assert Path(f'/proc/{old}/cmdline').read_bytes().split(b'\0')[-3:-1]==[str(Path(h.__file__).resolve()).encode(),b'run']
    d=OUT/first
    while not (d/'original/score.json').exists() and not (d/'original_technical.json').exists():
        if select.select([fd],[],[],.15)[0]:raise RuntimeError('Serial worker exited before first arm completed')
    # Retire this run's serial coordinator after its committed A result.
    signal.pidfd_send_signal(fd,signal.SIGSTOP)
    descendants=[]
    def collect(pid):
        for t in Path(f'/proc/{pid}/task').glob('*/children'):
            try:kids=t.read_text().split()
            except FileNotFoundError:continue
            for k in kids:
                try:
                    child=os.pidfd_open(int(k)); signal.pidfd_send_signal(child,signal.SIGSTOP)
                except ProcessLookupError:continue
                descendants.append(child);collect(int(k))
    collect(old)
    for child in reversed([fd]+descendants):
        try:signal.pidfd_send_signal(child,signal.SIGKILL)
        except ProcessLookupError:pass
        os.close(child)
    if (d/'rewritten').exists():(d/'rewritten').rename(PAR/'serial_transition_partial')
    h.save(PAR/'transition.json',dict(utc=h.now(),preserved=first))

def spawn(cmd,env,name,cwd):
    with (PAR/(name+'.log')).open('xb') as f:return subprocess.Popen(cmd,env=env,cwd=cwd,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
first=h.read(OUT/'plan.json')['ids'][0]
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='submit':
        PAR.mkdir()
        p=spawn([sys.executable,'-Bu',__file__,'coordinate'],os.environ.copy(),'coordinate',h.ROOT)
        print(p.pid)
    elif cmd=='coordinate':
        py=h.online.command(PAR)[0];env=h.online.environment(1)
        svc=spawn([py,'-Bu',str(h.online.ARCH/'benchmarks/vlnverse/runner/service.py'),'--method','StreamVLN','--checkpoint',str(h.online.CHECKPOINT),'--output',str(PAR/'service'),'--smoke-steps','0'],env,'service',h.online.ARCH)
        try:
            a=spawn(['/usr/bin/python3','-Bu',__file__,'original'],h.online.environment(0),'original',h.online.BACKBONE)
            while not (PAR/'service/ready.json').exists():
                if svc.poll() is not None:raise RuntimeError('GPU1 model load failed')
                time.sleep(1)
            b=spawn([py,'-Bu',__file__,'rewritten'],env,'rewritten',h.online.BACKBONE)
            h.save(PAR/'launch.json',dict(gpu0=a.pid,gpu1=b.pid,service=svc.pid,utc=h.now()))
            rc=b.wait()
            if rc:raise RuntimeError('GPU1 worker failed')
        finally:
            if svc.poll() is None:svc.terminate();svc.wait()
        if a.wait():raise RuntimeError('GPU0 worker failed')
        h.save(OUT/'finished.json',dict(utc=h.now(),scores=len(list(OUT.glob('[0-9]*/*/score.json')))))
    elif cmd=='original':
        transition()
        py=h.online.command(PAR)[0]
        os.execve(py,[py,'-Bu',__file__,'lane0'],h.online.environment(0))
    elif cmd=='lane0':worker(0)
    else:worker(1)
