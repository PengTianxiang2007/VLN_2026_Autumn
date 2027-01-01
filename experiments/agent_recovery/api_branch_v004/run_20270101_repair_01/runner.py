"""Backfill seven v004 groups on free GPU pairs and a spare native GPU."""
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
from prepare import native, verify, pin
import json, hashlib
from core.paths import model_environment, model_python, model_root
from scripts import run_parallel_branch as scoring, v3b_api_pool
from scripts.v3b_pool import broker
import routes

POLL = 5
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
            if code:
                self.cooldown[lane]=time.monotonic()+60
                log('isolated failed client',g,lane,code)
        code = self.proc.poll()
        if code is not None:
            if code==75 and not self.lanes:
                log('pair no longer idle',self.nav,self.qwen)
                return False
            log('resident lost',self.tag,code)
            return False
        if not self.lanes and (self.work/'ready.json').is_file():
            ready = read(self.work/'ready.json')
            if (ready['pid'],ready['expert'],ready['gpu'],ready['qwen_gpu']) != (
                    self.proc.pid,self.expert,self.nav,self.qwen):
                raise RuntimeError('Wrong resident identity')
            broker.connect(self.temp,self.tag)
            self.lanes = self.pool.join(self.tag,self.tag)
            log('ready',self.tag,self.expert,len(self.lanes))
        if not self.lanes and time.monotonic()-self.since>1200:
            raise RuntimeError('Resident load timed out: '+self.tag)
        return True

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



class Pool(v3b_api_pool.ApiBroker):
    def join(self,tag,group):
        with self.cv:
            self.groups[tag]=group
            self.lanes[tag]=[tag+'.'+str(i) for i in range(4)]
            self._record('resident_ready',resident=tag,group=group)
            return list(self.lanes[tag])

def dispatch(ids,temp,pool):
    backup=Path('/mnt/data')/HERE.name
    pairs=[]
    scores={g:{} for g in ids}
    blocked={g:set() for g in ids}
    meta={b:read(HERE/(b+'.json')) for _,b,_ in GROUPS.values()}
    previous={}
    def snapshot():
        for g in ids:
            for folder in (OUT/g/'episodes').iterdir():
                i=folder.name
                if i in scores[g]: continue
                path=folder/'scored.json'
                if path.is_file():
                    data=path.read_bytes()
                    r=json.loads(data)['result']
                    expert,b,_=GROUPS[g]
                    verify((r['expert'],r['episode_id'],r['seed'],r['budget'],r['mode'],r['scene'],
                            hashlib.sha256(r['instruction'].encode()).hexdigest())==
                           (expert,i,100,500,'native' if native(g) else 'online',meta[b][i]['scene'],meta[b][i]['instruction']),path)
                    verify((not native(g) or not r['decisions']) and r['success'] in (0,1) and 0<=r['spl']<=1,path)
                    pin(backup/g/(i+'.json'),data)
                    scores[g][i]=r
                    blocked[g].discard(i)
                elif (folder/'review.json').exists() or len(list(folder.glob('attempt-*/failure.json')))>=scoring.EPISODE_ATTEMPTS:
                    blocked[g].add(i)
    def pick(left,only_native=False,expert=None):
        counts=Counter(p.expert for p in pairs if (p.qwen<0)==only_native)
        wants={e:sum(n for g,n in left.items() if GROUPS[g][0]==e and native(g)==only_native)
               for e in ['streamvln','asenavln'] if not expert or e==expert}
        e=max(wants,key=lambda k:wants[k]/(counts[k]+1))
        return next((g for g in ids if GROUPS[g][0]==e and native(g)==only_native and left[g]>0),None)
    try:
        for g in ids:
            (backup/g).mkdir(exist_ok=True,parents=True)
            pin(backup/g/'launch.json',(OUT/g/'launch.json').read_bytes())
        pin(backup/'asena_native_open100.json',(HERE/'asena_native_open100.json').read_bytes())
        while not STOP and not (OUT/'stop').exists():
            for p in pairs[:]:
                if not p.poll():
                    shutdown([p])
                    pairs.remove(p)
            snapshot()
            live=Counter(g for p in pairs for _,g in p.clients.values())
            left={g:max(0,len(ids[g])-len(scores[g])-len(blocked[g])-live[g]) for g in ids}
            if not any(left.values()) and not sum(live.values()):break
            try: free=idle_devices({u for p in pairs for u in (p.nav,p.qwen)})
            except (OSError,subprocess.SubprocessError) as exc:
                log('GPU poll deferred',type(exc).__name__)
                free={}
            available=[i for i in free if previous.get(i)==free[i]]
            previous=free
            while len(available)>=2 and pick(left) and sum(p.qwen>=0 for p in pairs)<4:
                g=pick(left)
                pairs.append(Pair(g,available.pop(0),available.pop(0),free,temp,pool))
            if available and pick(left,True) and (not pick(left) or not any(p.qwen<0 for p in pairs)):
                pairs.append(Pair(pick(left,True),available[0],-1,free,temp,pool))
            for p in pairs[:]:
                if not p.lanes:continue
                for idx,lane in enumerate(p.lanes):
                    if lane in p.clients or p.cooldown.get(lane,0)>time.monotonic():continue
                    if p.qwen<0 and idx>0: continue
                    g=pick(left,False,p.expert) if p.qwen>=0 else None
                    if idx==3 or not g:
                        g=pick(left,True,p.expert) or g
                    if not g or (native(g) and any(native(h) for _,h in p.clients.values())):continue
                    proc=spawn('client',g,p.tag,p.nav,p.qwen,lane,p.uid,temp,OUT/g/'workers'/p.tag/lane)
                    p.clients[lane]=proc,g
                    log('client',g,lane,proc.pid)
                    left[g]-=1
                if not p.clients and not pick(left,True,p.expert) and (p.qwen<0 or not pick(left,False,p.expert)):
                    g=pick(left)
                    if p.qwen>=0 and g and p.expert!=GROUPS[g][0]:
                        p.switch(g)
                    elif not g or p.qwen<0:
                        shutdown([p])
                        pairs.remove(p)
            save(OUT/'status.json',dict(utc=utc(),pid=os.getpid(),phase='running' if any(p.clients for p in pairs) else 'loading' if pairs else 'waiting_for_gpus',total=1500,scored=sum(map(len,scores.values())),
                groups={g:dict(scored=len(scores[g]),total=len(ids[g]),clients=live[g],blocked=sorted(blocked[g])) for g in ids},
                residents={p.tag:p.status() for p in pairs}))
            time.sleep(POLL)
    finally:
        shutdown(pairs)
        log('services released')
    snapshot()
    if STOP or (OUT/'stop').exists():return
    if any(blocked.values()):
        save(OUT/'needs_review.json',{g:sorted(v) for g,v in blocked.items()})
        return
    verify(all(set(ids[g])==set(scores[g]) for g in ids),'coverage')
    summary={}
    for g in ids:
        if native(g):continue
        ref=read(HERE/'asena_native_open100.json')['episodes'] if g=='asena_open100' else scores[g.replace('_','_native_',1)]
        summary[g]={}
        for name,rows in [('native',ref),('ours',scores[g])]:
            summary[g][name]=dict(n=len(ids[g]),success=sum(rows[i]['success'] for i in ids[g]),spl=sum(rows[i]['spl'] for i in ids[g])/len(ids[g]))
    save(OUT/'summary.json',summary)
    save(backup/'summary.json',summary)
    save(OUT/'status.json',dict(utc=utc(),phase='complete',scored=1500,total=1500,summary=summary))
    (OUT/'done').touch()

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
        pool=Pool(OUT,secret=routes.credentials(),cap=CAP)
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
