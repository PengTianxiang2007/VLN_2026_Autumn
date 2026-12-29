"""Wait for three offline runs, then time two independent supervisor/expert pairs."""
import contextlib
import threading
from concurrent.futures import ThreadPoolExecutor
import fcntl
import itertools
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import PER_EXPERT, PER_ARM, BASE, CLOCKS, HERE, OFF, RUN_ROOT, GGUF, MODELS, PRIOR, ROOT, digest, load, prepare, settled, tasks, utc, write
from dispatch import probe, lease
from common import INTERVALS, INT_DIR, INT_OUT, ORIGINAL_LIVE
OUT=RUN_ROOT
cancel=threading.Event()


def status(phase,**fields):
    record=dict(utc=utc(),pid=os.getpid(),phase=phase,per_expert_per_arm=PER_EXPERT,online_target={k:{a:PER_ARM for a in CLOCKS} for k in MODELS},**fields)
    write(OUT/'status.json',record)
    if phase!=getattr(status,'last',None):
        print(utc(),phase,fields.get('completed'),flush=True)
        status.last=phase

def delay(seconds=20):
    if (OUT/'pause').exists():raise SystemExit('pause requested')
    if cancel.wait(seconds):raise SystemExit("cancelled")

def counts(key=None):
    if key is None:
        return {k:counts(k) for k in MODELS}
    return {a:sum(1 for _ in (OUT/key/a).glob('*/final.json')) for a in CLOCKS}

FP8=HERE.with_name('run_20261227_qwen4_fp8_01')
FP8_OUT=OUT.with_name(FP8.name)

def wait_for_prior(OFF,PRIOR):
    restarted=0
    child=None
    while True:
        if child is not None:child.poll()
        prev=load(PRIOR/'status.json')
        done=prev.get('completed',{})
        workers=[]
        for w in prev.get('workers',[]):
            file=PRIOR/w['name']/'worker.json'
            if file.exists():
                info=load(file)
                workers.append(dict(pid=w['pid'],cards=w['cards'],utc=info['utc'],
                                    calls=info['calls'],errors=info['errors']))
        if prev['phase']=='complete':
            assert done==dict(adaptive=500,fixed10=500)
            assert (OFF/'summary.json').is_file() and (OFF/'paired.csv').is_file()
            for g,n in [('open',200),('F',300)]:assert load(OFF/'summary.json')[g]['all']['n']==n
            return
        status('waiting_for_offline',watching=OFF.name,offline=prev['phase'],offline_utc=prev['utc'],
               completed=counts(),offline_completed=done,workers=workers)
        # The offline dispatcher already recycles dead or stalled worker groups.
        # If the dispatcher itself died, resume only after it releases its guard.
        if time.time()-(PRIOR/'status.json').stat().st_mtime>65:
            with (PRIOR/'dispatch.lock').open('a') as lock:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:
                    delay()
                    continue
            if restarted>=2:raise RuntimeError('Offline dispatcher repeatedly failed; inspect dispatch.log')
            if not (PRIOR/'pause').exists():
                print(utc(),'resuming offline dispatcher',flush=True)
                child=subprocess.Popen(['bash',str(OFF/'start.sh')],cwd=ROOT,start_new_session=True)
                restarted+=1
                delay(35)
        delay()

def eligible(card,minimum):
    return card['healthy'] and not card['pids'] and card['free']>=minimum and card['busy']<10

def allocate(keys):
    cards=probe()
    slots=[(k,minimum) for k in keys for minimum in
           ((35500,35500,31000) if k=='fp8' else (38900,31000))]
    available=[g for g,c in cards.items() if eligible(c,31000)]
    candidates=[p for p in itertools.permutations(available,len(slots))
                if all(eligible(cards[g],m) for g,(_,m) in zip(p,slots))]
    def priority(p):
        # Maximize the tightest VRAM margin across both live pairs.
        margins=[cards[g]['free']-m for g,(_,m) in zip(p,slots)]
        return (min(margins),sum(margins))
    for p in sorted(candidates,key=priority,reverse=True):
        groups={k:[g for g,(key,_) in zip(p,slots) if k==key] for k in keys}
        locks={}
        try:
            for k,group in groups.items():
                locks[k]=lease(group)
                if locks[k] is None:break
            if len(locks)!=len(groups) or not all(locks.values()):continue
            fresh=probe()
            if not all(g in fresh and eligible(fresh[g],m) and fresh[g]['uuid']==cards[g]['uuid']
                       for g,(_,m) in zip(p,slots)):continue
            result={k:(group[:-1],group[-1],fresh,locks[k]) for k,group in groups.items()}
            locks={}
            return result
        finally:
            for lock in locks.values():
                if lock:lock.close()
    return None

def spawn(key,script,args,uuids,log):
    env=dict(os.environ,Q4_LIVE_VARIANT=key,CUDA_DEVICE_ORDER='PCI_BUS_ID',CUDA_VISIBLE_DEVICES=','.join(uuids))
    with log.open('xb') as f:
        return subprocess.Popen(['bash',str(HERE/script),*map(str,args)],cwd=ROOT,
          stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
          start_new_session=True,env=env)

def stop(proc):
    # Only process groups created here, with private session IDs.
    if proc is None:return
    if proc.poll() is None:
        with contextlib.suppress(ProcessLookupError):os.killpg(proc.pid,signal.SIGTERM)
        with contextlib.suppress(subprocess.TimeoutExpired):proc.wait(timeout=12)
    with contextlib.suppress(ProcessLookupError):os.killpg(proc.pid,signal.SIGKILL)
    proc.wait(timeout=20)

def snapshot():
    folder=OUT/('source-'+str(time.time_ns()))
    folder.mkdir()
    files=[p for p in HERE.iterdir() if p.suffix in ('.sh','.py') or p.name in ('tasks.json','panel60.json')]
    files+=[OFF/f for f in ('dispatch.py','replay.py','prepare.py','inputs.sha.json')]
    files+=list((ROOT/'core/evo_recovery').glob('*.py'))
    files+=[ROOT/f for f in ('core/rxr_handoff.py','core/paths.py',
        'backbone/asenavln/rsi.py','backbone/asenavln/evaluation.py','backbone/asenavln/vlnverse/adapter.py',
        'backbone/streamvln/streamvln/streamvln_eval_rxr.py')]
    files+=[BASE/'envs'/('activate-'+k+'.sh') for k in ['qwen4-vllm','qwen4-35b','streamvln','asenavln']]
    files += [GGUF/'llama_backend.py',BASE/'resources/software/qwen4-gguf/build.sh']
    if INTERVALS:files.append(INT_DIR/'intervals.py')
    records={}
    for p in files:
        key=str(p.relative_to(BASE))
        out=folder/key
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,out)
        records[key]=digest(out)
    git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    write(folder/'provenance.json',dict(utc=utc(),git=git,files=records))
    return folder.name

def execute(key,allocation,source,barrier):
    def branch(phase,**fields):
        write(OUT/key/'status.json',dict(phase=phase,utc=utc(),**fields))

    gs,nav,cards,lock=allocation
    with lock,tempfile.TemporaryDirectory(prefix='q4-live-',dir='/tmp') as d:
        session=OUT/key/('session-'+str(time.time_ns()))
        session.mkdir()
        sock=d+'/q'
        state=dict(model=MODELS[key],source=source,session=session.name,supervisor_gpus=gs,navigation_gpu=nav)
        write(session/'launch.json',dict(utc=utc(),**state,cards=cards))
        supervisor=spawn(key,'start.sh',['detector',session,sock],[cards[g]['uuid'] for g in gs],session/'detector.log')
        state['supervisor_pid']=supervisor.pid
        agent=None
        try:
            started=time.monotonic()
            while not (session/'ready.json').exists():
                branch('loading_supervisor',completed=counts(key),**state)
                if supervisor.poll() is not None or time.monotonic()-started>1200:
                    raise RuntimeError('Supervisor failed to load in '+session.name)
                delay(5)
            write(session/'startup.json',dict(detector_s=time.monotonic()-started))
            assert load(session/'ready.json')['model']==MODELS[key]
            branch('waiting_for_peer',completed=counts(key),**state)
            if barrier is not None:barrier.wait(timeout=1300)
            write(session/'go.json',dict(utc=utc(),unix_s=time.time()))
            for expert in ['streamvln','asena']:
                if all(settled(a,c,key).exists() for c in tasks() if c['expert']==expert for a in CLOCKS):continue
                active=session/'active.json'
                if active.exists():active.replace(session/'previous-expert.json')
                assert agent is None
                agent=spawn(key,'nav.sh',[expert,session,sock,'--max-interventions','0'],
                            [cards[nav]['uuid']],session/(expert+'.log'))
                since=time.monotonic()
                while agent.poll() is None:
                    if supervisor.poll() is not None:raise RuntimeError('Detector stopped during navigation')
                    current=load(active) if active.exists() else None
                    if current:
                        log=Path(current['folder'])/'events.jsonl'
                        elapsed=time.time()-(log if log.exists() else active).stat().st_mtime
                        if elapsed>360:raise RuntimeError('No navigation or supervision events in 360s')
                    elif time.monotonic()-since>1200:raise RuntimeError('Expert failed to start in 1200s')
                    branch('online' if current else 'loading_expert',completed=counts(key),expert=expert,
                           active=current,expert_pid=agent.pid,**state)
                    delay(10)
                if agent.returncode:raise RuntimeError(f'{expert} exited {agent.returncode} in {session.name}')
                agent=None
            assert counts(key)=={k:len(tasks()) for k in CLOCKS}
            branch('complete',completed=counts(key),**state)
        finally:
            stop(agent)
            (session/'shutdown').touch()
            with contextlib.suppress(subprocess.TimeoutExpired):supervisor.wait(timeout=15)
            stop(supervisor)

def watch():
    prepare()
    if INTERVALS:
        prior=load(ORIGINAL_LIVE/'status.json')
        assert prior['phase']=='complete' and prior['completed']=={
            k:{'adaptive':60,'fixed10':60} for k in ('fp8','gguf')}
        off=load(INT_OUT/'offline/status.json')
        assert off['phase']=='complete' and off['completed']=={k:500 for k in CLOCKS}
    else:
        wait_for_prior(OFF,PRIOR)
        wait_for_prior(FP8,FP8_OUT)
        status('comparing',completed=counts())
        subprocess.run([sys.executable,'-IBS',str(FP8/'compare.py')],cwd=ROOT,check=True)
        wait_for_prior(GGUF,OUT.with_name(GGUF.name))
        assert (GGUF/'comparison.csv').exists()
    from variant import ready
    assert ready('fp8')
    source=snapshot()
    failures={k:0 for k in MODELS}
    for k in MODELS:(OUT/k).mkdir(exist_ok=True)
    def launch(key,allocation,gate):
        try:
            execute(key,allocation,source,gate)
        except BaseException:
            if gate is not None:gate.abort()
            raise
    # Initial launch reserves five distinct GPUs. A retry only replaces the failed pair.
    active={}
    gate=None
    pool=ThreadPoolExecutor(max_workers=len(MODELS))
    try:
        while True:
            for key,future in list(active.items()):
                if not future.done():continue
                del active[key]
                try:future.result()
                except Exception:
                    error=traceback.format_exc()
                    failures[key]+=1
                    write(OUT/key/'status.json',dict(phase='recovering',utc=utc(),
                          error=error,failures=failures[key],completed=counts(key)))
                    print(utc(),key,error,flush=True)
            current=counts()
            pending=[k for k in MODELS if k not in active and sum(current[k].values())<2*PER_ARM]
            if not pending and not active:break
            if pending and max(failures[k] for k in pending)<3:
                try:allocation=allocate(pending)
                except (subprocess.SubprocessError,OSError) as exc:
                    status('inventory_unavailable',error=str(exc),completed=current)
                    delay()
                    continue
                if allocation:
                    gate=threading.Barrier(len(pending)) if len(pending)>1 else None
                    for k in pending:
                        active[k]=pool.submit(launch,k,allocation[k],gate)
            if not active and any(failures[k]>=3 for k in pending):
                raise RuntimeError('Live pair failed repeatedly, see branch logs')
            branches={k:load(OUT/k/'status.json') for k in MODELS if (OUT/k/'status.json').exists()}
            status('online' if active else 'waiting_for_gpus',completed=current,branches=branches,failures=failures)
            delay(8)
    finally:
        cancel.set()
        if gate:gate.abort()
        pool.shutdown(wait=True)
    status('scoring',completed=counts())
    for k in MODELS:
        subprocess.run([sys.executable,'-BSu',str(HERE/'report.py')],cwd=ROOT,check=True,
                       env=dict(os.environ,Q4_LIVE_VARIANT=k))
    if not INTERVALS:
        from timing_pair import compare
        compare()
    status('complete',completed=counts())

if __name__=='__main__':
    guard=(OUT/'watch.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def interrupt(sig,frame):raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,interrupt)
    try:watch()
    except BaseException:
        status('interrupted',completed=counts(),error=traceback.format_exc())
        raise
