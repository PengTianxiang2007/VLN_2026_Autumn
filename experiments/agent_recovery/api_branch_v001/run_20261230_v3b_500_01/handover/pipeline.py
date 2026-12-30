"""Reuse the live process pool after the final scored navigation, across two isolated brokers."""
import csv
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare import ABL, GROUPS, OUT, PREV, ROOT, read, sha
import runner as job
from retain import SOURCES, CONTROL, identity
from scripts import run_v3b_transfer as transfer
from scripts.evo_workers import save, utc
from scripts.v3b_pool import workers, sessions
from scripts.v3b_pool.broker import connect
from core.evo_recovery import service

original_worker = workers.worker
original_launch = transfer.launch
original_ready = job.ready
SCRIPT = Path(__file__).resolve()
PAIRS = {tuple(map(int,tag.split('-')[:2])):g for g,(tag,pid) in SOURCES.items()}


def lease_for(pair):
    name=PAIRS.get(pair)
    if not name or (CONTROL/(name+'.release')).exists():
        return None
    rec=read(CONTROL/(name+'.json'))
    if rec['phase']!='leased' or not Path('/proc',str(rec['pid'])).is_dir():
        return None
    return rec


def ready(state):
    if original_ready(state):
        return True
    if state.get('total')!=300 or state.get('scored')!=300 or set(state['groups'])!=set(job.ARMS):
        return False
    if (CONTROL/'scored300.json').is_file():
        proof=read(CONTROL/'scored300.json')
        return proof['scored']==300 and proof['seed']==100 and all(
            proof['groups'][g]==sha(ABL/g/'paired.csv') for g in job.ARMS)
    # With leased models the original dispatcher waits for resident retirement.
    # Check the actual completion boundary and all still live resident identities.
    pool = read(PREV/'concurrency.json')
    if pool['active'] or pool['queued'] or pool['recovery_queue']:
        return False
    for arm in job.ARMS:
        group=state['groups'][arm]
        if group['total']!=100 or group['scored']!=100 or group['exhausted']:
            return False
        if read(ABL/arm/'summary.json')['in_progress']:
            return False
        ids=(ABL/arm/'episodes.txt').read_text().split()
        with (ABL/arm/'paired.csv').open() as f:
            pairs=[(r['episode'],r['seed']) for r in csv.DictReader(f)]
        if len(pairs)!=100 or len(set(ids))!=100 or set(pairs)!={(i,'100') for i in ids}:
            return False
        for tag,pid in group['active'].items():
            if (tag,pid)!=SOURCES.get(arm):
                return False
            rec=read(CONTROL/(arm+'.json'))
            if rec['phase']!='leased' or pool['leases'].get(tag)!=rec['lane']:
                return False
            # All lane owners have exited. Only the navigation and MDW services remain.
            log=PREV/arm/'workers'/tag/'worker.log'
            lanes=[p.name for p in log.parent.glob(tag+'.*') if p.is_dir()]
            with log.open('rb') as stream:
                stream.seek(max(0,log.stat().st_size-65536))
                tail=stream.read().decode(errors='replace')
            if not lanes or not all(lane+' exited 0' in tail for lane in lanes):
                return False
    return True


def wait_for_ablations():
    last=None
    while True:
        if any((d/'halt.json').exists() for d in [OUT]+[OUT/g for g in GROUPS]):
            job.record('cancelled')
            return False
        try:
            status=read(PREV/'status.json')
            done=ready(status)
        except (OSError,KeyError,ValueError,csv.Error) as exc:
            job.record('waiting_for_ablations',read_error=type(exc).__name__)
            time.sleep(2)
            continue
        if done:
            save(CONTROL/'scored300.json',dict(utc=utc(),scored=300,seed=100,
                groups={g:sha(ABL/g/'paired.csv') for g in job.ARMS},
                leased=[list(p) for p in PAIRS if lease_for(p)]))
            job.record('starting',previous_scored=300,previous_finished=status['utc'])
            save(CONTROL/'controller.json',dict(phase='running',pid=os.getpid(),utc=utc()))
            (CONTROL/'serving').touch()
            return True
        if last!=status['scored']:
            last=status['scored']
            job.record('waiting_for_ablations',previous_phase=status['phase'],previous_scored=last)
        time.sleep(2)


def launch(args,dest,group,nav,qwen,uuid):
    transfer.SCRIPT=SCRIPT
    return original_launch(args,dest,group,nav,qwen,uuid)


def routed_connect(directory, tag):
    # Point only the new simulation processes at the matching StreamVLN resident.
    # Their broker, worlds, histories and MDW inputs are all owned by the new run.
    path=Path(directory)/(tag+'.source')
    if tag!='broker' and path.is_file():
        rec=read(path)
        return connect(Path(rec['runtime']),rec['tag'])
    return connect(directory,tag)


def warm_worker(args,run,out,rec):
    if sys.stdin.readline().strip()!=run.name:
        raise RuntimeError('Worker mismatch')
    directory=Path(os.environ['V3B_POOL_RUNTIME'])
    pool=connect(directory,'broker')
    work=out/'workers'/args.worker
    job.register(run,out)
    source=rec['group']
    if str(identity(source))!=rec['runtime']:
        raise RuntimeError('Resident changed during handover')
    old=read(PREV/source/'workers'/rec['tag']/'resident.json')
    if old['expert']!=GROUPS[run.name][0] or old['uuid']!=os.environ['CUDA_VISIBLE_DEVICES']:
        raise RuntimeError('Wrong resident for this group')
    connect(Path(rec['runtime']),rec['tag'])
    save(directory/(args.worker+'.source'),rec)
    save(work/'resident.json',dict(old,adopted=utc(),parent_tag=rec['tag'],driver_pid=os.getpid()))
    print(utc(),'adopted',rec['tag'],rec['pid'],flush=True)
    return workers.run_lanes(args,work,pool)


def swap_worker(args,run,out,rec):
    # Change backbone only after this pair's StreamVLN driver has drained.
    # Queue the replacement on the same cooperative GPU locks, keeping the other pair live.
    from scripts.evaluate import check_gpu
    from contextlib import contextmanager, ExitStack
    import torch
    import backbone.asenavln.rsi
    cards=(args.gpu,args.qwen_gpu)
    transition=CONTROL/(args.worker+'.swap.json')
    held=set()
    @contextmanager
    def inherited(card,minimum):
        if card not in held:
            raise RuntimeError('Missing transferred lock')
        check_gpu(card,minimum)
        yield
    with ExitStack() as stack:
        serial=stack.enter_context((CONTROL/'switch.lock').open('a'))
        fcntl.flock(serial,fcntl.LOCK_EX)
        if str(identity(rec['group']))!=rec['runtime']:
            raise RuntimeError('Unexpected transfer origin')
        if not (CONTROL/'scored300.json').exists():
            raise RuntimeError('Predecessor still busy')
        locks=[stack.enter_context(open('/tmp/vln_2026_gpu_%s.lock'%card,'a')) for card in cards]
        save(transition,dict(phase='receiver_ready',utc=utc(),old=rec['tag'],pair=cards,pid=os.getpid()))
        (CONTROL/(rec['group']+'.release')).touch()
        for card,lock in zip(cards,locks):
            fcntl.flock(lock,fcntl.LOCK_EX)
            held.add(card)
        # A CUDA context may briefly outlive a just-closed Python file descriptor.
        deadline=time.monotonic()+60
        while True:
            try:
                check_gpu(cards[0],18000)
                check_gpu(cards[1],36500)
                break
            except RuntimeError:
                if time.monotonic()>=deadline:
                    raise
                time.sleep(.5)
        save(transition,dict(phase='locks_transferred',utc=utc(),pair=cards,pid=os.getpid()))
        workers.reserve=service.reserve=inherited
        run_lanes=workers.run_lanes
        def online(*a):
            save(transition,dict(phase='online',utc=utc(),pair=cards,pid=os.getpid()))
            fcntl.flock(serial,fcntl.LOCK_UN)
            return run_lanes(*a)
        workers.run_lanes=online
        return original_worker(args,run,out)


def worker(args,run,out):
    if args.lane:
        workers.connect=sessions.connect=routed_connect
        return original_worker(args,run,out)
    rec=lease_for((args.gpu,args.qwen_gpu))
    if not rec:
        return original_worker(args,run,out)
    if GROUPS[run.name][0]=='streamvln':
        return warm_worker(args,run,out,rec)
    return swap_worker(args,run,out,rec)


def prioritize(able,busy,used):
    for pair in PAIRS:
        if used.intersection(pair):
            continue
        rec=lease_for(pair)
        if not rec:
            continue
        nav,qwen=pair
        natural=[g for g in able if GROUPS[g][0]=='streamvln' and not busy[g]]
        other=[g for g in able if GROUPS[g][0]=='asenavln' and not busy[g]]
        choices=natural or other or [g for g in able if GROUPS[g][0]=='streamvln'] or list(able)
        target=max(choices,key=lambda g:able[g]/(busy[g]+1))
        source=read(PREV/rec['group']/'workers'/rec['tag']/'resident.json')
        return target,nav,qwen,source['uuid']
    return None


def seal():
    files=[*HERE.glob('*.py'),HERE/'start.sh']
    content={p.name:sha(p) for p in files}
    dest=CONTROL/'source'
    dest.mkdir(exist_ok=True)
    record=CONTROL/'sources.json'
    if record.exists():
        if read(record)!=content:
            raise RuntimeError('Handover code changed')
    else:
        for p in files:
            shutil.copyfile(p,dest/p.name)
        save(record,content)


def main():
    import schedule
    job.ready=ready
    job.wait_for_ablations=wait_for_ablations
    workers.worker=worker
    transfer.dispatch=lambda *params:schedule.dispatch(*params,prioritize=prioritize)
    transfer.launch=launch
    if '--worker' in sys.argv or '--prepare-only' in sys.argv:
        return job.main()
    seal()
    save(CONTROL/'controller.json',dict(phase='waiting',pid=os.getpid(),utc=utc()))
    try:
        status=job.main()
    except BaseException:
        save(CONTROL/'controller.json',dict(phase='interrupted',pid=os.getpid(),utc=utc()))
        raise
    else:
        save(CONTROL/'controller.json',dict(phase='finished',pid=os.getpid(),utc=utc(),code=status))
        return status


if __name__=='__main__':
    sys.exit(main())
