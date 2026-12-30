"""Keep in-flight worlds at an existing retry boundary during a Codebot network outage."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import fcntl
import http.client
import json
import os
from pathlib import Path
import signal
import sys
import time

SCRIPT=Path(__file__).resolve().parents[1]/'pipeline.py'
RUN=SCRIPT.parent.parent
DIR=Path(sys.argv[1]).resolve()
OUT=DIR.parent
OWNER=1499635

def read(p):
    return json.loads(p.read_bytes())

def event(name,**values):
    print(json.dumps(dict(utc=time.strftime('%FT%TZ',time.gmtime()),event=name,**values)),flush=True)

def route():
    # Direct TLS, no credentials or model requests. An auth challenge proves reachability.
    c=http.client.HTTPSConnection('codebot.one',timeout=7)
    try:
        c.request('GET','/v1/models',headers={'Connection':'close'})
        code=c.getresponse().status
        return code in (200,401,403,404,405),code
    except (OSError,http.client.HTTPException) as ex:
        return False,type(ex).__name__
    finally:
        c.close()

def candidates():
    state=read(OUT/'status.json')
    if state['pid']!=OWNER or state['phase']!='running':
        return None
    entries=[]
    for g,s in state['groups'].items():
        if (OUT/g/'halt.json').exists():
            return None
        for ep in read(RUN/g/'summary.json')['in_progress']:
            parent=s['active'].get(ep['worker'])
            if not parent:
                continue
            folder=OUT/g/'episodes'/ep['episode']
            for start in folder.glob('attempt-*/start.json'):
                if read(start)['pid']==ep['pid'] and not (start.parent/'failure.json').exists():
                    entries.append((g,ep,parent,start.parent))
    return entries

def valid(proc,g,ep,parent):
    args=(proc/'cmdline').read_bytes().decode().split('\0')
    return (str(SCRIPT) in args and int((proc/'stat').read_text().split()[3])==parent and
            Path('/proc',str(parent),'stat').read_text().split()[3]==str(OWNER) and
            all(flag in args and args[args.index(flag)+1]==expected for flag,expected in
                [('--root',str(RUN)),('--group',g),('--worker',ep['worker']),('--lane',ep['lane'])]))

def resume(held,cause):
    for pid,(fd,start) in list(held.items()):
        try:
            signal.pidfd_send_signal(fd,signal.SIGCONT)
            event('resumed',pid=pid,seconds=round(time.monotonic()-start,2),cause=cause)
        except ProcessLookupError:
            event('driver_gone',pid=pid)
        finally:
            os.close(fd)
            del held[pid]

def boundary(g,ep,parent,folder,held,seen):
    pid=ep['pid']
    if pid in held or (folder.parent/'scored.json').exists():
        return
    logs=sorted(folder.glob('alarm-*/api_retries.jsonl'))
    if not logs:
        return
    path=logs[-1]
    st=path.stat()
    if time.time()-st.st_mtime>16 or seen.get(path)==st.st_mtime_ns:
        return
    items=[json.loads(line) for line in path.read_bytes().splitlines()]
    if len(items)<2:
        return
    a,b=items[-2:]
    if not (2<=b['attempt']<=5 and a['attempt']+1==b['attempt'] and a['exchange']==b['exchange']
            and a['stage']==b['stage'] and all(v['reason'] in ('ConnectionError','ConnectTimeout') for v in (a,b))):
        return
    if ep['lane'] not in read(OUT/'concurrency.json')['active_stages']:
        return
    proc=Path('/proc',str(pid))
    fd=os.pidfd_open(pid)
    try:
        if not valid(proc,g,ep,parent) or (proc/'stat').read_text().split()[2] in ['T','t','Z']:
            return
        # Only stop during the retry sleep for a failed connection, never during a tool or motion.
        age=time.time()-datetime.fromisoformat(b['at']).timestamp()
        if not 0<=age<b['delay_s']-.25 or path.stat().st_mtime_ns!=st.st_mtime_ns:
            return
        signal.pidfd_send_signal(fd,signal.SIGSTOP)
        held[pid]=(fd,time.monotonic())
        seen[path]=st.st_mtime_ns
        event('waiting_for_connection',group=g,episode=ep['episode'],pid=pid,attempt=b['attempt'],stage=b['stage'])
    finally:
        if pid not in held:
            os.close(fd)

def main():
    stop=False
    def finish(*_):
        nonlocal stop
        stop=True
    for sig in [signal.SIGINT,signal.SIGTERM,signal.SIGHUP]:
        signal.signal(sig,finish)
    held,seen={},{}
    pending=None
    refresh=probe=0.
    entries=[]
    event('monitoring',owner=OWNER)
    with ThreadPoolExecutor(max_workers=1) as executor:
        try:
            while (not stop and Path('/proc',str(OWNER)).exists() and not (OUT/'halt.json').exists()
                   and not (DIR/'stop_network_guard').exists()):
                now=time.monotonic()
                if now>=refresh:
                    entries=candidates()
                    if entries is None:
                        break
                    refresh=now+3
                for row in entries:
                    try:
                        boundary(*row,held,seen)
                    except (OSError,KeyError,ValueError,IndexError):
                        continue
                if pending and pending.done():
                    ok,code=pending.result()
                    event('direct_probe',result=code,waiting=len(held))
                    pending=None
                    if ok:
                        resume(held,'direct_https_reachable')
                    probe=now+20
                if held and pending is None and now>=probe:
                    pending=executor.submit(route)
                time.sleep(.3 if entries else 1)
        finally:
            resume(held,'guard_exit')
            event('stopped')

if __name__=='__main__':
    os.umask(0o077)
    with (DIR/'network_guard.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert read(DIR/'controller.json')['pid']==OWNER
        main()
