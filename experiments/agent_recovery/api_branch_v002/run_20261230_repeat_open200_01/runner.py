"""Serial OpenNav cohorts borrowing the already resident V3-B native and MDW services."""
import argparse,csv,fcntl,signal,subprocess,sys,tempfile
from types import SimpleNamespace
from pathlib import Path
from prepare import (HERE,ROOT,OUT,PREV,PRIOR,PREVIOUS,INITIAL,OLD,ABL,CTL,GROUPS,DONORS,CAP,
                     sha,read,save,utc,os,time,prepare)
sys.path.insert(0,str(ROOT))
from scripts import run_parallel_branch as shared,v3b_api_pool
from scripts.evo_workers import freeze
from scripts.v3b_pool import workers,broker
from core.paths import model_environment,model_python,model_root
from core.v3b_responses import ResponsesThread
import repeat,routes

def register():
    prepare()
    lock=read(PREVIOUS/'locked.json')
    files=[*HERE.glob('*.py'),HERE/'start.sh',HERE/'b.md',HERE/'direct.md',
           HERE/'efficiency/ledger.py',ABL/'efficiency/collect.py',PREVIOUS/'locked.json']
    ids={}
    for group,(expert,bench,n) in GROUPS.items():
        run=HERE/group;out=OUT/group
        for child in ('episodes','workers'):(out/child).mkdir(exist_ok=True,parents=True)
        original=INITIAL/group/'launch.json'
        assert sha(original)==lock['launches'][group]['launch_sha256']
        frozen=read(original)
        inherited=[]
        for rel,h in frozen['snapshot'].items():
            if rel.startswith(str(PRIOR.relative_to(ROOT))+'/'):continue
            if sha(ROOT/rel)!=h:raise RuntimeError('Changed baseline '+rel)
            inherited.append(ROOT/rel)
        p=frozen['protocol']
        ids[group]=(run/'episodes.txt').read_text().split()
        ref=read(run/'native.json')
        assert p['expert']==ref['expert']==expert and p['benchmark']==ref['benchmark']==bench
        assert p['ids']==ids[group]==list(ref['episodes']) and len(set(ids[group]))==len(ids[group])==n
        assert p['seed']==ref['seed']==100 and p['supervisor_seed']==2 and p['max_recovery']==CAP
        assert sha(HERE/'b.md')==lock['prompt_sha256'] and sha(ROOT/ref['source'])==ref['source_sha256']
        p.pop('prerequisite')
        p.update(controller='api_v3b_repeat_'+group,route_priority=list(routes.ENDPOINTS),
                 baseline_lock=sha(PREVIOUS/'locked.json'),baseline_launch=sha(original),
                 group_order=list(GROUPS),threads=[['review','select','execute'],['review','execute']],
                 direct_when='verdict == deviation and confirmed_deviations >= 2 within this episode',
                 direct_execute_tools=repeat.direct_tools(ResponsesThread('',None,None).tools))
        p['navigation_prompts']['direct']=(HERE/'direct.md').read_text().strip()
        freeze(out,files+inherited+[run/k for k in ('native.json','candidate.json','episodes.txt')],p)
    assert ids['stream_open100']==ids['asena_open100']
    return ids

def runtime(pid):
    path=Path('/proc',str(pid))
    if path.stat().st_uid!=os.getuid():raise RuntimeError('Unexpected service owner')
    env=(path/'environ').read_bytes().split(b'\0')
    raw=next(k.split(b'=',1)[1] for k in env if k.startswith(b'V3B_POOL_RUNTIME='))
    d=Path(raw.decode())
    if d.parent!=Path('/tmp') or d.stat().st_uid!=os.getuid() or d.stat().st_mode&0o077:
        raise RuntimeError('Unexpected runtime location')
    return d

def services(group):
    info=read(CTL/'barrier.json')
    if (CTL/'return').exists() or (CTL/'returned.json').exists():raise RuntimeError('Old work has resumed')
    if not Path('/proc',str(info['pid'])).exists():raise RuntimeError('Missing handover guard')
    status=read(PREV/'status.json')
    state=read(PREV/'concurrency.json')
    d=DONORS[group];g=info['gates'][d]
    lock=PREV/d/'episodes'/g/'worker.lock'
    if not lock.is_fifo() or not lock.samefile(CTL/(d+'.fifo')):raise RuntimeError('Claim barrier unavailable')
    if status['phase']!='running' or status['pid']!=1609470:raise RuntimeError('Original scheduler unavailable')
    result={}
    for tag,v in info['residents'].items():
        if v['group']!=d:continue
        if status['groups'][d]['active'].get(tag)!=v['driver'] or state['residents'].get(tag)!=d:
            raise RuntimeError('Unexpected service change '+tag)
        if tag in state['leases'] or any(k.startswith(tag+'.') for k in state['active_stages']):return {}
        # No pending clients: the original worlds must actually be waiting for the
        # unopened claim, not merely between two leases or waiting on the API.
        alive=[]
        for lane,pid in v['lanes'].items():
            p=Path('/proc',str(pid))
            if not p.exists():continue
            if int((p/'stat').read_text().split()[3])!=v['driver']:raise RuntimeError('Lane was replaced')
            if (p/'wchan').read_text().strip()!='wait_for_partner':return {}
            alive.append(lane)
        if not alive:raise RuntimeError('Lost the original simulation owner')
        resident=v.get('parent_tag',tag)
        directory=runtime(v['pid'])
        if not (directory/resident).is_socket():raise RuntimeError('Missing resident endpoint')
        assert v['expert']==GROUPS[group][0] and v['devices']==['cuda:0']
        result[resident]=dict(v,service_dir=str(directory),donor=tag)
    if len(result)!=2:raise RuntimeError('Expected two resident pairs')
    return result

def driver(args):
    group=args.group;out=OUT/group
    protocol=read(out/'launch.json')['protocol']
    expert,benchmark,_=GROUPS[group]
    assert protocol['expert']==expert and protocol['benchmark']==benchmark
    if group=='asena_open100' and not (OUT/'stream_complete.json').exists():
        raise RuntimeError('StreamVLN must finish first')
    v3b_api_pool.configure(CAP)
    workers.PooledAgent=repeat.Agent;workers.PooledEpisode=repeat.Episode
    cfg=SimpleNamespace(mode='online',seed=100,budget=500,max_interventions=3,ids=protocol['ids'],
                        expert=expert,benchmark=benchmark)
    pool=broker.connect(Path(os.environ['V3B_POOL_RUNTIME']),'broker')
    directory=Path(args.service_dir)
    return workers.drive(args,out,cfg,protocol['navigation_prompts'],pool,directory)

def devices():
    raw=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free',
                                 '--format=csv,noheader,nounits'],text=True,timeout=20)
    return {int(i):(uid.strip(),int(free)) for i,uid,free in (s.split(',') for s in raw.splitlines())}

def report(ids,selected,active,phase):
    groups={}
    for g in GROUPS:
        shared.BASE=HERE/g/'native.json'
        s=shared.report(HERE/g,OUT/g,ids[g])
        n=s['scored']
        part='complete' if n==len(ids[g]) else phase if g==selected else 'waiting_for_stream100'
        groups[g]=dict(phase=part,total=len(ids[g]),scored=n,active=active if g==selected else {},
                       in_progress=len(s['in_progress']),technical_interruptions=len(s['technical_interruptions']))
        save(OUT/g/'status.json',dict(utc=utc(),**groups[g]))
    stamp=dict(utc=utc(),pid=os.getpid(),phase=phase,selected=selected,groups=groups,total=200,
               scored=sum(x['scored'] for x in groups.values()),elapsed=round(time.time()-START,2))
    save(OUT/'status.json',stamp)
    return groups[selected]['scored']

def verify_completion(g,ids):
    with (HERE/g/'paired.csv').open() as f:
        rows=list(csv.DictReader(f))
    if len(rows)!=100 or {(r['episode'],r['seed']) for r in rows}!={(i,'100') for i in ids[g]}:
        raise RuntimeError('Incomplete cohort')
    for r in rows:
        rec=read(OUT/g/'episodes'/r['episode']/'scored.json')['result']
        assert rec['expert']==GROUPS[g][0] and rec['episode_id']==r['episode'] and rec['seed']==100
        count=0
        for decision in rec['decisions']:
            if decision['verdict']!='deviation':continue
            count+=1
            if count>1 and (decision['strategy']!='takeover' or decision['choice']['reason']!='repeat_deviation'):
                raise RuntimeError('Repeated deviation routing mismatch')
    save(OUT/('stream_complete.json' if g=='stream_open100' else 'asena_complete.json'),
         dict(group=g,utc=utc(),scored=100,paired_sha256=sha(HERE/g/'paired.csv')))

def round_of_work(g,ids,sources,attempt):
    # One pool, two existing services, up to four independent worlds per service.
    # Worlds render on our two ASENA policy GPUs where the most VRAM is available.
    # The expert and MDW never move or reload.
    cards=devices()
    render=sorted(v['gpu'] for v in read(CTL/'barrier.json')['residents'].values() if v['expert']=='asenavln')
    pool=v3b_api_pool.ApiBroker(OUT,secret=routes.credentials(),cap=CAP)
    children={};errors=[]
    expert=GROUPS[g][0]
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='repeat-') as tmp:
        directory=Path(tmp);(directory/'key').write_bytes(os.urandom(32))
        with broker.publish(directory,'broker',pool):
            try:
                for (tag,src),gpu in zip(sorted(sources.items()),render):
                    assert src['uuid']==cards[src['gpu']][0]
                    broker.connect(Path(src['service_dir']),tag)
                    lanes=pool.join(tag,g)
                    slots=min(4,max(0,(cards[gpu][1]-6500)//3400))
                    if not slots:raise RuntimeError('Insufficient room for a rendering context')
                    work=OUT/g/'workers'/tag;work.mkdir(exist_ok=True)
                    save(work/'resident.json',dict(src,borrowed=utc(),render_gpu=gpu,worlds=slots))
                    for lane in lanes[slots:]:pool.lane_exit(lane)
                    for lane in lanes[:slots]:
                        sub=work/lane;sub.mkdir(exist_ok=True)
                        env=model_environment(expert,gpu)
                        env.update(CUDA_VISIBLE_DEVICES=cards[gpu][0],V3B_POOL_RUNTIME=tmp)
                        if expert=='asenavln':env['TRITON_CACHE_DIR']=str(Path(env['XDG_CACHE_HOME'])/'triton')
                        cmd=[str(model_python(expert)),'-Bu',str(HERE/'runner.py'),'--group',g,'--worker',tag,
                             '--lane',lane,'--qwen-gpu',str(src['qwen_gpu']),'--service-dir',src['service_dir']]
                        with (sub/('driver-'+str(attempt)+'.log')).open('ab') as log:
                            proc=subprocess.Popen(cmd,cwd=model_root(expert),env=env,stdin=subprocess.DEVNULL,
                                                  stdout=log,stderr=subprocess.STDOUT)
                        children[lane]=proc
                    print(utc(),'borrow',g,tag,'resident',src['pid'],'render',gpu,slots,flush=True)
                last=-1
                while children:
                    for lane,p in list(children.items()):
                        if p.poll() is None:continue
                        pool.lane_exit(lane)
                        children.pop(lane)
                        if p.returncode:errors.append((lane,p.returncode))
                        print(utc(),'exit',lane,p.returncode,flush=True)
                    n=report(ids,g,{k:p.pid for k,p in children.items()},'running')
                    if n!=last:print(utc(),g,n,'/ 100',flush=True);last=n
                    if children:time.sleep(5)
                return n,errors
            finally:
                # These are only the new Habitat children. Never terminate a resident.
                for p in children.values():
                    if p.poll() is None:p.terminate()
                for p in children.values():p.wait()

def main():
    global START
    START=time.time();os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--group',choices=GROUPS);p.add_argument('--worker');p.add_argument('--lane')
    p.add_argument('--qwen-gpu',type=int);p.add_argument('--service-dir')
    args=p.parse_args()
    if args.lane:return driver(args)
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids=register()
        if args.prepare_only:
            print('Verified',list(ids),'routes',[a[0] for a in routes.credentials()]);return
        v3b_api_pool.configure(CAP)
        def terminate(*_):raise SystemExit(1)
        signal.signal(signal.SIGTERM,terminate);signal.signal(signal.SIGINT,terminate)
        g='stream_open100';done=False
        report(ids,g,{},'waiting_for_residents')
        with (OUT/'efficiency.log').open('ab') as f:
            ledger=subprocess.Popen([sys.executable,'-Bu',str(HERE/'efficiency/ledger.py'),'--watch',str(os.getpid())],
                                    cwd=ROOT,stdin=subprocess.DEVNULL,stdout=f,stderr=f)
        try:
            for g in GROUPS:
                n=report(ids,g,{},'waiting_for_residents')
                stalled=attempt=0
                while n<len(ids[g]):
                    if workers.blocked(OUT/g):raise RuntimeError('Stop requested')
                    info=services(g)
                    if not info:
                        time.sleep(2);continue
                    attempt+=1
                    new,errors=round_of_work(g,ids,info,attempt)
                    stalled=stalled+1 if new==n else 0;n=new
                    if n<100:
                        if not errors or stalled>=shared.MAX_STALLED_EXITS:
                            raise RuntimeError('Unscored tasks after retries')
                        time.sleep(3)
                verify_completion(g,ids)
                print(utc(),'complete',g,n,flush=True)
            report(ids,g,{},'complete')
            done=True
            (CTL/'return').touch()
        finally:
            if not done:report(ids,g,{},'interrupted')
            ledger.wait(timeout=100)
            if ledger.returncode:print('Inspect efficiency.log',flush=True)
    return 0

if __name__=='__main__':sys.exit(main())
