"""Count only finalized files. Use the same GPU leases, worker and slot policy as full Q4."""
import contextlib,fcntl,os,signal,subprocess,sys,time,traceback
from protocol import HERE,OUT,Q4,AB,INTERVALS,PRIOR,q,bind,load,save,utc,digest,replay
phase=sys.argv[1]
tasks=bind(phase)
import schedule as gpu
from score_offline import score
root=OUT/phase
arms=list(replay.CLOCKS)
target=len(tasks)*len(arms)
assert gpu.HERE==HERE and gpu.OUT==root and gpu.VENV==q.VENV
def snapshot():
    dst=root/('source-'+str(time.time_ns()))
    dst.mkdir()
    files=[*HERE.glob('*.py'),HERE/'start.sh',HERE/'inputs.sha.json',AB/'ablated.py',AB/'prompts.json',
           INTERVALS/'intervals.py',q.CACHE/'verified.sha256',Q4/'iq4-nl-rows.patch',Q4/'paired.csv']
    if phase=='no_memory':files.extend([HERE/'no_memory/prompts.json',HERE/'ablation/paired.csv'])
    files.extend(Q4.glob('*.py'))
    files.extend(q.FP8/f for f in ('dispatch.py','prepare.py','replay.py','compare.py'))
    manifest={}
    for p in files:
        k=p.relative_to(q.BASE)
        copy=dst/k
        copy.parent.mkdir(parents=True,exist_ok=True)
        copy.write_bytes(p.read_bytes())
        manifest[str(k)]=digest(copy)
    manifest.update(binary=digest(q.BIN),inputs=digest(root/'inputs.json'))
    save(dst/'provenance.json',manifest)
    return dst.name

def run():
    assert all(load(PRIOR/e/'status.json')['phase']=='complete' for e in ['asena','streamvln'])
    if phase=='offline5':
        assert load(OUT/'status.json')['phase']=='complete' and (HERE/'paired_timing.csv').is_file()
    if phase in ('no_memory','offline'):
        prior='ablation' if phase=='no_memory' else 'no_memory'
        expected={'no_progress':500,'no_spatiotemporal':500} if prior=='ablation' else {'no_memory':500}
        while True:
            if (OUT/'pause').exists() or (root/'pause').exists():raise SystemExit('paused')
            status=load(OUT/prior/'status.json')
            if status['phase']=='complete':
                assert status['completed']==expected and (HERE/prior/'paired.csv').is_file()
                break
            gpu.publish('waiting_for_'+prior,completed={a:0 for a in arms},previous=status.get('completed'))
            time.sleep(9)
    source=snapshot()
    active=[]
    failed=0
    excluded=set()
    primed=False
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
                assert all(n==500 for n in done.values())
                gpu.publish('scoring',completed=done,source=source)
                score(phase,tasks)
                gpu.publish('complete',completed=done,source=source)
                print(utc(),phase,'complete',flush=True)
                return
            if not active and failed>=3:raise RuntimeError('Repeated Q4 worker failures')
            if failed<3 and (not active or (primed and left>30)):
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
                        if not primed or left<=30:break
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
