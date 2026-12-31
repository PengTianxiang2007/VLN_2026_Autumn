"""Run the two v004 stages on idle pairs, retaining the residents across stages."""
import argparse
from collections import Counter
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from prepare import ROOT, HERE, OUT, GROUPS, CAP, prepare, read, save, utc
from reporting import summarize, validate_stage
from core.paths import model_environment, model_python, model_root
from scripts import run_parallel_branch as scoring, v3b_api_pool
from scripts.v3b_pool import broker
import routes

STAGES = [('open200', ('stream_open100', 'asena_open100')),
          ('r2r600', ('stream_r2r300', 'asena_r2r300'))]
MAX_PAIRS = 4
POLL = 12
STOP = False


def log(*args):
    print(utc(), *args, flush=True)


def stop(*_):
    global STOP
    STOP = True


def idle_devices(exclude):
    """A missing per-process table is common inside a container. Require low usage too."""
    def rows(flag):
        data = subprocess.check_output(['nvidia-smi', flag, '--format=csv,noheader,nounits'],
                                       text=True, timeout=20)
        return [[s.strip() for s in line.split(',')] for line in data.splitlines() if line.strip()]
    occupied = {x[0] for x in rows('--query-compute-apps=gpu_uuid,pid')}
    idle = {}
    for idx, uid, used, free, busy in rows('--query-gpu=index,uuid,memory.used,memory.free,utilization.gpu'):
        if not all(x.isdigit() for x in (idx,used,free,busy)):
            continue
        n = int(idx)
        if (n in exclude or uid in occupied or int(used)>512 or int(busy)>5 or int(free)<36500):
            continue
        with open(f'/tmp/vln_2026_gpu_{n}.lock','a') as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                continue
        idle[n] = uid
    return idle


def spawn(role, group, tag, nav, qwen, arg, uid, temp, directory):
    expert = GROUPS[group][0]
    env = model_environment(expert, nav)
    env.update(CUDA_VISIBLE_DEVICES=uid, V3B_POOL_RUNTIME=str(temp))
    if expert == 'asenavln':
        env['TRITON_CACHE_DIR'] = str(Path(env['XDG_CACHE_HOME'])/'triton')
    cmd = [str(model_python(expert)), '-Bu', str(HERE/'service.py'), role, group, tag,
           str(nav), str(qwen), str(arg)]
    directory.mkdir(parents=True, exist_ok=True)
    with (directory/f'{role}-{time.time_ns()}.log').open('xb') as stream:
        return subprocess.Popen(cmd, env=env, cwd=model_root(expert), stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=stream)


class Pair:
    def __init__(self, group, nav, qwen, devices, temp, pool):
        self.nav, self.qwen, self.temp, self.pool = nav, qwen, temp, pool
        self.uid = devices[nav]
        self.clients = {}
        self.cooldown = {}
        self.configure(group)
        self.proc = spawn('resident',group,self.tag,nav,qwen,os.getpid(),self.uid,temp,self.work)
        log('loading',self.tag,group,self.proc.pid)

    def configure(self, group):
        self.expert = GROUPS[group][0]
        self.tag = f'{self.nav}-{self.qwen}-{time.time_ns()}'
        self.work = OUT/'services'/self.tag
        self.work.mkdir(parents=True)
        self.lanes = []
        self.since = time.monotonic()

    def switch(self, group):
        # Only after every lane of this expert has drained, including handbacks.
        assert self.lanes and not self.clients and self.tag not in self.pool.leases
        old = self.work
        self.pool.retire(self.tag)
        self.configure(group)
        save(old/'switch.json', dict(tag=self.tag,group=group))
        log('switching expert',old.name,self.tag,group)

    def poll(self):
        for lane,(p,g) in list(self.clients.items()):
            code = p.poll()
            if code is None:
                continue
            with self.pool.cv:
                eid = self.pool.episodes.get(lane)
                self.pool._forget(lane)
                self.pool.cv.notify_all()
            del self.clients[lane]
            self.cooldown[lane] = time.monotonic()+(20 if code else 2)
            log('client exit',g,lane,code)
            if code and not (OUT/g/'halt.json').exists():
                # Completed request-level retries leave a retryable failure record.
                # A loader crash or unknown shutdown must not start a retry storm.
                failures = (OUT/g/'episodes'/str(eid)).glob('attempt-*/failure.json')
                retryable = any(read(path).get('retryable') is True
                                and read(path.with_name('start.json')).get('pid')==p.pid
                                for path in failures if path.with_name('start.json').is_file())
                if not retryable:
                    save(OUT/g/'halt.json',dict(reason='client_exit',pid=p.pid,lane=lane,exit_code=code))
        code = self.proc.poll()
        if code is not None:
            if code==75 and not self.lanes:
                log('pair no longer idle',self.nav,self.qwen)
                return False
            raise RuntimeError(f'resident {self.tag} exited {code}, inspect {self.work}')
        if not self.lanes and (self.work/'ready.json').is_file():
            ready = read(self.work/'ready.json')
            if (ready['pid'],ready['expert'],ready['gpu'],ready['qwen_gpu']) != (
                    self.proc.pid,self.expert,self.nav,self.qwen):
                raise RuntimeError('Wrong resident identity')
            broker.connect(self.temp,self.tag)
            self.lanes = self.pool.join(self.tag,self.expert)
            log('ready',self.tag,self.expert,len(self.lanes))
        if not self.lanes and time.monotonic()-self.since>1200:
            raise RuntimeError('Resident load timed out: '+self.tag)
        return True

    def fill(self, group, count):
        for lane in self.lanes:
            if count<=0:
                break
            if lane in self.clients or self.cooldown.get(lane,0)>time.monotonic():
                continue
            path = OUT/group/'workers'/self.tag/lane
            proc = spawn('client',group,self.tag,self.nav,self.qwen,lane,self.uid,self.temp,path)
            self.clients[lane] = proc,group
            log('client',group,lane,proc.pid)
            count -= 1
        return count

    def status(self):
        return dict(expert=self.expert,nav=self.nav,qwen=self.qwen,pid=self.proc.pid,
                    ready=bool(self.lanes),clients={k:p.pid for k,(p,_) in self.clients.items()})


def shutdown(pairs):
    children = [p for pair in pairs for p,_ in pair.clients.values()]
    for p in children:
        if p.poll() is None:
            p.terminate()
    for p in children:
        try:
            p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    for pair in pairs:
        (pair.work/'retire').touch()
    for pair in pairs:
        try:
            pair.proc.wait(timeout=90)
        except subprocess.TimeoutExpired:
            pair.proc.terminate()
            pair.proc.wait(timeout=70)
        if pair.lanes:
            pair.pool.retire(pair.tag,crashed=True)


def group_status(g, ids):
    summary = summarize(g,ids)
    failures = Counter(r['episode'] for r in summary['technical_interruptions'])
    exhausted = sorted(i for i,n in failures.items() if n>=scoring.EPISODE_ATTEMPTS
                       and not (OUT/g/'episodes'/i/'scored.json').exists())
    return dict(scored=summary['scored'],total=len(ids),baseline=summary['baseline'],
                recovery=summary['recovery'],in_progress=len(summary['in_progress']),
                remaining=len(ids)-summary['scored']-len(exhausted),exhausted=exhausted,
                technical_interruptions=len(summary['technical_interruptions']),
                policy_failures=len(summary['policy_failures']))


def dispatch(ids, temp, pool):
    pairs, available, finished = [], {}, []
    status = {}
    last = None
    def record(phase, **extra):
        nonlocal last
        data = dict(utc=utc(),pid=os.getpid(),phase=phase,stage=stage,finished_stages=finished,
                    groups=status,scored=sum(r['scored'] for r in status.values()),
                    total=sum(map(len,ids.values())),idle_gpus=sorted(available),
                    residents={p.tag:p.status() for p in pairs},**extra)
        save(OUT/'status.json',data)
        progress = (stage,phase,data['scored'],tuple(data['idle_gpus']))
        if progress!=last:
            log('status',progress)
            last=progress
    stage = STAGES[0][0]
    try:
        for stage,groups in STAGES:
            by_expert = {GROUPS[g][0]:g for g in groups}
            previous = {}
            while not STOP and not (OUT/'stop').exists():
                for p in pairs[:]:
                    if not p.poll():
                        pairs.remove(p)
                for g in groups:
                    status[g]=group_status(g,ids[g])
                running = sum(len(p.clients) for p in pairs)
                if (OUT/'halt.json').exists() or any((OUT/g/'halt.json').exists() for g in groups):
                    if not running:
                        record('interrupted',reason='manual_review')
                        return
                    record('draining',reason='manual_review')
                    time.sleep(POLL)
                    continue
                left = {e:status[g]['remaining'] for e,g in by_expert.items()}
                if not any(left.values()):
                    if running:
                        record('draining')
                        time.sleep(3)
                        continue
                    if any(status[g]['exhausted'] for g in groups):
                        record('interrupted',reason='attempts_exhausted')
                        return
                    record('validating')
                    validate_stage(groups,ids)
                    finished.append(stage)
                    log('validated',stage)
                    break
                # Hold the same physical pair across stages. If both models need a
                # turn on one pair, switch only after the old expert is fully idle.
                if len(pairs)<MAX_PAIRS:
                    try:
                        available=idle_devices({i for p in pairs for i in (p.nav,p.qwen)})
                    except (subprocess.SubprocessError,OSError) as err:
                        log('GPU probe failed',type(err).__name__)
                        available={}
                    free=sorted(i for i,u in available.items() if previous.get(i)==u)
                    previous=available.copy()
                else:
                    available,free={},[]
                busy=Counter(p.expert for p in pairs)
                needed={e:sum(len(p.clients) for p in pairs if p.expert==e) for e in by_expert}
                def target():
                    eligible=[e for e,n in left.items() if n>max(needed[e],busy[e]*4)]
                    return min(eligible,key=lambda e:(busy[e],-left[e])) if eligible else None
                while len(free)>=2 and len(pairs)<MAX_PAIRS:
                    expert=target()
                    if not expert:break
                    nav,qwen=free.pop(0),free.pop(0)
                    pairs.append(Pair(by_expert[expert],nav,qwen,available,temp,pool))
                    busy[expert]+=1
                for p in pairs:
                    other=target()
                    if not other or not p.lanes or p.expert==other or needed[p.expert]:
                        continue
                    if not left[p.expert] or (not busy[other] and busy[p.expert]>1):
                        busy[p.expert]-=1
                        p.switch(by_expert[other])
                        busy[other]+=1
                for expert,group in by_expert.items():
                    count=left[expert]-needed[expert]
                    for pair in pairs:
                        if pair.expert==expert and count>0:
                            count=pair.fill(group,count)
                phase='running' if any(p.clients for p in pairs) else 'loading' if pairs else 'waiting_for_gpus'
                record(phase)
                for _ in range(POLL):
                    if STOP or (OUT/'stop').exists():break
                    time.sleep(1)
            else:
                record('stopped')
                return
        record('complete')
        (OUT/'done').touch()
    except BaseException as exc:
        record('interrupted',reason=type(exc).__name__)
        raise
    finally:
        shutdown(pairs)
        log('services released')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (OUT/'done').exists():
            log('already complete')
            return
        signal.signal(signal.SIGTERM,stop)
        signal.signal(signal.SIGINT,stop)
        ids=prepare(freeze_runs=not args.check)
        v3b_api_pool.configure(CAP)
        pool=v3b_api_pool.ApiBroker(OUT,secret=routes.credentials(),cap=CAP)
        if args.check:
            log('verified', {g:len(v) for g,v in ids.items()},'idle',sorted(idle_devices(set())))
            return
        with tempfile.TemporaryDirectory(prefix='v004-',dir='/tmp') as directory:
            path=Path(directory)
            (path/'key').write_bytes(os.urandom(32))
            with broker.publish(path,'broker',pool):
                dispatch(ids,path,pool)


if __name__=='__main__':
    main()
