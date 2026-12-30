"""Gracefully finish in-flight episodes, then continue the same ledger with the pool."""
import csv
import fcntl
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RUN = HERE.parent/'run_20261230_v3b_transfer_01'
OUT = ROOT/'outputs'/RUN.relative_to(ROOT/'experiments')
ARCHIVE = OUT.parent/HERE.name


def read(p):
    return json.loads(p.read_bytes())


def record(phase, **extra):
    data = dict(phase=phase, utc=time.strftime('%FT%TZ',time.gmtime()), **extra)
    path = ARCHIVE/'transition.json'
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2)+'\n')
    tmp.replace(path)
    print(data,flush=True)


def switch():
    state = read(OUT/'status.json')
    if state['phase']=='complete':
        record('already_complete')
        return 0
    if state['phase']!='running' or state['total']!=400 or state['pid']!=int(sys.argv[1]):
        raise RuntimeError('Previous dispatcher is not the requested running batch')
    old = state['pid']
    fd = os.pidfd_open(old)
    stop = OUT/'halt.json'
    marker = dict(reason='switch to pooled V3-B at episode boundaries', dispatcher=old,
                  controller=os.getpid())
    # Existing workers inspect this file only between complete episodes.
    with stop.open('x') as f:
        json.dump(marker,f)
    record('draining',previous=old,scored=state['scored'])
    poll = select.poll()
    poll.register(fd,select.POLLIN)
    poll.poll()
    os.close(fd)
    final = read(OUT/'status.json')
    if (read(stop)!=marker or final['pid']!=old or
            final['phase'] not in ('interrupted','complete') or
            any(g['active'] or g['exhausted'] or (OUT/k/'halt.json').exists()
                for k,g in final['groups'].items())):
        raise RuntimeError('Unexpected interruption, keeping the stop marker')
    baseline = {}
    for g,info in final['groups'].items():
        with (RUN/g/'paired.csv').open() as f:
            rows = list(csv.DictReader(f))
        baseline[g] = {r['episode']:r['attempt'] for r in rows if r['seed']=='100'}
        if len(baseline[g])!=info['scored'] or len(rows)!=info['scored']:
            raise RuntimeError('Mismatched score ledger')
    (ARCHIVE/'before.json').write_text(json.dumps(dict(state=final,scored=baseline),indent=2)+'\n')
    stop.rename(ARCHIVE/'drained.json')
    if final['scored']==400:
        record('already_complete',previous=old)
        return 0
    with (ARCHIVE/'dispatcher.log').open('ab') as log:
        proc = subprocess.Popen(['bash',str(HERE/'start.sh')],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        record('starting_pool',previous=old,dispatcher=proc.pid,scored=final['scored'])
        code = proc.wait()
    done = read(OUT/'status.json')
    if done['pid']!=proc.pid:
        record('failed_to_start',exit_code=code)
        return 1
    for g,earlier in baseline.items():
        with (RUN/g/'paired.csv').open() as f:
            current = {r['episode']:r['attempt'] for r in csv.DictReader(f)}
        if not earlier.items()<=current.items():
            raise RuntimeError('A previous result was replaced')
    complete = not code and done['scored']==done['total']==400 and done['phase']=='complete'
    record('complete' if complete else 'interrupted',previous=old,dispatcher=proc.pid,
           previous_scored=final['scored'],scored=done['scored'],exit_code=code)
    with (ARCHIVE/'finish.log').open('ab') as log:
        subprocess.run([sys.executable,'-Bu',str(RUN/'finish.py')],cwd=ROOT,
                       stdout=log,stderr=subprocess.STDOUT,check=True)
    return int(not complete)


if __name__=='__main__':
    os.umask(0o077)
    with (ARCHIVE/'transition.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        sys.exit(switch())
