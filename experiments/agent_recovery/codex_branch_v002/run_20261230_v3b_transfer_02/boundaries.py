"""Propagate the migration barrier to legacy workers, which check only their own group."""
from pathlib import Path
import json
import os
import select
import signal
import time

from drain import HERE, OUT, read

def main():
    marker = read(OUT/'halt.json')
    status = read(OUT/'status.json')
    pid = marker['controller']
    cmd = (Path('/proc')/str(pid)/'cmdline').read_bytes().split(b'\0')
    if not any(os.fsdecode(arg).endswith(HERE.name+'/drain.py') for arg in cmd):
        raise RuntimeError('Not the migration watcher')
    assert status['pid']==marker['dispatcher'] and status['phase']=='running'
    watcher = os.pidfd_open(pid)
    groups = [OUT/g/'halt.json' for g,s in status['groups'].items() if s['active']]
    if not groups or any(p.exists() for p in groups):
        raise RuntimeError('A group has its own shutdown request')
    poll = select.poll()
    active = set()
    for s in status['groups'].values():
        for worker in s['active'].values():
            try:
                fd = os.pidfd_open(worker)
            except ProcessLookupError:
                continue
            active.add(fd)
            poll.register(fd,select.POLLIN)
    # Only the waiting transition helper is held until our temporary group
    # markers are gone. The dispatcher and every navigation process run normally.
    signal.pidfd_send_signal(watcher,signal.SIGSTOP)
    created = []
    try:
        for p in groups:
            with p.open('x') as f:
                json.dump(marker,f)
            created.append(p)
        print(time.strftime('%FT%TZ',time.gmtime()), 'waiting for workers',len(active),flush=True)
        while active:
            for fd,_ in poll.poll():
                poll.unregister(fd)
                active.remove(fd)
                os.close(fd)
                print(time.strftime('%FT%TZ',time.gmtime()),'remaining',len(active),flush=True)
    finally:
        try:
            for p in created:
                if p.exists() and read(p)==marker:
                    p.unlink()
        finally:
            signal.pidfd_send_signal(watcher,signal.SIGCONT)
            os.close(watcher)

if __name__=='__main__':
    main()
