"""Deploy a separate TP2 FP8 instance on each pair of available GPUs."""
import contextlib, fcntl, json, os, signal, subprocess, sys, time, traceback
from pathlib import Path
from replay import HERE, OUT, ROOT, MODEL, inputs, jobs, engine_config, utc, digest, save, load

BASE=ROOT.parents[2]
PY=BASE/'envs/qwen4-vllm/bin/python'
def probe():
    def rows(args):
        s=subprocess.check_output(['nvidia-smi',args,'--format=csv,noheader,nounits'],text=True,timeout=20)
        return [list(map(str.strip,line.split(','))) for line in s.splitlines() if line.strip()]
    apps=rows('--query-compute-apps=gpu_uuid,pid')
    cards={}
    for g,u,m,b in rows('--query-gpu=index,uuid,memory.free,utilization.gpu'):
        if g.isnumeric() and 0<=int(g)<8:
            cards[int(g)]=dict(uuid=u,free=int(m) if m.isnumeric() else 0,
                               healthy=m.isnumeric() and b.isnumeric() and u.startswith('GPU-'),
                               busy=int(b) if b.isnumeric() else None,
                               pids=[p for uuid,p in apps if uuid==u])
    return cards

def lease(groups):
    stack=contextlib.ExitStack()
    try:
        for g in sorted(groups):
            for name in ['vln_2026_gpu_'+str(g),'camera_pe_local_gpu'+str(g)]:
                fd=stack.enter_context(open('/tmp/'+name+'.lock','a'))
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        stack.close()
        return None
    return stack

def try_group(cards,others,reduced):
    # Leave room for each rank's CUDA context, visual encoder, KV and activations.
    cards={g:c for g,c in cards.items() if c['healthy']}
    single=not (OUT/'tp1-failed.json').exists()
    if single and others:return None
    sizes=[(1 if single else 2,34000 if reduced==0 else 35800)]
    for tp,minimum in sizes:
        eligible=[g for g,c in cards.items() if not c['pids'] and c['busy']<10 and g not in others and c['free']>=minimum]
        if len(eligible)<tp:continue
        import itertools
        for gs in sorted(itertools.combinations(eligible,tp),key=lambda gs:-sum(cards[g]['free'] for g in gs)):
            locks=lease(gs)
            if locks is None:continue
            try:
                actual=probe()
                if all(g in actual and actual[g]['healthy'] and not actual[g]['pids'] and actual[g]['busy']<10 and actual[g]['free']>=minimum for g in gs):
                    return list(gs),locks,actual
            except BaseException:
                locks.close()
                raise
            locks.close()
    return None

def stalled(session):
    # An engine can die while its parent waits for NCCL ranks indefinitely.
    info=session/'worker.json'
    started=info.exists()
    stamp=info if started else session/'launch.json'
    age=time.time()-stamp.stat().st_mtime
    if age>(360 if started else 1200):
        return f'no progress for {int(age)}s'
    if age>40:
        with (session/'engine.log').open('rb') as f:
            f.seek(max(0,os.fstat(f.fileno()).st_size-65536))
            tail=f.read()
        for error in (b'EngineDeadError:',b'torch.OutOfMemoryError:',b'torch.AcceleratorError: CUDA error:'):
            if error in tail:return error.decode()
    return None

def stop(child):
    proc,locks,_,_=child
    try:
        if proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=90)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait()
    finally:locks.close()

def start(pick,attempt):
    gs,locks,cards=pick
    session=OUT/('worker-'+str(time.time_ns()))
    session.mkdir()
    opts=engine_config(len(gs),1 if len(gs)==1 else (12 if attempt==0 else 6))
    env=os.environ.copy()
    env['CUDA_VISIBLE_DEVICES']=','.join(cards[g]['uuid'] for g in gs)
    env['VLLM_HOST_IP']='127.0.0.1'
    command=[str(PY),'-Bu',str(HERE/'replay.py'),str(session)]
    cfg=dict(start=utc(),cards=gs,inventory=cards,engine=opts,command=command,attempt=attempt)
    save(session/'launch.json',cfg)
    with (session/'engine.log').open('xb') as log:
        proc=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                env=env,start_new_session=True,stdin=subprocess.DEVNULL)
    print(utc(),'loading',gs,session.name,proc.pid,flush=True)
    return proc,locks,gs,session

def publish(state,**kwargs):
    save(OUT/'status.json',dict(phase=state,utc=utc(),pid=os.getpid(),**kwargs))

def dispatch():
    guard=(OUT/'dispatch.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    tasks=inputs()
    checks=BASE/'resources/cache/modelscope-downloads'/MODEL.name/'verified.sha256'
    assert len(checks.read_text().splitlines())==55
    assert MODEL.name=='Qwen4-35B-A3B-FP8' and load(MODEL/'config.json')['quantization_config']['quant_method']=='fp8'
    assert all((MODEL/l.split('  ',1)[1]).is_file() for l in checks.read_text().splitlines())
    assert (BASE/'envs/qwen4-vllm/bin/python').is_file()
    snapshot={p.name:digest(p) for p in HERE.glob('*.py')}
    snapshot['model_manifest']=digest(checks)
    snapshot['data']=digest(OUT/'inputs.json')
    saved=OUT/('source-'+str(time.time_ns()))
    saved.mkdir()
    for p in HERE.glob('*.py'):(saved/p.name).write_bytes(p.read_bytes())
    save(saved/'fingerprints.json',snapshot)
    def interrupt(sig,frame):raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,interrupt)
    active=[]
    failures=0
    last=None
    try:
        while True:
            for item in active[:]:
                p,locks,gs,session=item
                reason=None
                if p.poll() is None:
                    reason=stalled(session)
                    if not reason:continue
                    print(utc(),'stalled',gs,reason,flush=True)
                    publish('recovering',cards=gs,reason=reason)
                # Each worker owns an isolated session. Reap orphan ranks as well.
                if reason or p.returncode:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(p.pid,signal.SIGKILL)
                    p.wait(timeout=30)
                active.remove(item)
                locks.close()
                save(session/'exit.json',dict(end=utc(),code=p.returncode,reason=reason))
                print(utc(),'exit',gs,p.returncode,flush=True)
                if len(gs)==1 and p.returncode:
                    save(OUT/'tp1-failed.json',dict(end=utc(),cards=gs,code=p.returncode,reason=reason,session=session.name))
                    print(utc(),'single-card attempt failed; switch to TP2',flush=True)
                else:failures+=int(p.returncode!=0)
            done={k:sum(1 for _ in (OUT/k).glob('*/result.json')) for k in ('adaptive','fixed10')}
            if not active and sum(done.values())==1000:
                publish('scoring',completed=done)
                subprocess.run([sys.executable,'-B',str(HERE/'score.py')],check=True,cwd=ROOT)
                publish('complete',completed=done)
                print(utc(),'complete',flush=True)
                return
            if not active and failures>=3:raise RuntimeError('Worker failed repeatedly. See worker logs.')
            try:cards=probe()
            except (subprocess.SubprocessError,OSError) as e:
                print(utc(),'GPU inventory unavailable',str(e),flush=True)
                time.sleep(20)
                continue
            taken={g for child in active for g in child[2]}
            # Validate the first TP2 deployment before allocating more pairs.
            primed=not active or any((x[3]/'worker.json').exists() and load(x[3]/'worker.json')['calls']>0 for x in active)
            if primed and len(taken)<8 and failures<3 and (not active or sum(done.values())<900):
                choice=try_group(cards,taken,failures)
                if choice:
                    if not active or sum(done.values())<900:
                        active.append(start(choice,failures))
            workers=[]
            for proc,_,gs,session in active:
                info=session/'worker.json'
                workers.append(dict(name=session.name,pid=proc.pid,cards=gs,
                    state=load(info) if info.exists() else dict(phase='loading')))
            state=('waiting_for_gpus' if not workers else 'loading' if all(w['state']['phase']=='loading' for w in workers) else 'running')
            publish(state,completed=done,workers=workers,gpus=cards,failed_launches=failures)
            if last!=(state,done):
                print(utc(),state,done,flush=True)
                last=(state,done)
            time.sleep(20)
    except BaseException:
        publish('interrupted',error=traceback.format_exc())
        raise
    finally:
        for item in active:stop(item)

if __name__=='__main__':dispatch()
