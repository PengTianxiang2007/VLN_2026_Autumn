"""Re-evaluate every MDW alarm once, reporting only a verdict."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import fcntl
import getpass
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
FIRST = HERE.with_name('run_20261229_opennav100_mdw_01')
sys.path.insert(0, str(FIRST))
import run
import verdict_report as report
import subprocess
from common import ROOT, OUT as CONTROL, read, save, digest, utc

OUT = CONTROL.with_name(HERE.name)
WORKERS = 20


def prepare():
    original = read(FIRST/'launch.json')
    assert original['manifest'] == digest(CONTROL/'manifest.json')
    original_policy = read(CONTROL/'policy.json')
    assert original['policy'] == digest(CONTROL/'policy.json')
    assert run.TOOLS[:-1] == original_policy['tools'][:-1]
    assert run.TOOLS[-1]['inputSchema']['required'] == ['verdict']
    paths = [ROOT/name for name in original['sources']]
    paths.extend([HERE/'rerun.py',HERE/'verdict_report.py'])
    sources = {str(f.relative_to(ROOT)):digest(f) for f in paths}
    for name, saved in original['sources'].items():
        if name != 'core/evo_recovery/alarm_review.py':
            assert sources[name] == saved, name
    policy = dict(original_policy, tools=run.TOOLS, system=run.SYSTEM, sources=sources)
    entries = read(CONTROL/'manifest.json')['entries']
    assert len(entries)==len({e['tag'] for e in entries})==200
    pending = [e['tag'] for e in entries if 'frame' in e]
    quiet = [e['tag'] for e in entries if 'frame' not in e]
    assert (len(pending),len(quiet))==(121,79)
    if not (HERE/'launch.json').exists():
        shutil.copytree(CONTROL/'snapshots', OUT/'snapshots', dirs_exist_ok=True)
        shutil.copyfile(CONTROL/'manifest.json', OUT/'manifest.json')
        for f in paths:
            dest = OUT/'source'/f.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(f,dest)
        save(OUT/'policy.json',policy)
        save(HERE/'launch.json',dict(utc=utc(),workers=WORKERS,network='direct',control=FIRST.name,
             base=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
             policy=digest(OUT/'policy.json'),reused=[],pending=pending,no_alarm=quiet,
             **{k:v for k,v in policy.items() if k not in ('tools','system')}))
    assert read(OUT/'policy.json')==policy
    run.OUT = OUT
    for e in entries:
        if 'frame' not in e:
            run.case(e, None, None)
    cfg = read(HERE/'launch.json')
    assert cfg['manifest']==digest(OUT/'manifest.json') and cfg['policy']==digest(OUT/'policy.json')
    return cfg, [e for e in entries if e['tag'] in cfg['pending'] and
                 not (OUT/'episodes'/e['tag']/'decision.json').exists()]


def init_worker(key):
    global API_KEY
    API_KEY = key
    run.OUT = OUT


def review(item):
    dest = OUT/'episodes'/item['tag']
    save(dest/'worker.json',dict(pid=os.getpid(),utc=utc()))
    result = run.case(item,API_KEY,None)
    return {k:result[k] for k in ('tag','status','seconds','calls','error') if k in result}


def main():
    os.umask(0o077)
    for k in list(os.environ):
        if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):
            del os.environ[k]
    OUT.mkdir(parents=True,exist_ok=True)
    lock = (OUT/'queue.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    cfg,jobs = prepare()
    if jobs:
        print('Direct. New reviews:',len(jobs),'Workers:',WORKERS,flush=True)
        key = getpass.getpass('Codebot key (hidden): ') if sys.stdin.isatty() else sys.stdin.readline().strip()
        if not key:
            raise SystemExit('Empty input')
        start = time.monotonic()
        state = dict(pid=os.getpid(),workers=WORKERS,started=utc(),phase='running',
                     reused=len(cfg['reused']),no_alarm=len(cfg['no_alarm']),requested=len(jobs),
                     new_done=len(cfg['pending'])-len(jobs),errors={})
        def log(**fields):
            state.update(utc=utc(),elapsed=round(time.monotonic()-start,3),
                         reviewed=state['reused']+state['new_done'],**fields)
            save(OUT/'status.json',state)
        log()
        with ProcessPoolExecutor(max_workers=WORKERS,mp_context=mp.get_context('fork'),
                                 initializer=init_worker,initargs=(key,)) as pool:
            for attempt in range(2):
                futures = {pool.submit(review,e):e for e in jobs}
                retry = []
                for future in as_completed(futures):
                    item = futures[future]
                    tag = item['tag']
                    result = future.result()
                    if result['status']=='reviewed':
                        state['new_done']+=1
                        state['errors'].pop(tag,None)
                    else:
                        error = result['error']
                        state['errors'][tag] = error
                        if not any(code in error for code in ('HTTP 401','HTTP 403','HTTP 402')):
                            retry.append(item)
                    log(last=tag)
                    print(state['utc'],state['reviewed'],result,flush=True)
                if not retry:
                    break
                jobs = retry
        log(phase='complete' if state['reviewed']==121 else 'incomplete')
        if state['phase']!='complete':
            return 1
    report.HERE,report.OUT = HERE,OUT
    report.main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
