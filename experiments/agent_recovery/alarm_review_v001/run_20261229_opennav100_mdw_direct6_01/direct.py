"""Run the first six frozen alarm reviews directly, one child process per case."""
import getpass
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.with_name('run_20261229_opennav100_mdw_01')
sys.path.insert(0, str(PREVIOUS))
import run
from common import ROOT, OUT as CONTROL, read, save, digest, utc

OUT = CONTROL.with_name(HERE.name)


def worker(item, key):
    run.OUT = OUT
    result = run.case(item, key, None)
    status = {k:result[k] for k in ('tag','status','seconds','calls','error') if k in result}
    save(OUT/'episodes'/item['tag']/'status.json',dict(pid=os.getpid(), **status))
    print(status, flush=True)
    if result['status'] != 'reviewed':
        raise SystemExit(1)


def main():
    os.umask(0o077)
    for k in list(os.environ):
        if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):
            del os.environ[k]
    policy = read(CONTROL/'policy.json')
    assert digest(CONTROL/'policy.json') == read(PREVIOUS/'launch.json')['policy']
    assert digest(CONTROL/'manifest.json') == policy['manifest']
    assert all(digest(ROOT/f)==s for f,s in policy['sources'].items())
    items = [e for e in read(CONTROL/'manifest.json')['entries'] if 'frame' in e][:6]
    tags = [e['tag'] for e in items]
    assert len(set(tags)) == 6
    for e in items:
        old = read(CONTROL/'episodes'/e['tag']/'decision.json')
        assert old['status']=='reviewed' and old['snapshot']==e['snapshot']
    if OUT.exists():
        raise SystemExit('Run directory already exists')
    key = getpass.getpass('Codebot key (hidden): ') if sys.stdin.isatty() else sys.stdin.readline().strip()
    if not key:
        raise SystemExit('Empty input')
    OUT.mkdir(parents=True)
    shutil.copytree(CONTROL/'source',OUT/'source')
    shutil.copyfile(CONTROL/'policy.json',OUT/'control_policy.json')
    shutil.copyfile(__file__,OUT/'source/direct.py')
    (OUT/'snapshots').mkdir()
    for tag in tags:
        shutil.copyfile(CONTROL/'snapshots'/(tag+'.json'),OUT/'snapshots'/(tag+'.json'))
    save(OUT/'manifest.json',dict(entries=items))
    launch = dict(utc=utc(),base=read(PREVIOUS/'launch.json')['base'],workers=6,
                  network='direct',control=PREVIOUS.name,policy=digest(CONTROL/'policy.json'),
                  manifest=digest(OUT/'manifest.json'),runner=digest(Path(__file__)),
                  model=run.MODEL, effort=run.EFFORT,tags=tags)
    save(HERE/'launch.json',launch)
    ctx = mp.get_context('fork')
    procs = [ctx.Process(target=worker,args=(e,key)) for e in items]
    start = time.monotonic()
    for proc in procs:
        proc.start()
    state = dict(phase='running',utc=utc(),pid=os.getpid(),children=dict(zip(tags,[p.pid for p in procs])))
    save(OUT/'status.json',state)
    print(state,flush=True)
    for proc in procs:
        proc.join()
    codes = [p.exitcode for p in procs]
    state.update(phase='incomplete' if any(codes) else 'complete',ended=utc(),
                 seconds=round(time.monotonic()-start,3),exitcodes=codes)
    save(OUT/'status.json',state)
    print(state,flush=True)
    return int(any(codes))


if __name__ == '__main__':
    sys.exit(main())
