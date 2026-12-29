"""Supervise individual workers. Keep the live service owner until the shared queue drains."""
import os,sys,time,signal,subprocess,shutil
from pathlib import Path
import launch as l
import strict
import follow

h,full=l.h,l.full
prefix=l.HERE.name
def live(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().split(') ')[1][0] not in ('Z','X')
    except FileNotFoundError:
        return False


def worker(root,gpu,key):
    from core.recovery_responses import ResponsesTools
    # Only retry transport failures, before any returned tool calls are dispatched.
    original=ResponsesTools.__call__
    def retry(self,session,*a,**kw):
        post=session.post
        def send(*args,**kwargs):
            for delay in (5,12,25,None):
                response=post(*args,**kwargs)
                if response.status_code not in (502,503,504) or delay is None:
                    return response
                print(full.now(),'transient API',response.status_code,'waiting',delay,flush=True)
                response.close()
                time.sleep(delay)
        session.post=send
        try:
            return original(self,session,*a,**kw)
        finally:
            session.post=post
    ResponsesTools.__call__=retry
    cfg=full.read(root/'launch.json')
    if gpu not in cfg['workers']:
        # Extend the allowed cards for this worker only. Do not alter the frozen manifest.
        assert gpu in full.read(root/'repair.json')['workers']
        read=full.read
        def runtime(path):
            v=read(path)
            if Path(path)==root/'launch.json':
                v['workers']=[*v['workers'],gpu]
            return v
        full.read=runtime
    handler={'temporal':strict,'full':l}.get(cfg['layer'],follow)
    handler.worker(root,gpu,key)


def start(root,gpu,key,jobs):
    env=h.model_environment('streamvln',gpu)
    env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(
       ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    with (root/f'restart-{gpu}-{time.time_ns()}.log').open('xb') as log:
        l.spawn([str(h.model_python('streamvln')),'-Bu',__file__,'worker',str(root),str(gpu)],
            key,jobs,env=env,cwd=h.model_root('streamvln'),stdout=log,stderr=subprocess.STDOUT)
    print(full.now(),'started',gpu,jobs[-1].pid,flush=True)
    return jobs[-1]


def pool(root,key,extra=(),owner=None):
    cfg=full.read(root/'launch.json')
    cards=cfg['workers']+list(extra)
    ids=set(cfg['ids'])
    pids={}; jobs=[]; active={}; failures={}; blocked=set(); startup={}; disabled=set(); idle_since=None
    archive=root/'unscored_attempts'
    archive.mkdir(exist_ok=True)
    full.update(root/'repair.json',dict(utc=full.now(),workers=cards,owner=owner,
        source=full.digest(Path(__file__)),layer=cfg['layer']))
    shutil.copyfile(__file__,root/'source'/'repair.py')
    for g in cfg['workers']:
        path=root/f'gpu{g}.json'
        if path.exists():
            pids[g]=full.read(path)['pid']
    try:
        while True:
            if owner and not live(owner):
                raise RuntimeError('Service owner exited')
            for g,pid in list(pids.items()):
                if g in active:
                    if active[g].poll() is None:continue
                    del active[g]
                elif live(pid):continue
                del pids[g]
                path=root/f'gpu{g}.json'
                state=full.read(path) if path.exists() else {}
                print(full.now(),'worker exited',g,pid,state.get('phase'),state.get('current'))
                if state.get('pid')!=pid or (state.get('phase')!='complete' and state.get('current') is None):
                    startup[g]=startup.get(g,0)+1
                    if startup[g]>=2:
                        disabled.add(g)
                if state.get('pid')==pid:
                    path.rename(archive/f'status-{g}-{pid}.json')
                # The lock was created by one worker. Archive before making this ID available.
                for lock in (root/'locks').iterdir():
                    f=lock/'owner.json'
                    ep=root/'episodes'/('episode-'+lock.name)
                    if (ep/'scored.json').exists() or not f.exists() or full.read(f)['pid']!=pid:continue
                    k=lock.name
                    failures[k]=failures.get(k,0)+1
                    if failures[k]>=4:
                        blocked.add(k)
                        continue
                    dest=archive/f'{k}-{pid}'
                    if ep.exists():ep.rename(dest)
                    lock.rename(archive/f'lock-{k}-{pid}')
            locked={d.name for d in (root/'locks').iterdir()}
            free=ids-locked-blocked
            if not free and not pids:break
            for g in cards:
                if g in disabled or g in pids or not free:continue
                try:l.check_gpu(g,30000)
                except RuntimeError:continue
                p=start(root,g,key,jobs)
                pids[g]=p.pid
                active[g]=p
                free.pop()
            if not pids:
                if idle_since is None:idle_since=time.monotonic()
                if time.monotonic()-idle_since>180 or len(disabled)==len(cards):break
            else:idle_since=None
            time.sleep(4)
    finally:
        l.close(jobs)
    scored={f.parent.name[8:] for f in root.glob('episodes/*/scored.json')}
    result=dict(utc=full.now(),complete=scored==ids,missing=sorted(ids-scored),scored=len(scored),failures=failures)
    full.update(root/'repair_exit.json',result)
    if not owner:full.update(root/'exit.json',result)
    print(full.now(),result)


def main(mode,key):
    if mode=='follow':
        follow.pool=pool
        follow.main(key)
        return
    if mode=='repair':
        owner=1064384
        root=h.OUTPUT/(prefix+'_fill_temporal_3')
        extra=[5]
    elif mode=='normalguard':
        owner=1058298
        root=h.OUTPUT/(prefix+'_full')
        extra=[]
    else:
        raise ValueError(mode)
    assert str(l.HERE.relative_to(h.ROOT)).encode() in Path(f'/proc/{owner}/cmdline').read_bytes()
    if mode=='normalguard':
        # Leave the original scheduler alone until a worker actually fails.
        while live(owner):
            if any(full.read(p)['phase']=='failed' for p in root.glob('gpu*.json')):
                if Path(f'/proc/{owner}/wchan').read_text().strip()=='do_wait':
                    os.kill(owner,signal.SIGSTOP)
                    break
            time.sleep(4)
        else:return
    try:
        pool(root,key,extra,owner)
    finally:
        if live(owner):os.kill(owner,signal.SIGCONT)


if __name__=='__main__':
    signal.signal(signal.SIGTERM,l.terminate)
    key=sys.stdin.readline().strip()
    if not key:raise ValueError('Missing credential')
    if sys.argv[1]=='worker':worker(Path(sys.argv[2]),int(sys.argv[3]),key)
    else:main(sys.argv[1],key)
