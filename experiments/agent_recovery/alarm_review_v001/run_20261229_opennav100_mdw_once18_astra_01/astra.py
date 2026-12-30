"""Run the user-selected frozen review policy with Astra high, gated by one scored call."""
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
import fcntl
from getpass import getpass
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
BASE = HERE.with_name('run_20261229_opennav100_mdw_once18_01')
sys.path.insert(0,str(BASE))
import evaluate as frozen
from common import read, save, digest, utc, ROOT

MODEL = 'gpt-6.3-astra'
WORKERS = 10
OUT = frozen.OUT.with_name(HERE.name)
BASE_OUT = frozen.OUT


def prepare():
    lock=read(BASE/'locked.json')
    assert digest(BASE/'locked.json')==read(HERE.parents[1]/'current_best.json')['alarm_review']['lock_sha256']
    for path,sha in lock['policy']['sources'].items():
        assert digest(ROOT/path)==sha, path
    assert lock['policy']['model']=='gpt-6.2-sol' and lock['policy']['effort']=='high'
    frozen.HERE, frozen.OUT, frozen.MODEL, frozen.WORKERS = HERE, OUT, MODEL, WORKERS
    jobs=frozen.prepare()
    # Every policy field except the requested model, including images and prompt code, must match.
    assert read(OUT/'policy.json')==dict(lock['policy'],model=MODEL)
    script=Path(__file__).resolve()
    wrapper=dict(baseline=str(BASE.relative_to(ROOT)),lock=digest(BASE/'locked.json'),
                 runner=digest(script),workers=WORKERS,model=MODEL,effort=frozen.EFFORT)
    if not (HERE/'control.json').exists():
        dest=OUT/'source'/script.relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(script,dest)
        save(HERE/'control.json',wrapper)
    assert read(HERE/'control.json')==wrapper
    return jobs


def main():
    os.umask(0o077)
    for k in list(os.environ):
        if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):
            del os.environ[k]
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'queue.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_NB|fcntl.LOCK_EX)
    jobs=prepare()
    if not jobs:
        print('No pending reviews')
        return 0
    print('Verified frozen policy. Pending:',len(jobs),'model:',MODEL,'effort:',frozen.EFFORT,flush=True)
    key=getpass('Codebot key (hidden): ') if sys.stdin.isatty() else sys.stdin.readline().strip()
    if not key:
        raise SystemExit('Empty key')
    start=time.monotonic()
    state=dict(pid=os.getpid(),workers=WORKERS,started=utc(),phase='checking',requested=len(jobs),
               reviewed=121-len(jobs),no_alarm=79,errors={},attempts=0)
    path=OUT/'status.json'
    if path.exists():
        save(OUT/f'status-{time.time_ns()}.json',read(path))
    def update():
        state.update(utc=utc(),elapsed=round(time.monotonic()-start,3))
        save(path,state)
    def record(r):
        state['attempts']+=1
        if r['status']=='reviewed':
            state['reviewed']+=1
            state['errors'].pop(r['tag'],None)
        else:
            state['errors'][r['tag']]=r['error']
        update()
        print(state['utc'],state['reviewed'],r['tag'],r['seconds'],r.get('error') or r['result']['verdict'],flush=True)
    update()
    fatal={'HTTP 400','HTTP 401','HTTP 402','HTTP 403','HTTP 404','HTTP 422'}
    with ProcessPoolExecutor(max_workers=WORKERS,mp_context=mp.get_context('fork'),
                             initializer=frozen.init_worker,initargs=(key,)) as pool:
        probe=jobs.pop(0)
        for attempt in range(3):
            r=pool.submit(frozen.review,probe).result()
            record(r)
            if r['status']=='reviewed':
                usage=read(OUT/'episodes'/r['tag']/r['trial']/'usage.json')
                state['test']=dict(tag=r['tag'],model=usage['model'],effort=usage['effort'])
                print('Confirmed',state['test'],flush=True)
                break
            if r['error'] in fatal or r['error']=='ValueError' or attempt==2:
                state['phase']='blocked'
                update()
                return 1
            time.sleep(2**(attempt+1))
        state['phase']='running'
        update()
        blocked=False
        for attempt in range(3):
            if not jobs or blocked:
                break
            if attempt:
                time.sleep(2**attempt)
            queue=iter(jobs)
            active={}
            jobs=[]
            def submit():
                item=next(queue,None)
                if item is not None:
                    active[pool.submit(frozen.review,item)]=item
            for _ in range(WORKERS):
                submit()
            while active:
                finished,_=wait(active,return_when=FIRST_COMPLETED)
                for future in finished:
                    item=active.pop(future)
                    r=future.result()
                    record(r)
                    if r['status']!='reviewed':
                        if r['error'] in fatal:
                            blocked=True
                        else:
                            jobs.append(item)
                    if not blocked:
                        submit()
    state['phase']='complete' if state['reviewed']==121 else 'incomplete'
    update()
    return int(state['phase']!='complete')


if __name__=='__main__':
    sys.exit(main())
