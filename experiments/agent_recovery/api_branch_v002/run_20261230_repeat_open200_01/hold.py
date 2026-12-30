"""Pause only this run's RxR claimants before an unclaimed episode. No signals to GPU processes.

claim() opens worker.lock for writing before taking its nonblocking flock. A freshly
created named pipe at that one unused path gives us a barrier before claim, without
closing the habitat processes or interrupting a navigation/recovery session.
"""
from prepare import *
import fcntl,signal,stat,sys

def children(parent):
    return [int(v) for v in Path('/proc',str(parent),'task',str(parent),'children').read_text().split()]

def process(pid,parent,tag):
    p=Path('/proc',str(pid))
    cmd=(p/'cmdline').read_bytes().decode().split('\0')
    assert p.stat().st_uid==os.getuid() and int((p/'stat').read_text().split()[3])==parent
    assert str(OLD/'handover/pipeline.py') in cmd and tag in cmd
    return cmd

def verify():
    old=read(PREV/'status.json');owner=old['pid']
    assert old['phase']=='running' and old['total']==600 and old['pid']==1609470
    assert read(PREV/'handover/controller.json')['pid']==owner
    data=read(PREV/'concurrency.json')
    residents={}
    for group in DONORS.values():
        members=old['groups'][group]['active']
        assert len(members)==2
        for tag,pid in members.items():
            cmd=process(pid,owner,tag)
            assert group in cmd and '--lane' not in cmd and data['residents'][tag]==group
            record=read(PREV/group/'workers'/tag/'resident.json')
            assert record.get('driver_pid',record['pid'])==pid
            env=(Path('/proc',str(pid),'environ')).read_bytes().split(b'\0')
            runtime=Path(next(k.split(b'=',1)[1].decode() for k in env if k.startswith(b'V3B_POOL_RUNTIME=')))
            assert runtime.parent==Path('/tmp') and runtime.stat().st_uid==os.getuid() and not runtime.stat().st_mode&0o077
            if 'parent_tag' in record:
                assert read(runtime/(tag+'.source'))['tag']==record['parent_tag']
                assert read(PREV/'handover/leases.json')['phase']=='leased'
            lanes={}
            for child in children(pid):
                args=(Path('/proc',str(child),'cmdline')).read_bytes().decode().split('\0')
                if '--lane' not in args:continue
                args=process(child,pid,tag)
                lane=args[args.index('--lane')+1]
                assert lane.startswith(tag+'.')
                lanes[lane]=child
            assert lanes
            residents[tag]=dict(record,group=group,driver=pid,runtime=str(runtime),lanes=lanes)
    assert len({r[k] for r in residents.values() for k in ['gpu','qwen_gpu']})==8
    return residents

def place(g):
    # Do not overwrite any pre-existing file, including a lock in a stalled attempt.
    ids=(OLD/g/'episodes.txt').read_text().split()
    d=PREV/g/'episodes'
    gate=CTL/(g+'.fifo')
    os.mkfifo(gate,0o600)
    for i in ids:
        path=d/i
        if path.exists():continue
        try:path.mkdir()
        except FileExistsError:continue
        try:os.link(gate,path/'worker.lock')
        except FileExistsError:continue
        return i
    raise RuntimeError('No new task left to pause')

def release(gates):
    readers={}
    try:
        for g,i in gates.items():
            fifo=CTL/(g+'.fifo')
            p=PREV/g/'episodes'/i/'worker.lock'
            if p.exists() and p.is_fifo() and p.samefile(fifo):
                readers[g]=os.open(fifo,os.O_RDONLY|os.O_NONBLOCK)
        save(CTL/'returned.json',dict(utc=utc(),ids=gates))
        # All previous writers keep the same inode until the episode has a durable score.
        while readers:
            for g in list(readers):
                d=PREV/g/'episodes'/gates[g]
                if not (d/'scored.json').is_file() and (Path('/proc/1609470').exists() and not (PREV/'halt.json').exists()):continue
                p=d/'worker.lock';fifo=CTL/(g+'.fifo')
                if p.is_fifo() and p.samefile(fifo):
                    regular=CTL/(g+'.regular')
                    regular.touch(exist_ok=False)
                    regular.replace(p)
                os.close(readers.pop(g))
                if fifo.is_fifo():fifo.unlink()
            if readers:time.sleep(3)
    finally:
        for fd in readers.values():os.close(fd)

def main():
    os.umask(0o077);CTL.mkdir(exist_ok=True,parents=True)
    with (CTL/'guard.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=CTL/'barrier.json'
        if state.exists():
            details=read(state);gates=details['gates']
            if '--return' in sys.argv:return release(gates)
            if (CTL/'returned.json').exists():raise RuntimeError('Already returned')
        else:
            details=dict(utc=utc(),pid=os.getpid(),residents=verify(),gates={})
            gates=details['gates']
            try:
                for group in DONORS.values():
                    gates[group]=place(group)
                    save(state,details)
            except BaseException:
                release(gates);raise
        print(utc(),'claim barrier',gates,flush=True)
        def done(*args):(CTL/'return').touch()
        signal.signal(signal.SIGTERM,done);signal.signal(signal.SIGINT,done)
        while not (CTL/'return').exists():
            if (PREV/'halt.json').exists() or not Path('/proc/1609470').exists():break
            time.sleep(1)
        print(utc(),'returning',gates,flush=True)
        release(gates)

if __name__=='__main__':main()
