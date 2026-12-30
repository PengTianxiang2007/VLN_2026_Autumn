"""One local dependency. Sleep without taking a GPU until all three StreamVLN memory ablations finish."""
import csv
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BEFORE=HERE.parent/'run_20261230_v3b_opennav_memory_01'
PREV=OUT.parent/BEFORE.name
SIZES={'no_spatiotemporal':100,'no_progress':100,'neither':100}


def read(p):
    return json.loads(p.read_bytes()) if p.is_file() else {}


def ready(state=None):
    s=read(PREV/'status.json') if state is None else state
    if s.get('phase')!='complete' or s.get('total')!=300 or s.get('scored')!=300:
        return False
    if set(s['groups'])!=set(SIZES):
        return False
    for name,n in SIZES.items():
        g=s['groups'][name]
        if g['phase']!='complete' or g['total']!=n or g['scored']!=n or g['active'] or g['exhausted']:
            return False
        folder=BEFORE/name
        ids=(folder/'episodes.txt').read_text().split()
        with (folder/'paired.csv').open() as f:
            rows=list(csv.DictReader(f))
        if len(rows)!=n or len(ids)!=n or len(set(ids))!=n or {(r['episode'],r['seed']) for r in rows}!={(i,'100') for i in ids}:
            return False
    return True


def record(phase,**fields):
    data=dict(phase=phase,utc=time.strftime('%FT%TZ',time.gmtime()),pid=os.getpid(),
              predecessor=BEFORE.name,total=600,**fields)
    tmp=OUT/'.dependency.tmp'
    tmp.write_text(json.dumps(data,indent=2)+'\n')
    tmp.replace(OUT/'dependency.json')
    print(data['utc'],phase,fields,flush=True)


def main():
    os.umask(0o077)
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/'dependency.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (OUT/'status.json').exists() and read(OUT/'status.json')['phase']=='complete':
            return 0
        last=None
        while True:
            if (OUT/'halt.json').exists() or any((OUT/k/'halt.json').exists() for k in ('asena_rxr300','stream_rxr300')):
                record('cancelled')
                return 1
            try:
                s=read(PREV/'status.json')
                if ready(s):
                    break
            except (OSError,json.JSONDecodeError,csv.Error) as error:
                if last!='retry':
                    record('waiting_for_ablations',read_error=str(error))
                    last='retry'
                time.sleep(30)
                continue
            key=(s.get('phase','pending'),s.get('scored',0))
            if key!=last:
                record('waiting_for_ablations',previous_phase=key[0],previous_scored=key[1])
                last=key
            time.sleep(30)
        record('starting',previous_scored=300,previous_finished=s['utc'])
        with (OUT/'dispatcher.log').open('ab') as f:
            proc=subprocess.Popen(['bash',str(HERE/'start.sh')],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
            record('dispatched',dispatcher=proc.pid,previous_scored=300)
            code=proc.wait()
        status=OUT/'status.json'
        if not status.exists() or read(status)['pid']!=proc.pid:
            record('launcher_failed',exit_code=code)
            return 1
        done=read(status)
        complete=(code==0 and done['phase']=='complete' and done['scored']==done['total']==600)
        record('complete' if complete else 'interrupted',exit_code=code,scored=done['scored'])
        with (OUT/'report.log').open('ab') as f:
            subprocess.run([sys.executable,'-Bu',str(HERE/'finish.py')],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
        return int(not complete)


if __name__=='__main__':
    sys.exit(main())
