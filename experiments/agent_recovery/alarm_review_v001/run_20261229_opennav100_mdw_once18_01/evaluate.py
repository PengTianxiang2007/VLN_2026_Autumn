"""Run the fixed single-response policy over first-alarm prefixes, in five processes."""
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
import fcntl
from getpass import getpass
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import requests

HERE = Path(__file__).resolve().parent
FIRST = HERE.with_name('run_20261229_opennav100_mdw_01')
sys.path.insert(0,str(FIRST))
from common import ROOT, OUT as SOURCE, MODEL, EFFORT, save, read, digest, utc
from core.evo_recovery.alarm_review_once import (
    SYSTEM, VERDICTS, MAX_IMAGES, prepare_input, request_body, parse_verdict,
)

OUT = SOURCE.with_name(HERE.name)
WORKERS = 5
ENDPOINT = 'https://codebot.one/v1/responses'


def prepare():
    original = read(FIRST/'launch.json')
    assert digest(SOURCE/'manifest.json') == original['manifest']
    sources = [ROOT/f for f in original['sources'] if f.startswith('core/') and
               Path(f).name not in ('recovery_responses.py','rsi_harness.py')]
    sources += [ROOT/'core/evo_recovery/alarm_review_once.py', FIRST/'common.py',Path(__file__)]
    policy = dict(system=SYSTEM,verdicts=list(VERDICTS),model=MODEL,effort=EFFORT,
                  endpoint=ENDPOINT,network='direct',tools=[],max_images=MAX_IMAGES,
                  manifest=original['manifest'],sources={str(f.relative_to(ROOT)):digest(f) for f in sources})
    if not (HERE/'launch.json').exists():
        shutil.copyfile(SOURCE/'manifest.json',OUT/'manifest.json')
        shutil.copytree(SOURCE/'snapshots',OUT/'snapshots',dirs_exist_ok=True)
        for f in sources:
            dest=OUT/'source'/f.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(f,dest)
        save(OUT/'policy.json',policy)
        save(HERE/'launch.json',dict(utc=utc(),workers=WORKERS,control=FIRST.name,
             base=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
             policy=digest(OUT/'policy.json'),**{k:v for k,v in policy.items() if k!='system'}))
    assert read(OUT/'policy.json')==policy and digest(OUT/'manifest.json')==policy['manifest']
    assert digest(OUT/'policy.json')==read(HERE/'launch.json')['policy']
    entries = read(OUT/'manifest.json')['entries']
    assert len({e['tag'] for e in entries})==len(entries)==200
    assert sum('frame' in e for e in entries)==121
    jobs=[]
    for item in entries:
        path=OUT/'episodes'/item['tag']/'decision.json'
        if path.exists():
            continue
        if 'frame' not in item:
            save(path,dict(tag=item['tag'],status='no_alarm',calls=0))
        else:
            jobs.append(item)
    return jobs


def init_worker(key):
    global session
    session=requests.Session()
    session.trust_env=False
    session.headers['Authorization']='Bearer '+key


def review(item):
    tag=item['tag']
    dest=OUT/'episodes'/tag
    if (dest/'decision.json').exists():
        return read(dest/'decision.json')
    snapshot=OUT/'snapshots'/(tag+'.json')
    if digest(snapshot)!=item['snapshot']:
        raise ValueError('Alarm snapshot mismatch')
    state,frames=prepare_input(read(snapshot))
    assert state['current_frame']==item['frame'] and state['proposed_stop']==item['stop']
    trial=dest/f'try-{time.time_ns()}'
    save(trial/'initial.json',dict(tag=tag,utc=utc(),pid=os.getpid(),snapshot=item['snapshot'],frames=frames))
    start=time.monotonic()
    body=request_body(state, frames, lambda i:ROOT/item['capture']/f'{i:04d}.png', MODEL,EFFORT)
    sent=time.monotonic()
    try:
        response=session.post(ENDPOINT,json=body,allow_redirects=False,timeout=(60,300))
        if response.status_code!=200:
            error='HTTP '+str(response.status_code)
        else:
            data=response.json()
            save(trial/'usage.json',dict(utc=utc(),model=data.get('model'),
                                        effort=(data.get('reasoning') or {}).get('effort'),usage=data.get('usage')))
            verdict=parse_verdict(data,MODEL,EFFORT)
            record=dict(tag=tag,status='reviewed',frame=item['frame'],stop=item['stop'],
                        snapshot=item['snapshot'],trial=trial.name,calls=1,result=dict(verdict=verdict),
                        seen=[f for f,_ in frames],utc=utc(),seconds=round(time.monotonic()-start,3),
                        api_seconds=round(time.monotonic()-sent,3))
            save(dest/'decision.json',record)
            return record
    except (requests.RequestException,ValueError,KeyError,TypeError) as exc:
        error=type(exc).__name__
    # Do not record headers, credentials, provider error bodies or encoded images.
    failure=dict(tag=tag,status='technical',error=error,utc=utc(),seconds=round(time.monotonic()-start,3))
    save(trial/'failure.json',failure)
    return failure


def main():
    os.umask(0o077)
    for k in list(os.environ):
        if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):
            del os.environ[k]
    OUT.mkdir(exist_ok=True,parents=True)
    lock=(OUT/'queue.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_NB|fcntl.LOCK_EX)
    jobs=prepare()
    if not jobs:
        print('No pending alarms')
        return 0
    print('Single response, direct. Pending:',len(jobs),'workers:',WORKERS,flush=True)
    key=getpass('Codebot key (hidden): ') if sys.stdin.isatty() else sys.stdin.readline().strip()
    if not key:
        raise SystemExit('Empty key')
    start=time.monotonic()
    state=dict(pid=os.getpid(),workers=WORKERS,started=utc(),phase='running',requested=len(jobs),
               reviewed=121-len(jobs),no_alarm=79,errors={},attempts=0)
    status_file=OUT/'status.json'
    if status_file.exists():
        save(OUT/f'status-{time.time_ns()}.json',read(status_file))
    def update():
        state.update(utc=utc(),elapsed=round(time.monotonic()-start,3))
        save(status_file,state)
    update()
    blocked=False
    with ProcessPoolExecutor(max_workers=WORKERS,mp_context=mp.get_context('fork'),
                             initializer=init_worker, initargs=(key,)) as pool:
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
                    active[pool.submit(review,item)]=item
            for _ in range(WORKERS):
                submit()
            while active:
                finished,_=wait(active,return_when=FIRST_COMPLETED)
                for future in finished:
                    item=active.pop(future)
                    result=future.result()
                    tag=item['tag']
                    state['attempts']+=1
                    if result['status']=='reviewed':
                        state['reviewed']+=1
                        state['errors'].pop(tag,None)
                    else:
                        err=result['error']
                        state['errors'][tag]=err
                        if err in ('HTTP 400','HTTP 401','HTTP 402','HTTP 403','HTTP 404','HTTP 422'):
                            blocked=True
                        else:
                            jobs.append(item)
                    update()
                    print(state['utc'],state['reviewed'],tag,result['seconds'],
                          result.get('error') or result['result']['verdict'],flush=True)
                    if not blocked:
                        submit()
    state['phase']='complete' if state['reviewed']==121 else 'incomplete'
    update()
    return int(state['phase']!='complete')


if __name__=='__main__':
    sys.exit(main())
