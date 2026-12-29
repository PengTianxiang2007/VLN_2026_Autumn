"""Continue this specific running cohort with four resident experts and two supervisors."""
import fcntl
import os
from pathlib import Path
import json
import signal
import shutil
import subprocess
import sys
import time
from contextlib import ExitStack,contextmanager
from urllib.request import build_opener,ProxyHandler

import launch as l
from core.evo_recovery.service import terminate

run=l.HERE
out=l.OUT
dual=out/'dual-qwen'
queue=l.read(dual/'queue.json')
primary=Path(queue['service'])
control=Path('/proc/1988115')
mapping={0:'gpu6',3:'tp3_5',5:'tp3_5',7:'gpu6'}
pids={int(k):v for k,v in queue['workers'].items()}
old_readers={3:1988537,5:1988538}
l.WORKERS[:]=sorted(pids)
assert pids=={0:1988183,3:1988132,5:1988135,7:1988138}
assert l.h.ROOT==Path.cwd()
opener=build_opener(ProxyHandler({}))

def state(proc):
    try:return (proc/'stat').read_text().split()[2]
    except FileNotFoundError:return None

def verify_control():
    assert state(control)=='T' and (control/'cwd').resolve()==l.h.ROOT
    assert (control/'cmdline').read_bytes().split(b'\0')[-2].endswith(b'/run_20261222_rsi50_01/scale.py')
    assert state(Path('/proc/1967124'))=='T'
    assert (Path('/proc/1967124/fd/6')).resolve()==primary/'qwen.log'

def endpoint(gpu):
    verify_control()
    proc=Path('/proc')/str(pids[gpu])
    assert (proc/'stat').read_text().split()[3]==control.name
    assert (proc/'cmdline').read_bytes().split(b'\0')[-5:]==[
        os.fsencode(x) for x in ('worker',str(gpu),str(primary),'0','')]
    fd=control/'fd'/str(queue['fd'][str(gpu)])
    assert os.readlink(fd)==os.readlink(proc/'fd/0') and os.readlink(fd).startswith('pipe:')
    return fd

def check_service(port):
    with opener.open(f'http://127.0.0.1:{port}/v1/models',timeout=8) as conn:
        assert any(v['id']=='route53-qwen27b' for v in json.load(conn)['data'])

def wait_replica():
    while True:
        info=l.read(dual/'replica.json')
        if info['phase']=='ready':
            check_service(info['port'])
            return info
        if info['phase']!='loading' or state(Path('/proc')/str(info['pid'])) in (None,'Z'):
            raise RuntimeError('Second server failed to start, original service preserved')
        time.sleep(3)

@contextmanager
def switch_client(gpu,port):
    # At a completed pass the model is waiting for its next command. Only the
    # CPU subprocess is suspended. Its private request/response pipes stay open.
    endpoint(gpu)
    old=Path('/proc')/str(old_readers[gpu])
    worker=Path('/proc')/str(pids[gpu])
    args=(old/'cmdline').read_bytes().split(b'\0')
    assert (old/'stat').read_text().split()[3]==worker.name and (old/'cwd').resolve()==l.h.ROOT
    assert args[-3:-1]==[b'core.evo_recovery.m192_client',(primary/'port').read_bytes().strip()]
    assert (old/'wchan').read_text().strip()=='pipe_read'
    for src,dst in [('0','147'),('1','148')]:
        assert os.readlink(old/'fd'/src).startswith('pipe:')
        assert os.readlink(old/'fd'/src)==os.readlink(worker/'fd'/dst)
    token=queue['tokens'][str(gpu)]
    assert l.read(out/'G0'/f'pass-{token}-{gpu}.json')['result']=='complete'
    child=None
    ready=dual/f'reader-{gpu}-{time.time_ns()}.ready'
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONPATH='')
    env.pop('RECOVERY_API_KEY',None)
    os.kill(int(old.name),signal.SIGSTOP)
    try:
        for _ in range(100):
            if state(old)=='T':break
            time.sleep(.02)
        assert state(old)=='T'
        with (old/'fd/0').open('rb',buffering=0) as source, (old/'fd/1').open('wb',buffering=0) as dest, \
                (dual/f'reader-{gpu}.log').open('ab') as log:
            child=subprocess.Popen([os.fsdecode(args[0]),'-Bu',str(run/'dual_reader.py'),str(port),str(ready)],
                cwd=l.h.ROOT,env=env,stdin=source,stdout=dest,stderr=log)
        deadline=time.monotonic()+240
        while not ready.exists():
            if child.poll() is not None or time.monotonic()>deadline:
                raise RuntimeError(f'CPU reader {gpu} failed initialization')
            time.sleep(.2)
        print(l.now(),'Switched CPU client',gpu,'pid',child.pid,'port',port,flush=True)
        yield child
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if state(old)=='T' and (old/'stat').read_text().split()[3]==worker.name:
            os.kill(int(old.name),signal.SIGCONT)

def install_manifest(g,replica):
    dest=l.prepare(g,primary)
    cfg=l.read(dest/'launch.json')
    cfg.update(workers=sorted(pids),qwen_gpus=[6,3,5],supervisor_by_worker=mapping,
               supervisor_services={'gpu6':str(primary),'tp3_5':replica['service']},
               supervisor_ports={'gpu6':int((primary/'port').read_text()),'tp3_5':replica['port']})
    l.update(dest/'launch.json',cfg)
    return dest

def serve_round(g,replica,clients):
    dest=install_manifest(g,replica)
    def check():
        if any(state(Path('/proc')/str(pid)) in (None,'Z') for pid in pids.values()):
            raise RuntimeError('Resident worker exited')
        if any(reader.poll() is not None for reader in clients.values()):
            raise RuntimeError('CPU client exited')
    def send(gpu):
        check()
        token=time.time_ns()
        with endpoint(gpu).open('wb',buffering=0) as cmd:
            cmd.write(f'{g} {token}\n'.encode())
        pending[gpu]=token
    def report():
        l.status('navigating',generation=g,workers=pids,supervisor_by_worker=mapping,
                 service=str(primary),replica=replica['service'],proxy=l.RECOVERY_PROXY,
                 pass_tokens=pending,attempt=attempt,scored=len(l.IDS)-len(l.missing(dest)))
    for attempt in range(4):
        todo=l.missing(dest)
        if not todo:return
        pending={}
        if g==0 and attempt==0:
            # Both live cases keep their original tokens and locks. An active
            # worker may already have picked up its next shared-queue task.
            for gpu in (0,7):
                token=queue['tokens'][str(gpu)]
                if not (dest/f'pass-{token}-{gpu}.json').exists():pending[gpu]=token
        else:
            token=time.time_ns()
            for i in todo:
                for path in (dest/'episodes'/('episode-'+i),dest/'locks'/i):
                    if path.exists():path.rename(dest/'incomplete'/f'{path.name}-{token}')
        for gpu in sorted(pids):
            if gpu not in pending:send(gpu)
        report()
        while pending:
            check()
            for gpu,token in list(pending.items()):
                flag=dest/f'pass-{token}-{gpu}.json'
                if not flag.exists():continue
                pending.pop(gpu)
                if l.read(flag)['result']=='failed':
                    worker=l.read(dest/f'gpu{gpu}.json')
                    if not worker.get('current'):raise RuntimeError('Failed a preflight check')
                    # The unsuccessful episode remains locked until the next pass.
                    if any(not (dest/'locks'/i).exists() for i in l.IDS):send(gpu)
                report()
            if pending:time.sleep(2)
        if l.missing(dest):time.sleep(15*(attempt+1))
    if l.missing(dest):raise RuntimeError('Unscored cases remain, withholding review')

def finish_pool():
    # The original owner reaps its own children and releases Qwen 6 only after
    # the final navigation pass. Reserve all of their weights across reviews.
    verify_control()
    (dual/'release').touch()
    os.kill(int(control.name),signal.SIGTERM)
    os.kill(int(control.name),signal.SIGCONT)
    deadline=time.monotonic()+180
    while state(control) not in (None,'Z') and time.monotonic()<deadline:time.sleep(1)
    if state(control) not in (None,'Z'):raise RuntimeError('Controller cleanup pending')

def main():
    verify_control()
    l.snapshot()
    for gpu in pids:endpoint(gpu)
    check_service(int((primary/'port').read_text()))
    for name in ('dual_runner.py','dual_service.py','dual_reader.py'):
        shutil.copyfile(run/name,dual/name)
    l.update(dual/'source.json',{k.name:l.F.digest(k) for k in dual.glob('*.py')})
    print(l.now(),'Attaching to resident workers',pids,flush=True)
    l.status('navigating',generation=0,workers=pids,service=str(primary),proxy=l.RECOVERY_PROXY,
             scored=len(l.IDS)-len(l.missing(out/'G0')),supervisor_by_worker=mapping,replica='loading')
    replica=wait_replica()
    assert replica['gpus']==[3,5] and replica['tensor_parallel']==2
    with ExitStack() as stack:
        clients={i:stack.enter_context(switch_client(i,replica['port'])) for i in old_readers}
        l.update(dual/'routing.json',dict(utc=l.now(),pid=os.getpid(),workers=pids,
            supervisor_by_worker=mapping,ports={'gpu6':int((primary/'port').read_text()),'tp3_5':replica['port']},
            client_pids={0:1988551,7:1988536,**{i:p.pid for i,p in clients.items()}},
            paused_cpu_clients=old_readers))
        for g in range(l.ROUNDS):
            serve_round(g,replica,clients)
            if g+1<l.ROUNDS:l.review(g)
    finish_pool()
    l.review(l.ROUNDS-1)
    l.status('complete',rounds=l.ROUNDS,scored=l.ROUNDS*len(l.IDS))

if __name__=='__main__':
    os.umask(0o077)
    signal.signal(signal.SIGTERM,terminate)
    with (dual/'runner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:main()
        except BaseException as exc:
            l.update(dual/'interrupted.json',dict(utc=l.now(),pid=os.getpid(),reason=type(exc).__name__))
            raise
