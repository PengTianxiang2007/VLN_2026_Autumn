"""Run both matched RxR-150 cohorts on the existing residents, one handoff per expert."""
from prepare import (HERE,ROOT,OPEN,RAW,OUT,CTL,PREV,GROUPS,CAP,read,save,utc,sha,prepare)
import fcntl,os,sys,time,subprocess,signal,tempfile
from types import SimpleNamespace
from pathlib import Path
from contextlib import contextmanager
from core.paths import model_environment,model_python,model_root
from scripts.v3b_pool import broker,workers
from scripts import run_parallel_branch as shared,v3b_api_pool
import repeat,routes

LIMIT={'stream_rxr150':8,'asena_rxr150':7}
def driver():
    g,tag,lane,q,directory=sys.argv[1:]
    protocol=read(OUT/g/'launch.json')['protocol']
    assert (protocol['expert'],protocol['benchmark'],len(protocol['ids']))==GROUPS[g]
    cfg=SimpleNamespace(mode='online',**{k:protocol[k] for k in ('seed','budget','max_interventions','ids','expert','benchmark')})
    args=SimpleNamespace(worker=tag,group=g,lane=lane,qwen_gpu=int(q))
    v3b_api_pool.configure(CAP)
    workers.PooledAgent=repeat.Agent
    workers.PooledEpisode=repeat.Episode
    pool=broker.connect(Path(os.environ['V3B_POOL_RUNTIME']),'broker')
    return workers.drive(args,OUT/g,cfg,protocol['navigation_prompts'],pool,Path(directory))

def runtime(pid):
    p=Path('/proc',str(pid))
    assert p.stat().st_uid==os.getuid()
    v=next(v for v in (p/'environ').read_bytes().split(b'\0') if v.startswith(b'V3B_POOL_RUNTIME='))
    d=Path(v.split(b'=',1)[1].decode())
    assert d.parent==Path('/tmp') and d.stat().st_uid==os.getuid() and not d.stat().st_mode&0o077
    return d

def sources():
    state=read(CTL/'barrier.json')
    old=read(PREV/'status.json')
    assert old['phase']=='running' and old['pid']==1609470
    assert not (CTL/'returned.json').exists()
    result={g:{} for g in GROUPS}
    for key,v in state['residents'].items():
        g=v['group'].replace('rxr300','rxr150')
        assert old['groups'][v['group']]['active'][key]==v['driver']
        assert v['expert']==GROUPS[g][0] and v['devices']==['cuda:0']
        d=runtime(v['pid']);tag=v.get('parent_tag',key)
        broker.connect(d,tag)
        gate=PREV/v['group']/'episodes'/state['gates'][v['group']]/'worker.lock'
        assert gate.is_fifo() and gate.samefile(CTL/(v['group']+'.fifo'))
        for child in v['lanes'].values():
            path=Path('/proc',str(child))
            if path.exists():assert (path/'wchan').read_text().strip()=='wait_for_partner'
        result[g][tag]=dict(v,donor=key,service_dir=str(d))
    assert all(len(pairs)==2 for pairs in result.values())
    return result

@contextmanager
def keep_residents():
    # These D/E clients are already blocked before claim(). Preserve that wait
    # even if the older OpenNav helper opens its pipes before RxR-150 finishes.
    # All GPU model servers, their supervisors and all OpenNav clients stay live.
    pairs=sources()
    held={}
    try:
        for group in pairs.values():
            for v in group.values():
                for lane,pid in v['lanes'].items():
                    proc=Path('/proc',str(pid))
                    if not proc.exists():continue
                    args=(proc/'cmdline').read_bytes().decode().split(chr(0))
                    fields=(proc/'stat').read_text().split()
                    assert int(fields[3])==v['driver'] and proc.stat().st_uid==os.getuid()
                    assert '--lane' in args and lane in args and (proc/'wchan').read_text()=='wait_for_partner'
                    assert any(x.endswith('run_20261230_v3b_rxr_de_01/handover/pipeline.py') for x in args)
                    held[pid]=fields[21]
                    os.kill(pid,signal.SIGSTOP)
        time.sleep(.25)
        assert all(Path('/proc',str(p),'stat').read_text().split()[2]=='T' for p in held)
        save(OUT/'handoff.json',dict(utc=utc(),phase='reserved',waiting_clients=held,owner=os.getpid(),pairs=pairs))
        yield pairs
    finally:
        for pid,start in held.items():
            p=Path('/proc',str(pid),'stat')
            if p.exists() and p.read_text().split()[21]==start:
                os.kill(pid,signal.SIGCONT)
        save(OUT/'returned.json',dict(utc=utc(),clients=list(held)))

def ready(g):
    name=g.split('_')[0];group=name+'_open100'
    marker=RAW/(name+'_complete.json')
    if not marker.exists():return False
    if name=='asena' and not (RAW/'parallel/returned.json').exists():return False
    if name=='stream' and read(RAW/'status.json')['groups'][group]['active']:return False
    assert read(marker)['scored']==100 and read(OPEN/group/'summary.json')['scored']==100
    return not any(v['group']==g.replace('rxr150','rxr300') and key in read(PREV/'concurrency.json')['leases']
                   for key,v in read(CTL/'barrier.json')['residents'].items())

def start(g,pool,pairs,directory,procs,attempt):
    rows=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free','--format=csv,noheader,nounits'],text=True)
    cards={int(i):(u.strip(),int(n)) for i,u,n in (s.split(',') for s in rows.splitlines())}
    render=sorted(v['gpu'] for v in read(CTL/'barrier.json')['residents'].values() if v['expert']=='asenavln')
    for (tag,v),gpu in zip(sorted(pairs.items()),render):
        assert cards[v['gpu']][0]==v['uuid']
        broker.connect(Path(v['service_dir']),tag)
        if tag in pool.groups:pool.retire(tag)
        lanes=pool.join(tag,g)
        n=min(len(lanes),LIMIT[g]-len(procs),max(0,(cards[gpu][1]-5500)//3100))
        if n<=0:raise RuntimeError('No safe render slots on '+str(gpu))
        for lane in lanes[n:]:pool.lane_exit(lane)
        work=OUT/g/'workers'/tag;work.mkdir(exist_ok=True)
        save(work/'resident.json',dict(v,borrowed=utc(),render_gpu=gpu,worlds=n))
        for lane in lanes[:n]:
            sub=work/lane;sub.mkdir(exist_ok=True)
            env=model_environment(v['expert'],gpu)
            env.update(CUDA_VISIBLE_DEVICES=cards[gpu][0],V3B_POOL_RUNTIME=str(directory))
            if v['expert']=='asenavln':env['TRITON_CACHE_DIR']=str(Path(env['XDG_CACHE_HOME'])/'triton')
            cmd=[str(model_python(v['expert'])),'-Bu',str(HERE/'runner.py'),g,tag,lane,str(v['qwen_gpu']),v['service_dir']]
            with (sub/f'run-{attempt}.log').open('ab') as log:
                procs[lane]=subprocess.Popen(cmd,cwd=model_root(v['expert']),env=env,stdin=subprocess.DEVNULL,
                                             stdout=log,stderr=subprocess.STDOUT)
        print(utc(),'handoff',g,tag,'resident PID',v['pid'],'lanes',n,flush=True)

def report(ids,children,phases,phase):
    groups={}
    for g in GROUPS:
        shared.BASE=HERE/g/'native.json'
        row=shared.report(HERE/g,OUT/g,ids[g])
        groups[g]=dict(phase=phases[g],scored=row['scored'],total=150,active={k:p.pid for k,p in children[g].items()},
                       in_progress=len(row['in_progress']),interruptions=len(row['technical_interruptions']))
        save(OUT/g/'status.json',dict(utc=utc(),**groups[g]))
    save(OUT/'status.json',dict(utc=utc(),phase=phase,pid=os.getpid(),groups=groups,
         scored=sum(s['scored'] for s in groups.values()),total=300,max_recovery=CAP))
    return groups

def dispatch(ids,pool,folder,pairs):
    children={g:{} for g in GROUPS}
    phases={g:'waiting_for_own_open100' for g in GROUPS}
    attempts={g:0 for g in GROUPS}
    summary=report(ids,children,phases,'waiting')
    with (OUT/'efficiency.log').open('ab') as log:
        ledger=subprocess.Popen([sys.executable,'-Bu',str(HERE/'efficiency/ledger.py'),'--watch',str(os.getpid())],
                               cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
    done=False
    try:
        while True:
            for g,procs in children.items():
                if workers.blocked(OUT/g):raise RuntimeError('Stop requested')
                for lane,p in list(procs.items()):
                    if p.poll() is not None:
                        pool.lane_exit(lane);del procs[lane]
                        print(utc(),'exit',lane,p.returncode,flush=True)
                if procs or phases[g]=='complete':continue
                if not ready(g):continue
                shared.BASE=HERE/g/'native.json'
                n=shared.report(HERE/g,OUT/g,ids[g])['scored']
                if n==150:
                    phases[g]='complete'
                    save(OUT/(g+'_complete.json'),dict(utc=utc(),count=n,paired=sha(HERE/g/'paired.csv')))
                    print(utc(),g,'complete',flush=True)
                    continue
                if attempts[g]>=shared.MAX_STALLED_EXITS:raise RuntimeError('Incomplete cohort '+g)
                attempts[g]+=1
                start(g,pool,pairs[g],folder,procs,attempts[g])
                phases[g]='running'
            summary=report(ids,children,phases,'running' if any(children.values()) else 'waiting')
            if all(p=='complete' for p in phases.values()):
                done=True;break
            time.sleep(4)
    finally:
        for procs in children.values():
            for p in procs.values():
                if p.poll() is None:p.terminate()
            for p in procs.values():p.wait()
            procs.clear()
        report(ids,children,phases,'complete' if done else 'interrupted')
        ledger.wait(timeout=110)

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids=prepare();pairs=sources()
        print(utc(),'prepared',[(g,len(ids[g]),list(pairs[g]),ready(g)) for g in GROUPS],flush=True)
        v3b_api_pool.configure(CAP)
        pool=v3b_api_pool.ApiBroker(OUT,secret=routes.credentials(),cap=CAP)
        if '--prepare-only' in sys.argv:return 0
        def stop(*_):raise SystemExit(1)
        signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGTERM,stop)
        with tempfile.TemporaryDirectory(dir='/tmp',prefix='rxr-repeat-') as temp:
            d=Path(temp);(d/'key').write_bytes(os.urandom(32))
            with broker.publish(d,'broker',pool),keep_residents() as pairs:dispatch(ids,pool,d,pairs)
    return 0

if __name__=='__main__':sys.exit(driver() if len(sys.argv)==6 else main())
