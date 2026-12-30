"""Start the three arms after the initial 400 paired tasks, before RxR D/E."""
import csv
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from prepare import HERE, ROOT, ARMS

OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
FIRST = HERE.parent/'run_20261230_v3b_transfer_01'
SIZES = {'asena_open100':100,'stream_rxr150':150,'asena_rxr150':150}


def read(file):
    return json.loads(file.read_bytes()) if file.is_file() else {}


def complete(run, counts, state):
    total = sum(counts.values())
    if (state.get('phase')!='complete' or state.get('total')!=total or
            state.get('scored')!=total or set(state.get('groups',{}))!=set(counts)):
        return False
    for group,n in counts.items():
        s = state['groups'][group]
        if (s['phase']!='complete' or s['scored']!=n or s['total']!=n or
                s['active'] or s['exhausted']):
            return False
        ids = (run/group/'episodes.txt').read_text().split()
        with (run/group/'paired.csv').open() as f:
            pairs = [(r['episode'],r['seed']) for r in csv.DictReader(f)]
        if len(pairs)!=n or len(ids)!=n or len(set(ids))!=n or set(pairs)!={(i,'100') for i in ids}:
            return False
    return True


def ready():
    return complete(FIRST, SIZES, read(OUT.parent/FIRST.name/'status.json'))


def summary(run):
    root = OUT.parent/run.name
    state = read(root/'status.json')
    c = read(root/'concurrency.json')
    pairs = [tag for g in state.get('groups',{}).values() for tag in g['active']]
    phase = state.get('phase') or read(root/'dependency.json').get('phase','pending')
    if phase in ('running','waiting_for_idle_pair') and not Path('/proc',str(state['pid'])).is_dir():
        phase = 'dispatcher_exited'
    return dict(phase=phase, scored=state.get('scored',0), pairs=pairs,
                codex=c.get('active',0),peak=c.get('peak',0),limits=c.get('rate_signals',0),
                cap=c.get('cap',10),worker_errors=sum(g['worker_errors'] for g in state.get('groups',{}).values()))


def gpu_snapshot():
    try:
        rows = subprocess.check_output(['nvidia-smi','--query-gpu=index,memory.free,utilization.gpu',
                    '--format=csv,noheader,nounits'],text=True,timeout=12).splitlines()
        return {i:dict(free_mib=int(f),util=int(u)) for i,f,u in
                (map(str.strip,row.split(',')) for row in rows)}
    except (OSError,subprocess.SubprocessError,ValueError):
        return {}


def record(phase,**fields):
    now = time.strftime('%FT%TZ',time.gmtime())
    state = dict(phase=phase,pid=os.getpid(),utc=now,total=300,predecessor=FIRST.name,**fields)
    last = read(OUT/'dependency.json')
    if any(last.get(k)!=v for k,v in state.items() if k!='utc'):
        print(now,phase,fields,flush=True)
        with (OUT/'tracking.jsonl').open('a') as f:
            f.write(json.dumps(state)+'\n')
    state['gpus'] = gpu_snapshot()
    tmp = OUT/'.monitor.tmp'
    tmp.write_text(json.dumps(state,indent=2)+'\n')
    tmp.replace(OUT/'dependency.json')


def main():
    os.umask(0o077)
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'dependency.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if complete(HERE,{g:100 for g in ARMS},read(OUT/'status.json')):
            return 0
        while True:
            if any((p/'halt.json').exists() for p in [OUT]+[OUT/g for g in ARMS]):
                record('cancelled')
                return 1
            try:
                if ready():
                    break
                record('waiting_for_400',transfer=summary(FIRST))
            except (OSError,json.JSONDecodeError,csv.Error,KeyError) as e:
                print(time.strftime('%FT%TZ',time.gmtime()),'retry state read',type(e).__name__,flush=True)
            time.sleep(30)
        record('starting',previous_scored=400)
        with (OUT/'dispatcher.log').open('ab') as f:
            proc = subprocess.Popen(['bash',str(HERE/'start.sh')],cwd=ROOT,
                                    stdout=f,stderr=subprocess.STDOUT)
            while proc.poll() is None:
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    record('dispatched',dispatcher=proc.pid,ablation=summary(HERE))
        final = read(OUT/'status.json')
        if final.get('pid')!=proc.pid:
            record('launcher_failed',exit_code=proc.returncode)
            return 1
        done = not proc.returncode and complete(HERE,{g:100 for g in ARMS},final)
        record('complete' if done else 'interrupted',exit_code=proc.returncode,ablation=summary(HERE))
        with (OUT/'report.log').open('ab') as f:
            subprocess.run([sys.executable,'-Bu',str(HERE/'finish.py')],cwd=ROOT,
                           stdout=f,stderr=subprocess.STDOUT,check=True)
        return int(not done)


if __name__=='__main__':
    sys.exit(main())
