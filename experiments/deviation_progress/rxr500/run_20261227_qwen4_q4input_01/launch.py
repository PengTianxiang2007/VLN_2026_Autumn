"""Schedule fresh Q4 input-only comparisons with the same GPU leases as the frozen baseline."""
import contextlib,fcntl,os,signal,subprocess,sys,time,traceback
from experiment import HERE,OUT,G,q,load,save,utc,digest,bind,tag
phase=sys.argv[1]
arms,tasks=bind(phase)
import schedule as gpu
root=OUT/phase
target=len(tasks)*len(arms)
assert gpu.HERE==HERE and gpu.OUT==root and q.VENV==gpu.VENV
def snapshot():
    dst=root/('source-'+str(time.time_ns()))
    dst.mkdir()
    files=[*HERE.glob('*.py'),HERE/'start.sh',HERE/'split.json',G/'provisional_fixed10.json',
           G/'inputs.sha.json',G/'paired.csv',q.CACHE/'verified.sha256']
    if phase in ('validation','full'): files.append(HERE/'candidate.json')
    if phase in ('validation2','full2'): files.append(HERE/'candidate2.json')
    files.extend(G.glob('*.py'))
    files.extend(q.FP8/f for f in ('dispatch.py','prepare.py','replay.py','compare.py'))
    manifest={}
    for p in files:
        k=p.relative_to(q.BASE)
        copy=dst/k
        copy.parent.mkdir(parents=True,exist_ok=True)
        copy.write_bytes(p.read_bytes())
        manifest[str(k)]=digest(copy)
    manifest.update(binary=digest(q.BIN),task_ids=[tag(c) for c in tasks],variants=arms)
    save(dst/'provenance.json',manifest)
    return dst.name
def run():
    source=snapshot()
    active=[]
    failed=0
    excluded=set()
    primed=True
    previous=None
    try:
        while True:
            if (OUT/'pause').exists() or (root/'pause').exists():raise SystemExit('paused')
            for item in active[:]:
                proc,lock,gs,session=item
                reason=None
                if proc.poll() is None:
                    reason=gpu.stalled(session)
                    if not reason:continue
                if reason or proc.returncode:
                    with contextlib.suppress(ProcessLookupError):os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(timeout=25)
                    if load(session/'launch.json')['inventory'][str(gs[0])]['free']<38900:excluded.update(gs)
                    else:failed+=1
                active.remove(item)
                lock.close()
                save(session/'exit.json',dict(end=utc(),code=proc.returncode,reason=reason))
                print(utc(),'exit',gs,proc.returncode,reason,flush=True)
            done={a:sum(1 for _ in (root/a).glob('*/result.json')) for a in arms}
            left=target-sum(done.values())
            if not active and not left:
                assert all(n==len(tasks) for n in done.values())
                gpu.publish('scoring',completed=done,source=source)
                from evaluate import score
                score(phase,tasks,arms)
                gpu.publish('complete',completed=done,source=source)
                print(utc(),phase,'complete',flush=True)
                return
            if not active and failed>=3:raise RuntimeError('Repeated Q4 worker failures')
            if failed<3 and (not active or (primed and left>12)):
                try:
                    cards=gpu.probe()
                    taken={g for _,_,gs,_ in active for g in gs}
                    # Use one slot on the lower-margin card and two elsewhere.
                    while True:
                        choice=gpu.pick(cards,taken,excluded)
                        if not choice:break
                        g,locks,actual=choice
                        slots=1 if failed or actual[g]['free']<38900 else 2
                        active.append(gpu.spawn(choice,slots))
                        taken.add(g)
                        if not primed or left<=12:break
                except (OSError,subprocess.SubprocessError) as exc:
                    print(utc(),'GPU inventory/launch',repr(exc),flush=True)
            workers=[]
            for proc,_,gs,s in active:
                f=s/'worker.json'
                state=load(f) if f.exists() else dict(phase='loading')
                primed |= state.get('calls',0)>0
                workers.append(dict(pid=proc.pid,name=s.name,cards=gs,state=state))
            state=('running' if primed else 'loading') if active else 'waiting_for_gpus'
            gpu.publish(state,completed=done,target=target,workers=workers,failed_launches=failed,excluded=sorted(excluded),source=source)
            if previous!=(state,done):
                print(utc(),state,done,flush=True)
                previous=(state,done)
            time.sleep(9)
    finally:
        for item in active:gpu.stop(item)
if __name__=='__main__':
    lock=(root/'dispatch.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def terminate(sig,frame): raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,terminate)
    try:run()
    except BaseException:
        gpu.publish('interrupted',error=traceback.format_exc())
        raise
