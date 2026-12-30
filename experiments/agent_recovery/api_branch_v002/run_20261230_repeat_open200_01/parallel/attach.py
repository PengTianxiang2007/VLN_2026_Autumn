"""Start both existing ASENA pairs while the original StreamVLN dispatcher stays live."""
from pathlib import Path
import sys,os,signal,time,subprocess,tempfile,fcntl,shutil
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import runner as r
from prepare import HERE,OUT,PREV,CTL,read,save,utc,sha
from scripts.v3b_pool import broker,workers
from scripts import v3b_api_pool
import repeat,routes
G='asena_open100'
S='stream_open100'
D=OUT/'parallel'
T=OUT/G
FILE=Path(__file__).resolve()
CAP=7

def drive():
    tag,lane,supervisor,directory=sys.argv[1:]
    assert tag in read(D/'allocation.json')['pairs'] and lane.startswith(tag+'.')
    p=read(T/'launch.json')['protocol']
    assert p['expert']=='asenavln' and p['benchmark']=='opennav100' and len(p['ids'])==100
    cfg=SimpleNamespace(mode='online',**{k:p[k] for k in ('seed','budget','max_interventions','ids','expert','benchmark')})
    args=SimpleNamespace(worker=tag,group=G,lane=lane,qwen_gpu=int(supervisor))
    v3b_api_pool.configure(CAP)
    workers.PooledAgent=repeat.Agent
    workers.PooledEpisode=repeat.Episode
    pool=broker.connect(Path(os.environ['V3B_POOL_RUNTIME']),'broker')
    return workers.drive(args,T,cfg,p['navigation_prompts'],pool,Path(directory))

def status(procs,phase):
    original=read(OUT/'status.json')
    if original['selected']==G and original['phase']=='waiting_for_residents':
        r.shared.BASE=HERE/G/'native.json'
        r.shared.report(HERE/G,T,read(T/'launch.json')['protocol']['ids'])
    group=read(HERE/G/'summary.json')
    ac=read(D/'concurrency.json') if (D/'concurrency.json').exists() else {}
    sc=read(OUT/'concurrency.json')
    a=group['scored']
    s=original['groups'][S]['scored']
    save(D/'status.json',dict(utc=utc(),pid=os.getpid(),phase=phase,active={k:p.pid for k,p in procs.items()},
        scored=a,in_progress=len(group['in_progress']),interruptions=len(group['technical_interruptions']),
        stream_scored=s,combined_scored=a+s,recovery_cap=15,
        stream_api=sc.get('active',0),asena_api=ac.get('active',0),
        rate_signals=sc.get('rate_signals',0)+ac.get('rate_signals',0)))
    return a

def run_round(pairs,attempt):
    pool=v3b_api_pool.ApiBroker(D,secret=routes.credentials(),cap=CAP)
    cards=r.devices()
    procs={};errors=0
    with tempfile.TemporaryDirectory(prefix='repeat-asena-',dir='/tmp') as tmp:
        base=Path(tmp)
        (base/'key').write_bytes(os.urandom(32))
        with broker.publish(base,'broker',pool):
            try:
                for tag,src in sorted(pairs.items()):
                    gpu,q=src['gpu'],src['qwen_gpu']
                    assert (gpu,q) in ((0,2),(5,3)) and src['uuid']==cards[gpu][0]
                    lanes=pool.join(tag,G)
                    if cards[gpu][1]<6500+3400*len(lanes):raise RuntimeError('Insufficient free render memory')
                    work=T/'workers'/tag;work.mkdir(exist_ok=True)
                    save(work/'resident.json',dict(src,borrowed=utc(),render_gpu=gpu,worlds=len(lanes)))
                    for lane in lanes:
                        sub=work/lane;sub.mkdir(exist_ok=True)
                        env=r.model_environment('asenavln',gpu)
                        env.update(CUDA_VISIBLE_DEVICES=src['uuid'],V3B_POOL_RUNTIME=tmp,
                                   TRITON_CACHE_DIR=str(Path(env['XDG_CACHE_HOME'])/'triton'))
                        cmd=[str(r.model_python('asenavln')),'-Bu',str(FILE),tag,lane,str(q),src['service_dir']]
                        with (sub/f'parallel-{attempt}.log').open('ab') as log:
                            procs[lane]=subprocess.Popen(cmd,cwd=r.model_root('asenavln'),env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                    print(utc(),tag,'ASENA PID',src['pid'],'nav',gpu,'Qwen',q,'simulators',len(lanes),flush=True)
                last=-1
                while procs:
                    for lane,p in list(procs.items()):
                        if p.poll() is None:continue
                        pool.lane_exit(lane);del procs[lane]
                        errors+=int(bool(p.returncode))
                        print(utc(),'exit',lane,p.returncode,flush=True)
                    n=status(procs,'running')
                    if n!=last:print(utc(),'scores',n,flush=True);last=n
                    if procs:time.sleep(4)
            finally:
                for p in procs.values():
                    if p.poll() is None:p.terminate()
                for p in procs.values():p.wait()
    return errors

def main():
    os.umask(0o077)
    def stop(*args):raise SystemExit(1)
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    with (D/'lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        st=read(OUT/'status.json')
        assert st['pid']==1619431 and st['selected']==S and st['phase']=='running'
        assert len(st['groups'][S]['active'])<=8
        orig=read(T/'launch.json')
        assert all(sha(r.ROOT/k)==v for k,v in orig['snapshot'].items())
        pairs=r.services(G)
        assert {(v['gpu'],v['qwen_gpu']) for v in pairs.values()}=={(0,2),(5,3)}
        for tag,v in pairs.items():broker.connect(Path(v['service_dir']),tag)
        shutil.copyfile(FILE,D/'attach.py')
        save(D/'allocation.json',dict(utc=utc(),pairs=pairs,pid=os.getpid(),change='parallel ASENA + StreamVLN',
              launch_sha256=sha(T/'launch.json'),attach_sha256=sha(FILE),stream_lanes=8,asena_lanes=7,aggregate_cap=15))
        # Reserve each idle pair on the original broker while its RxR clients wait
        # at the claim barrier. The serial dispatcher cannot double-assign a leased pair.
        donor=broker.connect(Path(next(iter(pairs.values()))['runtime']),'broker')
        holds={}
        try:
            for tag,v in sorted(pairs.items()):
                lane=next(iter(v['lanes']))
                leased=donor.acquire(lane,'open200-asena-handoff',False)
                holds[lane]=leased
                assert leased in pairs
            assert set(holds.values())==set(pairs)
            save(D/'leases.json',dict(utc=utc(),leases=holds))
            v3b_api_pool.configure(CAP)
            for n in range(r.shared.MAX_STALLED_EXITS):
                if workers.blocked(T):raise RuntimeError('Stop requested')
                errors=run_round(pairs,n+1)
                count=len(list((T/'episodes').glob('*/scored.json')))
                if count==100:
                    for i in range(8):
                        if status({},'finishing')==100:break
                        time.sleep(2)
                    r.verify_completion(G,{G:orig['protocol']['ids']})
                    status({},'complete')
                    print(utc(),'ASENA 100/100 complete',flush=True)
                    return
                if not errors:break
                time.sleep(5)
            raise RuntimeError('Unscored ASENA episodes after retries')
        except BaseException:
            status({},'interrupted')
            raise
        finally:
            for lane,tag in holds.items():donor.release(lane,tag,False)
            save(D/'returned.json',dict(utc=utc(),pairs=list(holds.values())))

if __name__=='__main__':sys.exit(drive() if len(sys.argv)>1 else main())
