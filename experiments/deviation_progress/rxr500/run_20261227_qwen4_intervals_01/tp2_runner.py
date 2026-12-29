"""Start TP2 replicas of the verified FP8 engine after the preceding timing study."""
import contextlib
import fcntl
import os
from pathlib import Path
import signal
import time
import traceback
from unittest.mock import patch

def main(cfg,score):
    CLOCKS,HERE,OFFLINE,FP8,PREVIOUS=cfg.CLOCKS,cfg.HERE,cfg.OFFLINE,cfg.FP8,cfg.PREVIOUS
    digest,engine,inputs,load,pool=cfg.digest,cfg.engine,cfg.inputs,cfg.load,cfg.pool
    ready,save,utc=cfg.ready,cfg.save,cfg.utc

    def publish(phase,**info):
        save(OFFLINE/'status.json',dict(phase=phase,utc=utc(),pid=os.getpid(),**info))

    def run():
        assert ready() and (PREVIOUS/'tp1-failed.json').is_file()
        assert engine.MODEL.name=='Qwen4-35B-A3B-FP8'
        assert load(engine.MODEL/'config.json')['quantization_config']['quant_method']=='fp8'
        assert len(list(engine.jobs(inputs())))==1000
        snapshot=OFFLINE/('source-'+str(time.time_ns()))
        snapshot.mkdir()
        files=[*HERE.glob('*.py'),HERE/'start.sh',HERE/'inputs.sha.json']
        if Path(__file__).resolve().parent!=HERE:files.append(Path(__file__).resolve())
        if (HERE/'prompts.json').is_file():files.append(HERE/'prompts.json')
        files.extend(FP8/k for k in ('dispatch.py','replay.py','prepare.py'))
        for p in files:
            target=snapshot/p.parent.name/p.name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(p.read_bytes())
        save(snapshot/'hashes.json',{p.parent.name+'/'+p.name:digest(p) for p in files})
        active=[]
        failures=0
        try:
            while True:
                for item in active[:]:
                    p,lock,gs,session=item
                    reason=None
                    if p.poll() is None:
                        reason=pool.stalled(session)
                        if not reason:continue
                    if reason or p.returncode:
                        with contextlib.suppress(ProcessLookupError):
                            os.killpg(p.pid,signal.SIGKILL)
                        p.wait(timeout=30)
                        failures+=1
                    active.remove(item)
                    lock.close()
                    save(session/'exit.json',dict(end=utc(),code=p.returncode,reason=reason))
                done={k:sum(1 for _ in (OFFLINE/k).glob('*/result.json')) for k in CLOCKS}
                if not active and sum(done.values())==1000:
                    publish('scoring',completed=done)
                    score()
                    publish('complete',completed=done)
                    return
                if not active and failures>=3:
                    raise RuntimeError('Repeated failure of FP8 workers')
                if failures<3 and (not active or sum(done.values())<900):
                    used={g for child in active for g in child[2]}
                    try:
                        # Read the previous TP1 test outcome, never allocate a TP1 FP8 worker.
                        choice=pool.try_group(pool.probe(),used,failures)
                    except (OSError,pool.subprocess.SubprocessError) as e:
                        print(utc(),'inventory unavailable',e,flush=True)
                        choice=None
                    if choice:
                        assert len(choice[0])==2
                        with patch.object(pool,'HERE',HERE),patch.object(pool,'OUT',OFFLINE):
                            active.append(pool.start(choice,failures))
                workers=[]
                for p,lock,gs,session in active:
                    path=session/'worker.json'
                    workers.append(dict(pid=p.pid,cards=gs,name=session.name,
                      state=load(path) if path.exists() else dict(phase='loading')))
                publish('running' if active else 'waiting_for_gpus',completed=done,
                        workers=workers,failed_launches=failures,source=snapshot.name)
                time.sleep(15)
        finally:
            for item in active:pool.stop(item)

    guard=(OFFLINE/'dispatch.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def end(sig,frame):raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,end)
    try:run()
    except BaseException:
        publish('interrupted',error=traceback.format_exc())
        raise
