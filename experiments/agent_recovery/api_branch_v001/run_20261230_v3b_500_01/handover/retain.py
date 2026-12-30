"""Hand the two existing StreamVLN/MDW services to the next local pool via real broker leases."""
import fcntl
import json
import os
from pathlib import Path
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare import ABL, OUT, PREV, ROOT, read
sys.path.insert(0,str(ROOT))
from scripts.v3b_pool.broker import connect
from scripts.evo_workers import save,utc

CONTROL=OUT/'handover'
OWNER=1195240
SOURCES={'no_progress':('1-0-1798616252367733206',1195298),
         'neither':('6-5-1798616260631274308',1195323)}


def identity(group):
    tag,pid=SOURCES[group]
    p=Path('/proc',str(pid))
    rec=read(PREV/group/'workers'/tag/'resident.json')
    args=(p/'cmdline').read_bytes().decode().split('\0')
    assert int((p/'stat').read_text().split()[3])==OWNER
    assert rec['pid']==pid and rec['expert']=='streamvln' and str(ABL/'runner.py') in args
    assert args[args.index('--group')+1]==group and args[args.index('--worker')+1]==tag
    locks={os.readlink(f) for f in (p/'fd').iterdir() if f.is_symlink()}
    assert all('/tmp/vln_2026_gpu_%s.lock'%rec[k] in locks for k in ('gpu','qwen_gpu'))
    runtime=next(i.split(b'=',1)[1].decode() for i in (p/'environ').read_bytes().split(b'\0') if i.startswith(b'V3B_POOL_RUNTIME='))
    directory=Path(runtime)
    assert directory.parent==Path('/tmp') and directory.name.startswith('v3b-')
    assert (directory/tag).is_socket() and (directory/'broker').is_socket()
    return directory


def retain(group):
    tag,pid=SOURCES[group]
    target=CONTROL/(group+'.json')
    stage='watch'
    member='api-handoff-'+group
    pool=lane=lease=None
    joined=False
    def mark(status,**extra):
        save(target,dict(utc=utc(),phase=status,group=group,tag=tag,pid=pid,watcher=os.getpid(),**extra))
        print(utc(),group,status,extra,flush=True)
    def closing():
        return (CONTROL/(group+'.release')).exists() or (CONTROL/'stop').exists()
    try:
        directory=identity(group)
        pool=connect(directory,'broker')
        ids=(ABL/group/'episodes.txt').read_text().split()
        assert len(set(ids))==len(ids)==100
        pending={i:PREV/group/'episodes'/i/'scored.json' for i in ids}
        last=None
        while pending:
            if closing() or (PREV/'halt.json').exists() or (PREV/group/'halt.json').exists():
                mark('cancelled')
                return
            if not Path('/proc',str(pid)).exists():
                raise RuntimeError('resident stopped before handover')
            pending={i:p for i,p in pending.items() if not p.is_file()}
            if len(pending)!=last and pending:
                last=len(pending)
                mark('watching',remaining=last)
            if pending:
                time.sleep(.03 if len(pending)==1 else .25 if len(pending)<=3 else .7)
        # No existing episode can still request another action after all 100 scored files.
        # The owner normally drains leases from other clients before tearing its model down.
        stage='acquire'
        lanes=pool.join(member,group)
        joined=True
        lane=lanes[0]
        lease=pool.acquire(lane,'handover-to-streamvln-api',False)
        if lease!=tag:
            raise RuntimeError('source already retired')
        if identity(group)!=directory:
            raise RuntimeError('resident changed')
        connect(directory,tag)
        mark('leased',lane=lane,runtime=str(directory),member=member)
        stage='serving'
        tombstone=None
        while not closing():
            if not Path('/proc',str(pid)).exists():
                raise RuntimeError('resident exited')
            if (OUT/'halt.json').exists() and not (CONTROL/'serving').exists():
                break
            # A lost controller should not leave idle residents unattended.
            active=CONTROL/'controller.json'
            if active.exists():
                owner=read(active)
                if owner['phase'] in ('finished','cancelled'):
                    break
                alive=Path('/proc',str(owner['pid'])).exists()
            else:
                alive=Path('/proc','1297817').is_dir() and (time.time()-target.stat().st_mtime)<900
            if alive:
                tombstone=None
            elif tombstone is None:
                tombstone=time.monotonic()
            elif time.monotonic()-tombstone>180:
                break
            time.sleep(.25)
    except Exception as exc:
        mark('failed',step=stage,reason=type(exc).__name__)
        raise
    finally:
        if joined:
            try:
                if lease:
                    pool.release(lane,lease,False)
                pool.retire(member)
            except (EOFError,BrokenPipeError,OSError):
                pass
        if stage=='serving' and read(target)['phase']=='leased':
            mark('released')


if __name__=='__main__':
    os.umask(0o077)
    with (CONTROL/'retain.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures=[executor.submit(retain,g) for g in SOURCES]
            for future in futures:
                future.result()
