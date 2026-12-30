"""Dedicated handoff for the last two resident pairs of the 500-run."""
import fcntl
import os
from pathlib import Path
import signal
import sys
import time

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from prepare import ROOT,HERE,OUT,PREV,PREVIOUS,PRIOR,read
sys.path.insert(0,str(ROOT))
from scripts.v3b_pool.broker import connect
from scripts.evo_workers import save,utc

CTL=OUT/'handover'
OWNER=1578823
GROUP='stream_rxr150'
PAIRS={'6-1-1798644003324692600':1604878,'4-7-1798644029067282278':1605459}
MEMBER='6-1-de-handoff-1230'
RUNTIME=Path('/tmp/v3b-3l01qlim')


def live(tag):
    if tag not in PAIRS:
        return False
    try:
        pid=PAIRS[tag]
        p=Path('/proc',str(pid))
        cmd=(p/'cmdline').read_bytes().decode().split('\0')
        record=read(PREV/GROUP/'workers'/tag/'resident.json')
        return (int((p/'stat').read_text().split()[3])==OWNER and record['pid']==pid and
                str(PREVIOUS/'runner.py') in cmd and tag in cmd and '--lane' not in cmd and
                record['expert']=='streamvln' and (RUNTIME/tag).is_socket() and
                set(Path(f"/tmp/vln_2026_gpu_{record[k]}.lock") for k in ('gpu','qwen_gpu')) <=
                {f.resolve() for f in (p/'fd').iterdir()})
    except (OSError,ValueError,KeyError):
        return False


def mark(phase,**details):
    save(CTL/'leases.json',dict(phase=phase,utc=utc(),pid=os.getpid(),**details))
    print(utc(),phase,details,flush=True)


def stop():
    return (any((d/'halt.json').exists() for d in [OUT,PREV,PREV/GROUP,OUT/'asena_rxr300',OUT/'stream_rxr300'])
            or (CTL/'release').exists() or not Path('/proc',str(OWNER)).exists())


def run():
    pool=None
    leases={}
    joined=False
    try:
        if read(PREV/'status.json')['pid']!=OWNER or RUNTIME.stat().st_uid!=os.getuid() or RUNTIME.stat().st_mode & 0o077:
            raise RuntimeError('Unverified owner')
        pending={PREV/g/'episodes'/i/'scored.json' for g in PRIOR for i in (PREVIOUS/g/'episodes.txt').read_text().split()}
        if len(pending)!=500:
            raise ValueError('Unexpected predecessor')
        mark('watching',sources=[tag for tag in PAIRS if live(tag)])
        while not stop():
            pending={p for p in pending if not p.is_file()}
            if not pending:
                state=read(PREV/'concurrency.json')
                if not (state['active'] or state['queued'] or state['leases'] or state['recovery_queue']):
                    break
            time.sleep(.1)
        else:
            return
        tags=[t for t in read(PREV/'concurrency.json')['residents'] if live(t)]
        if not tags:
            mark('no_live_pair')
            return
        pool=connect(RUNTIME,'broker')
        lanes=pool.join(MEMBER,GROUP)
        joined=True
        for lane in lanes[:len(tags)]:
            tag=pool.acquire(lane,'handover-after-scored-500',False)
            if tag not in tags or not live(tag):
                pool.release(lane,tag,False)
                break
            leases[tag]=lane
            connect(RUNTIME,tag)
        if not leases:
            return
        mark('leased',pairs=leases)
        (CTL/'leased').touch()
        while leases and not stop():
            controller=CTL/'controller.json'
            if controller.exists():
                meta=read(controller)
                if (meta['phase'] in ('complete','interrupted','cancelled') or
                        not Path('/proc',str(meta['pid'])).exists()):
                    break
            elif not Path('/proc/1601299').exists() and not (CTL/'transition').exists():
                break
            for tag in list(leases):
                if (CTL/(tag+'.release')).exists() or not live(tag):
                    pool.release(leases.pop(tag),tag,False)
                    mark('leased',pairs=leases)
            time.sleep(.4)
    finally:
        if joined:
            for tag,lane in leases.items():
                try: pool.release(lane,tag,False)
                except Exception: pass
            try: pool.retire(MEMBER)
            except Exception: pass
        (CTL/'leased').touch()
        mark('returned')


if __name__=='__main__':
    os.umask(0o077)
    def terminate(*_):raise SystemExit(0)
    signal.signal(signal.SIGTERM,terminate)
    signal.signal(signal.SIGINT,terminate)
    with (CTL/'retain.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run()
