"""Use spare GPUs for individual GGUF servers, with priority to FP8 and live timing."""
import contextlib
import fcntl
import os
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

from settings import BASE, BIN, CACHE, FP8, FP8_OUT, HERE, OUT, ROOT, VENV
from settings import digest, load, save, utc, verify
from dispatch import probe, lease, stalled, stop

def publish(phase, **info):
    save(OUT/'status.json',dict(utc=utc(),phase=phase,pid=os.getpid(),**info))

def eligible(card):
    return card['healthy'] and not card['pids'] and card['busy']<10 and card['free']>=36500

def pick(cards, taken, excluded):
    for g in sorted(cards,key=lambda g:-cards[g]['free']):
        if g in taken or g in excluded or not eligible(cards[g]):
            continue
        lock=lease([g])
        if not lock:
            continue
        try:
            fresh=probe()
            if g in fresh and eligible(fresh[g]) and cards[g]['uuid']==fresh[g]['uuid']:
                return g,lock,fresh
        except BaseException:
            lock.close()
            raise
        lock.close()

def spawn(choice,slots):
    g,locks,cards=choice
    session=OUT/('worker-'+str(time.time_ns()))
    session.mkdir()
    uuid=cards[g]['uuid']
    command=[str(VENV/'bin/python'),'-Bu',str(HERE/'worker.py'),str(session)]
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=uuid,CUDA_DEVICE_ORDER='PCI_BUS_ID')
    save(session/'launch.json',dict(start=utc(),cards=[g],uuid=uuid,slots=slots,
          inventory=cards,command=command))
    with (session/'engine.log').open('xb') as log:
        p=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,
                           stderr=subprocess.STDOUT,env=env,start_new_session=True)
    print(utc(),'loading',g,p.pid,slots,session.name,flush=True)
    return p,locks,[g],session

def snapshot():
    folder=OUT/('source-'+str(time.time_ns()))
    folder.mkdir()
    files=[*HERE.glob('*.py'),HERE/'start.sh',HERE/'inputs.sha.json',HERE/'iq4-nl-rows.patch']
    files += [FP8/k for k in ('prepare.py','replay.py','dispatch.py','score.py','compare.py')]
    files += [CACHE/'verified.sha256',BASE/'resources/software/qwen4-gguf/build.sh']
    manifest={}
    for p in files:
        name=p.relative_to(BASE)
        dest=folder/name
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes(p.read_bytes())
        manifest[str(name)]=digest(dest)
    manifest['binary']=digest(BIN)
    manifest['inputs']=digest(OUT/'inputs.json')
    save(folder/'provenance.json',manifest)
    return folder.name

def run():
    verify()
    source=snapshot()
    active=[]
    failures=0
    primed=False
    excluded=set()
    last=None
    try:
        while True:
            for item in active[:]:
                p,lock,gs,session=item
                reason=None
                if p.poll() is None:
                    reason=stalled(session)
                    if not reason:
                        continue
                if reason or p.returncode:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(p.pid,signal.SIGKILL)
                    p.wait(timeout=20)
                    if load(session/'launch.json')['inventory'][str(gs[0])]['free']<38900:
                        excluded.update(gs)
                    else:
                        failures+=1
                active.remove(item)
                lock.close()
                save(session/'exit.json',dict(end=utc(),code=p.returncode,reason=reason))
                print(utc(),'exit',gs,p.returncode,reason,flush=True)
            done={a:sum(1 for _ in (OUT/a).glob('*/result.json')) for a in ('adaptive','fixed10')}
            if not active and sum(done.values())==1000:
                publish('scoring',completed=done)
                from score import score
                score()
                from compare_three import compare_three
                compare_three()
                publish('complete',completed=done,source=source)
                print(utc(),'complete',flush=True)
                return
            if not active and failures>=3:
                raise RuntimeError('Three failed workers, inspect individual server and engine logs')
            fp8=load(FP8_OUT/'status.json')
            nf=sum(fp8.get('completed',{}).values())
            phase='waiting_for_fp8'
            # Once FP8 starts draining its final claims it no longer adds pairs.
            if fp8['phase']=='complete' or (fp8['phase']=='running' and nf>=900):
                phase='waiting_for_gpus'
                try:
                    cards=probe()
                except (subprocess.SubprocessError,OSError) as e:
                    print(utc(),'GPU inventory unavailable',str(e),flush=True)
                    time.sleep(10)
                    continue
                taken={g for item in active for g in item[2]}
                limit=sum(c['healthy'] for c in cards.values())
                if len(taken)<limit and (primed or not active) and failures<3 and (not active or sum(done.values())<970):
                    selection=pick(cards,taken,excluded)
                    if selection:
                        active.append(spawn(selection,1 if failures or cards[selection[0]]["free"]<38900 else 2))
            workers=[]
            for p,_,gs,session in active:
                f=session/'worker.json'
                state=load(f) if f.exists() else dict(phase='loading')
                if state.get('calls',0)>0:
                    primed=True
                workers.append(dict(pid=p.pid,name=session.name,cards=gs,state=state))
            if workers:
                phase='running' if any(w['state']['phase']!='loading' for w in workers) else 'loading'
            publish(phase,workers=workers,completed=done,fp8_completed=nf,
                    excluded=sorted(excluded),failed_launches=failures,source=source)
            if last!=(phase,done):
                print(utc(),phase,done,'fp8',nf,flush=True)
                last=(phase,done)
            time.sleep(12)
    finally:
        for item in active:
            stop(item)

if __name__=='__main__':
    lock=(OUT/'dispatch.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def interrupt(sig,frame):
        raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,interrupt)
    try:
        run()
    except BaseException:
        publish('interrupted',error=traceback.format_exc())
        raise
