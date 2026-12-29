"""Read only the Codex usage counters. This never opens an inference thread."""
from contextlib import contextmanager
from pathlib import Path
import fcntl
import json
import os
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
CLI = ROOT.parents[1]/'bin/codex-peng'


def counters():
    with subprocess.Popen([str(CLI),'app-server','--stdio'],cwd='/tmp',
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                          text=True, start_new_session=True) as proc:
        def send(**message):
            proc.stdin.write(json.dumps(message)+'\n')
            proc.stdin.flush()

        def recv(index):
            for line in proc.stdout:
                r=json.loads(line)
                if r.get('id')==index:
                    return r['result']
            raise RuntimeError('Account response unavailable')
        try:
            send(id=1,method='initialize',params=dict(clientInfo=dict(name='quota_check',version='1.0'),
                                                     capabilities=dict(experimentalApi=True)))
            recv(1)
            send(method='initialized')
            send(id=2,method='account/rateLimits/read',params={})
            raw=recv(2)
            limits=(raw.get('rateLimitsByLimitId') or {}).get('codex') or raw['rateLimits']
            windows={k:w['usedPercent'] for k,w in limits.items() if k in ('primary','secondary') and w}
            return dict(utc=time.strftime('%FT%TZ',time.gmtime()),epoch=time.time(),used=max(windows.values()))
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.terminate()


def read_counter(force=False):
    path=OUT/'quota.jsonl'
    with (OUT/'quota.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        data=json.loads(path.read_text().splitlines()[-1]) if path.exists() and path.stat().st_size else {}
        if not force and time.time()-data.get('epoch',0)<(60 if data.get('used',0)>=77 else 180):
            return data
        for attempt in range(3):
            try:
                value=subprocess.check_output(['/usr/bin/python3','-B',str(HERE/'quota.py'),'--read'],
                                              timeout=28,text=True)
                data=json.loads(value)
                with path.open('a') as log:
                    print(json.dumps(data),file=log,flush=True)
                return data
            except Exception:
                if attempt==2:
                    raise
                time.sleep(2)


if __name__=='__main__':
    print(json.dumps(counters() if '--read' in sys.argv else read_counter(force=True)))
