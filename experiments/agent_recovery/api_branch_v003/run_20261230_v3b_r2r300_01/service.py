"""R2R residents survive individual Habitat clients and the native/MDW transition."""
from pathlib import Path
from contextlib import contextmanager, ExitStack
import fcntl,os,signal,sys,time,traceback
from types import SimpleNamespace
from prepare import HERE,ROOT,OUT,CTL,GROUPS,CAP,read,save,utc
from core.evo_recovery.experts import Experts
from core.evo_recovery.runtime import Episode
from core.evo_recovery.mdw_reader import resident_mdw
from core.evo_recovery import service as gpu_service
from scripts.run_branch_recovery import configuration
from scripts import v3b_api_pool
from scripts.v3b_pool import broker,workers
from scripts.v3b_pool.sessions import Resident
import routes

class Control(Episode):
    thumbnails=False
    def run(self):
        self.version='r2r_native_episode_rng'
        return super().run()

class NoAgent:
    def __init__(self,*args):pass
    def abort(self):pass

def client(g,tag,nav,q,lane,mode):
    root=(OUT/'native' if mode=='native' else OUT)/g
    p=read(root/'launch.json')['protocol']
    assert p['mode']==mode and p['expert']==GROUPS[g][0] and p['benchmark']=='r2r'
    v3b_api_pool.configure(CAP)
    if mode=='native':
        workers.PooledAgent,workers.PooledEpisode=NoAgent,Control
    else:
        workers.PooledAgent=routes.Agent
    args=SimpleNamespace(group=g,worker=tag,lane=lane,qwen_gpu=q)
    cfg=SimpleNamespace(mode='native' if mode=='native' else 'online',
        **{k:p[k] for k in ('expert','benchmark','ids','seed','budget','max_interventions')})
    directory=Path(os.environ['V3B_POOL_RUNTIME'])
    pool=broker.connect(directory,'broker')
    return workers.drive(args,root,cfg,p['navigation_prompts'],pool,directory)

def resident(g,tag,nav,q,parent,donor=None):
    import torch
    directory=Path(os.environ['V3B_POOL_RUNTIME'])
    work=OUT/g/'workers'/tag
    expert=GROUPS[g][0]
    def alive():
        return os.getppid()==parent and not (OUT/'stop').exists() and not (work/'retire').exists()
    def finish(*_):raise SystemExit(0)
    signal.signal(signal.SIGTERM,finish)
    policy=Experts(expert,100)
    model=policy.policy.model
    if expert=='asenavln':model=model.model
    assert not model.training and {str(p.device) for p in model.parameters()}=={'cuda:0'}
    host=Resident(policy,None)
    row=dict(pid=os.getpid(),gpu=nav,qwen_gpu=q,expert=expert,uuid=os.environ['CUDA_VISIBLE_DEVICES'],
             parameters=sum(p.numel() for p in model.parameters()),devices=['cuda:0'])
    if donor:
        # A finished expert can continue serving MDW for the new policy on
        # that pair. Keep the old GPU lease until the new policy is loaded.
        mdw_host=broker.connect(directory,donor)
        host.review=mdw_host.review
        with broker.publish(directory,tag,host):
            save(work/'resident.json',dict(row,utc=utc(),mdw_donor=donor))
            save(work/'mdw_ready.json',dict(row,utc=utc(),mdw_donor=donor))
            while alive():time.sleep(2)
        return 0
    with broker.publish(directory,tag,host),ExitStack() as leases:
        save(work/'resident.json',dict(row,utc=utc()))
        while alive() and not (CTL/'returned.json').exists():time.sleep(1)
        if not alive():return 0
        for index in (nav,q):
            lock=leases.enter_context(open('/tmp/vln_2026_gpu_'+str(index)+'.lock','a'))
            while alive():
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);break
                except BlockingIOError:time.sleep(.5)
            if not alive():return 0
        save(work/'locks.json',dict(row,utc=utc()))
        # Only this process owns both project GPU locks. Native Habitat clients
        # already render on the supervision card while the old service exits.
        @contextmanager
        def inherited(index,minimum):
            assert index==q
            import subprocess
            while alive():
                s=subprocess.check_output(['nvidia-smi','-i',str(q),'--query-gpu=memory.free','--format=csv,noheader,nounits'],text=True)
                if int(s.strip())>=minimum:break
                time.sleep(3)
            if not alive():raise SystemExit(0)
            yield
        gpu_service.reserve=inherited
        _,systems,_=configuration()
        while alive():
            attempt=work/('qwen-'+str(time.time_ns()))
            attempt.mkdir()
            try:
                with resident_mdw(q,attempt,systems) as mdw:
                    host.mdw=mdw
                    save(work/'mdw_ready.json',dict(row,utc=utc(),reader=mdw.proc.pid))
                    try:
                        while alive() and mdw.proc.poll() is None:
                            if host.factory is not None and (work/'mdw_only').exists():
                                with host.nav_lock:
                                    assert host.session is None
                                    host.factory=None
                                    del model,policy
                                    torch.cuda.empty_cache()
                            time.sleep(2)
                    finally:
                        (work/'mdw_ready.json').unlink(missing_ok=True)
                        host.mdw=None
            except Exception:
                traceback.print_exc()
            if alive():time.sleep(10)
    return 0

if __name__=='__main__':
    role,g,tag,nav,q,*rest=sys.argv[1:]
    if role=='resident':sys.exit(resident(g,tag,int(nav),int(q),int(rest[0]),*rest[1:]))
    if role=='client':sys.exit(client(g,tag,int(nav),int(q),*rest))
    raise ValueError(role)
