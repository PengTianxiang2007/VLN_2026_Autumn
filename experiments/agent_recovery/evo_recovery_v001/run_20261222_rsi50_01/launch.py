"""Five paired passes. Each persistent worker owns one GPU and one shared-queue consumer."""
import os
import sys
import signal
import shutil
import subprocess
import time
import traceback
import fcntl
from functools import partial
from pathlib import Path
from urllib.parse import quote, urlsplit

from rules import HERE, OUT, IDS, ENDPOINT, MODEL, EFFORT, h, configure, version, validate, prompt
from core.evo_recovery.service import local_server, terminate
from scripts.evaluate import check_gpu

F = h.full
read, update, now = F.read, F.update, F.now
os.environ['RECOVERY_RESPONSES_ENDPOINT'] = ENDPOINT
os.environ.pop('RECOVERY_API_KEY',None)
SUP, WORKERS = 6, [0,3,4,5,7]
ROUNDS=5
RECOVERY_PROXY='127.0.0.1:17890'

def recovery_policy(g, rules):
    password=(h.ROOT.parents[2]/'mihomo/config/client.pass').read_text().strip()
    if not password:
        raise RuntimeError('Missing personal Mihomo credential')
    proxy=f"http://peng:{quote(password, safe='')}@{RECOVERY_PROXY}"
    v=configure(g,rules)
    v.base.run_codex=partial(v.base.run_codex,https_proxy=proxy)
    return v

def status(phase, **kw):
    update(OUT/'status.json',dict(phase=phase,utc=now(),pid=os.getpid(),**kw))
    print(now(),phase,kw,flush=True)

def folder(g):
    return OUT / f'G{g}'

def prepare(g, service):
    dest=folder(g)
    rules=validate(read(HERE/'g0.json' if not g else folder(g-1)/'next.json'))
    policy=dict(prompt=prompt(rules),tools=h.CONTRACT['tools'])
    service_dir=str(service.relative_to(h.ROOT/'outputs'))
    if dest.exists():
        cfg=read(dest/'launch.json')
        if read(dest/'rules.json')!=rules or cfg['ids']!=IDS or read(dest/'policy.json')!=policy:
            raise RuntimeError('Changed rules or cohort on resume')
        if cfg.get('recovery_proxy')!=RECOVERY_PROXY:
            raise RuntimeError('Changed recovery proxy on resume')
        if cfg['service_dir']!=service_dir:
            update(dest/'launch.json',dict(cfg,service_dir=service_dir))
        return dest
    stage=OUT/f'.G{g}-{time.time_ns()}'
    stage.mkdir()
    for name in ['locks','episodes','incomplete']:
        (stage/name).mkdir()
    source=read(OUT/'snapshot.json')
    cfg=dict(h.BASE, ids=IDS,utc=now(),workers=WORKERS,qwen_gpu=SUP,
             model=MODEL,effort=EFFORT,policy=version(g),variant='rsi50',tag=dest.name,
             backend='responses',provider='codebot.one',recovery_launcher='core.rsi_harness',
             isolation={'responses':h.connection('responses')},rsi=True,
             max_interventions=3,max_moves=500,branch_reentry='see rules.json',source=source,
             service_dir=service_dir,recovery_proxy=RECOVERY_PROXY,reserve_percent=0,pause_at_remaining=None,
             commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=h.ROOT,text=True).strip())
    update(stage/'rules.json',rules)
    update(stage/'policy.json',policy)
    update(stage/'launch.json',cfg)
    stage.rename(dest)
    return dest

def snapshot():
    path=OUT/'snapshot.json'
    if path.exists():
        hashes=read(path)
        if any(F.digest(h.ROOT/p)!=s for p,s in hashes.items()):
            raise RuntimeError('Frozen source changed')
        return
    hashes=h.BASE['source'].copy()
    if any(F.digest(h.ROOT/p)!=s for p,s in hashes.items()):
        raise RuntimeError('Underlying T2 source changed')
    for p in [HERE/'launch.py', HERE/'rules.py', HERE/'g0.json', HERE/'ids.txt',
              Path(h.__file__),h.T2/'policy.json',h.T2/'launch.json',
              F.RPC/'prepare.py', h.ROOT/'core/rsi_harness.py',h.ROOT/'core/recovery_responses.py',
              h.ROOT/'core/recovery_harness.py',h.ROOT/'core/evo_recovery/harness.py',
              h.model_root('streamvln')/'streamvln/streamvln_eval_rxr.py']:
        hashes[str(p.relative_to(h.ROOT))]=F.digest(p)
    for p in hashes:
        target=OUT/'source'/p
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(h.ROOT/p,target)
    update(path,hashes)

def resident(gpu,service,key):
    # LocalReader is already running by the time the private key is bound.
    original=F.worker
    def work(card,env,expert,reader,service_name,ds):
        if not all(p.is_cuda for p in expert.policy.model.parameters()):
            raise RuntimeError('Expert weights not fully resident')
        print(now(),'resident',card,os.getpid(),flush=True)
        os.environ['RECOVERY_API_KEY']=key
        F.read_counter=lambda: None
        for line in sys.stdin:
            if line.strip()=='quit':
                break
            g,attempt=map(int,line.split())
            F.OUT=folder(g)
            spec=read(F.OUT/'launch.json')
            assert spec['isolation']=={'responses':h.connection('responses')}
            rules=read(F.OUT/'rules.json')
            assert spec['recovery_proxy']==RECOVERY_PROXY
            F.policy=lambda: recovery_policy(g,rules)
            print(now(),'Recovery HTTPS via',RECOVERY_PROXY,flush=True)
            result='complete'
            try:
                original(card,env,expert,reader,service_name,ds)
            except Exception:
                traceback.print_exc()
                if expert.slots!=set(range(3)):
                    raise
                result='failed'
            update(F.OUT/f'pass-{attempt}-{card}.json',dict(utc=now(),result=result))
    F.worker=work
    F.SERVICE=service
    F.OUT=folder(int(sys.argv[4]))
    F.navigate(gpu)

def spawn(gpu,service,g,key):
    env=h.model_environment('streamvln',gpu)
    env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(
        ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    with (service/f'gpu{gpu}.log').open('ab') as log:
        p=subprocess.Popen([str(h.model_python('streamvln')),'-Bu',str(HERE/'launch.py'),'worker',
                            str(gpu),str(service),str(g)],cwd=h.model_root('streamvln'),env=env,
                           stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,text=True)
    p.stdin.write(key+'\n')
    p.stdin.flush()
    return p

def missing(dest):
    return [i for i in IDS if not (dest/'episodes'/('episode-'+i)/'scored.json').exists()]

def run_round(g,workers,server):
    dest=folder(g)
    for n in range(4):
        todo=missing(dest)
        if not todo:
            return
        token=time.time_ns()
        for i in todo:
            for part in (dest/'episodes'/('episode-'+i),dest/'locks'/i):
                if part.exists():
                    part.rename(dest/'incomplete'/f'{part.name}-{token}')
        status('navigating',generation=g,attempt=n,scored=50-len(todo),
               workers={i:p.pid for i,p in workers.items()},service=str(server))
        for p in workers.values():
            p.stdin.write(f'{g} {token}\n')
            p.stdin.flush()
        flags=[dest/f'pass-{token}-{i}.json' for i in workers]
        while not all(f.exists() for f in flags):
            if any(p.poll() is not None for p in workers.values()):
                raise RuntimeError('Navigation process exited, see worker logs')
            time.sleep(2)
        if missing(dest):
            print(now(),'retrying incomplete cases only',missing(dest),flush=True)
            time.sleep(15*(n+1))
    if missing(dest):
        raise RuntimeError('Unscored episodes remain; review withheld')

def review(g):
    dest=folder(g)
    if (dest/'next.json').exists():
        validate(read(dest/'next.json'))
        return
    status('reviewing',generation=g,scored=50)
    for n in range(3):
        ret=subprocess.run([sys.executable,'-Bu',str(HERE/'review.py'),str(g)],cwd=h.ROOT,
                           stdin=subprocess.DEVNULL)
        if (dest/'next.json').exists():
            validate(read(dest/'next.json'))
            return
        print(now(),'review attempt failed',n,ret.returncode,flush=True)
        time.sleep(15)
    raise RuntimeError('Review not published, refusing to advance')

def stop(jobs):
    for p in jobs.values():
        if p.poll() is None:
            try:
                p.stdin.write('quit\n')
                p.stdin.close()
            except BrokenPipeError:
                pass
    for p in jobs.values():
        try:
            p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:
                p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

def launch(key):
    snapshot()
    start=0
    while start<ROUNDS and folder(start).exists() and not missing(folder(start)):
        review(start)
        start+=1
    if start==ROUNDS:
        return
    for i in WORKERS:
        check_gpu(i,30000)
    check_gpu(SUP,37000)
    service=OUT/f'service-{time.time_ns()}'
    service.mkdir()
    prepare(start,service)
    status('starting',generation=start,supervisor=SUP,workers=WORKERS,service=str(service))
    jobs={}
    with local_server(SUP,'route53-qwen27b',service,max_seqs=8,kv_bytes=3*1024**3,eager_read=True) as url:
        (service/'port').write_text(str(urlsplit(url).port))
        try:
            for gpu in WORKERS:
                jobs[gpu]=spawn(gpu,service,start,key)
            for g in range(start,ROUNDS):
                prepare(g,service)
                run_round(g,jobs,service)
                if g+1<ROUNDS:
                    review(g)
        finally:
            stop(jobs)
    review(ROUNDS-1)

if __name__=='__main__':
    os.umask(0o077)
    key=sys.stdin.readline().strip()
    if not key:
        raise ValueError('Missing private credential')
    if sys.argv[1:2]==['worker']:
        resident(int(sys.argv[2]),Path(sys.argv[3]),key)
    else:
        with (OUT/'coordinator.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            signal.signal(signal.SIGTERM,terminate)
            try:
                launch(key)
                status('complete',rounds=ROUNDS,scored=ROUNDS*len(IDS))
            except BaseException as exc:
                status('stopped',reason=type(exc).__name__)
                raise
