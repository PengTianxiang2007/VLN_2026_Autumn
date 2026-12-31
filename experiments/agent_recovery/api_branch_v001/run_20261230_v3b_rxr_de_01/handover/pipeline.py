"""Adopt the remaining resident StreamVLN/MDW services, keeping the D/E evaluation separate."""
from pathlib import Path
from contextlib import ExitStack,contextmanager
import copy
import fcntl
import os
import shutil
import subprocess
import sys
import time

# This dispatcher can add workers long after its launch. Keep replacements on
# the same verified D/E sources as the resident services during development.
resuming = '--resume-pinned' in sys.argv
if resuming:
    sys.argv.remove('--resume-pinned')
if '--worker' in sys.argv or resuming:
    run = Path(__file__).resolve().parents[1]
    repo = run.parents[3]
    pinned = repo/'outputs'/run.relative_to(repo/'experiments')/'handover/worker_source'
    if pinned.is_dir() and '--root' in sys.argv:
        frozen_run = pinned/run.relative_to(repo)
        index = sys.argv.index('--root') + 1
        if Path(sys.argv[index]).resolve() not in (run, frozen_run):
            raise ValueError('Unexpected D/E worker root')
        sys.path[:0] = [str(frozen_run/'handover'), str(pinned)]
        if 'stream_rxr300' in sys.argv:
            sys.path.insert(0, str(pinned/'backbone/streamvln/streamvln'))
        sys.argv[index] = str(frozen_run)
        import retain
        retain.PREVIOUS = retain.PREVIOUS.resolve()  # The donor PID uses the original path.

from retain import CTL,DIR,GROUP,HERE,MEMBER,OUT,OWNER,PAIRS,PREV,PREVIOUS,PRIOR,RUNTIME,live,read
from prepare import GROUPS, sha
import runner as job
from scripts.evo_workers import save,utc
from scripts import run_v3b_transfer as transfer
from scripts.v3b_pool import workers,sessions
from scripts.v3b_pool.broker import connect
from core.evo_recovery import service

if job.ROOT.name == 'worker_source':
    # The immutable mirror sits under outputs. Resolve machine-local paths
    # from the real checkout, verifying both reader sources before use.
    from core.evo_recovery import mdw_reader
    for source in (Path(mdw_reader.__file__), mdw_reader.BACKEND):
        if sha(source) != sha(repo/source.relative_to(pinned)):
            raise RuntimeError('Different supervision source in worker mirror')
    mdw_reader.__file__ = str(repo/'core/evo_recovery/mdw_reader.py')
    mdw_reader.QWEN_PYTHON = repo.parents[2]/'envs/qwen4-gguf/bin/python'
    job.routes.ROOT = repo

SCRIPT=Path(__file__).resolve()
standard_ready=job.ready
standard_worker=workers.worker
standard_lanes=workers.run_lanes
STREAM='stream_rxr300'
ASENA='asena_rxr300'


def available():
    if not (CTL/'leases.json').exists():
        return {}
    state=read(CTL/'leases.json')
    if state['phase']!='leased':
        return {}
    return {tuple(map(int,tag.split('-')[:2])):tag for tag in state['pairs']
            if not (CTL/(tag+'.release')).exists() and live(tag)}


def prior_done(state):
    if state.get('scored')!=500 or state.get('total')!=500:
        return False
    if standard_ready(state):
        return True
    if state.get('pid')!=OWNER or state.get('phase')!='running':
        return False
    proof=OUT/'prerequisite.json'
    if proof.exists():
        v=read(proof)
        return v['pid']==OWNER and v['scored']==500 and all(
            sha(PREVIOUS/g/'paired.csv')==v['groups'][g] for g in PRIOR)
    pool=read(PREV/'concurrency.json')
    if pool['active'] or pool['queued'] or pool['recovery_queue']:
        return False
    tags=set(available().values())
    if not tags or set(pool['residents'])!=tags|{MEMBER} or set(pool['leases'])!=tags:
        return False
    if any(not lane.startswith(MEMBER+'.') for lane in pool['leases'].values()):
        return False
    check=copy.deepcopy(state)
    check['phase']='complete'
    for group,data in check['groups'].items():
        for tag,pid in data['active'].items():
            if group!=GROUP or tag not in tags or PAIRS[tag]!=pid:
                return False
            folder=PREV/group/'workers'/tag
            lanes=[p.name for p in folder.glob(tag+'.*') if p.is_dir()]
            log=(folder/'worker.log').read_text(errors='replace')
            if not lanes or not all(lane+' exited 0' in log for lane in lanes):
                return False
        data['active']={}
        data['phase']='complete'
    return standard_ready(check)


def wait(resources):
    last=None
    while not any((d/'halt.json').exists() for d in [OUT]+[OUT/g for g in GROUPS]):
        state=read(PREV/'status.json')
        if prior_done(state):
            evidence=dict(utc=utc(),pid=state['pid'],scored=500,
                          groups={g:sha(PREVIOUS/g/'paired.csv') for g in PRIOR},
                          retained=list(available().values()))
            save(OUT/'prerequisite.json',evidence)
            job.record('starting',previous_scored=500,retained=evidence['retained'])
            return True
        if last!=(state['phase'],state['scored']):
            last=(state['phase'],state['scored'])
            job.record('waiting_for_500',previous_phase=last[0],previous_scored=last[1])
        time.sleep(1)
    job.record('cancelled')
    return False


def resolve(directory,tag):
    source=Path(directory)/(tag+'.source')
    if tag!='broker' and source.exists():
        return connect(RUNTIME,read(source)['tag'])
    return connect(directory,tag)


def cards():
    data=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free',
        '--format=csv,noheader,nounits'],text=True,timeout=20)
    return {int(i):(uid.strip(),int(free)) for i,uid,free in (l.split(',') for l in data.splitlines())}


class Slots:
    """Use only simulator contexts that fit beside the actual loaded models."""
    def __init__(self,pool,count):
        self.pool,self.count=pool,count

    def __getattr__(self,key):
        return getattr(self.pool,key)

    def join(self,tag,group):
        lanes=self.pool.join(tag,group)
        for lane in lanes[self.count:]:
            self.pool.lane_exit(lane)
        return lanes[:self.count]


def run_lanes(args,work,pool):
    # All worlds use the same Habitat config. Only the rendering device may differ.
    while True:
        info=cards()
        free=info[args.gpu][1]
        qid,qfree=info[args.qwen_gpu]
        nav=int(free>=2450)
        extra=max(0,(qfree-550)//1320)
        if nav or extra:
            break
        if workers.blocked(OUT/args.group):
            return 0
        time.sleep(3)
    count=min(4,nav+extra)
    print(utc(),'simulators',count,'available MiB',free,qfree,'first_on_nav',nav,flush=True)
    if not nav:
        os.environ['CUDA_VISIBLE_DEVICES']=qid
    return standard_lanes(args,work,Slots(pool,count))


def warm_worker(args,run,out,tag):
    if sys.stdin.readline().strip()!=run.name or not live(tag):
        raise RuntimeError('Incoming source not ready')
    job.register(run,out)
    directory=Path(os.environ['V3B_POOL_RUNTIME'])
    pool=connect(directory,'broker')
    old=read(PREV/GROUP/'workers'/tag/'resident.json')
    if old['expert']!=GROUPS[run.name][0] or old['uuid']!=os.environ['CUDA_VISIBLE_DEVICES']:
        raise RuntimeError('Mismatched resident')
    connect(RUNTIME,tag)
    save(directory/(args.worker+'.source'),dict(tag=tag))
    work=out/'workers'/args.worker
    save(work/'resident.json',dict(old,adopted=utc(),parent_tag=tag,driver_pid=os.getpid()))
    print(utc(),'adopted',tag,old['pid'],flush=True)
    return run_lanes(args,work,pool)


def switch_worker(args,run,out,tag):
    # A backbone switch is necessary only after this pair has no remaining StreamVLN work.
    from scripts.evaluate import check_gpu
    import torch
    import backbone.asenavln.rsi
    project=(args.gpu,args.qwen_gpu)
    record=CTL/(args.worker+'.switch.json')
    with ExitStack() as stack:
        serial=stack.enter_context((CTL/'switch.lock').open('a'))
        fcntl.flock(serial,fcntl.LOCK_EX)
        if not live(tag) or not (OUT/'prerequisite.json').exists():
            raise RuntimeError('Unexpected source')
        locks={i:stack.enter_context(open(f'/tmp/vln_2026_gpu_{i}.lock','a')) for i in project}
        save(record,dict(utc=utc(),phase='receiver_ready',pid=os.getpid(),pair=project,source=tag))
        (CTL/(tag+'.release')).touch()
        for f in locks.values():
            fcntl.flock(f,fcntl.LOCK_EX)
        save(record,dict(utc=utc(),phase='inherited',pid=os.getpid(),pair=project,source=tag))
        @contextmanager
        def held(gpu,minimum):
            if gpu not in locks:
                raise RuntimeError('No inherited lock')
            for i in range(60):
                try:
                    check_gpu(gpu,minimum)
                    break
                except RuntimeError:
                    if i==59:
                        raise
                    time.sleep(1)
            yield
        workers.reserve=service.reserve=held
        def online(*params):
            save(record,dict(utc=utc(),phase='ready',pid=os.getpid(),pair=project,source=tag))
            fcntl.flock(serial,fcntl.LOCK_UN)
            return run_lanes(*params)
        workers.run_lanes=online
        return standard_worker(args,run,out)


def work(args,run,out):
    if args.lane:
        workers.connect=sessions.connect=resolve
        return standard_worker(args,run,out)
    tag=available().get((args.gpu,args.qwen_gpu))
    if tag is None:
        return standard_worker(args,run,out)
    if run.name==STREAM:
        return warm_worker(args,run,out,tag)
    return switch_worker(args,run,out,tag)


class Resources(job.Transfer):
    def launch(self,*params):
        transfer.SCRIPT=SCRIPT
        return super().launch(*params)

    def choose(self,able,busy,used):
        compatible={p:t for p,t in available().items() if not set(p)&used}
        if STREAM in able and compatible:
            (n,q),tag=next(iter(compatible.items()))
            uid=read(PREV/GROUP/'workers'/tag/'resident.json')['uuid']
            return STREAM,n,q,uid
        extra=super().choose(able,busy,used)
        if extra:
            return extra
        if ASENA in able and compatible and STREAM not in able:
            # Do not drop the second donor while the first replacement is loading.
            if any(read(f)['phase']!='ready' and Path('/proc',str(read(f)['pid'])).exists()
                   for f in CTL.glob('*.switch.json')):
                return
            (n,q),tag=next(iter(compatible.items()))
            uid=read(PREV/GROUP/'workers'/tag/'resident.json')['uuid']
            return ASENA,n,q,uid


def main():
    job.wait=wait
    job.ready=prior_done
    job.Transfer=Resources
    workers.worker=work
    workers.run_lanes=run_lanes
    if '--worker' in sys.argv or '--prepare-only' in sys.argv:
        return job.main()
    paths=[*DIR.glob('*.py'),DIR/'start.sh']
    dest=CTL/'source'
    dest.mkdir(exist_ok=True)
    for p in paths:
        shutil.copyfile(p,dest/p.name)
    save(CTL/'source.json',{p.name:sha(p) for p in paths})
    marker=CTL/'controller.json'
    save(marker,dict(phase='watching',utc=utc(),pid=os.getpid()))
    try:
        result=job.main()
    except BaseException:
        save(marker,dict(phase='interrupted',utc=utc(),pid=os.getpid()))
        raise
    save(marker,dict(phase='complete' if result==0 else 'cancelled',utc=utc(),pid=os.getpid()))
    return result


if __name__=='__main__':
    sys.exit(main())
