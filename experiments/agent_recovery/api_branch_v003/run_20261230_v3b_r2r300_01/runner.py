"""Execute matched native and V3-B R2R episodes after the last official D/E score."""
import csv,fcntl,os,signal,subprocess,sys,tempfile,time,traceback
from collections import Counter
from pathlib import Path

from prepare import HERE,ROOT,OUT,PREV,CTL,GROUPS,CAP,read,save,utc,signature,prepare
from core.paths import model_environment, model_root, model_python
from scripts import run_parallel_branch as shared, v3b_api_pool
from scripts.v3b_pool import broker
import handoff,routes

# Cross the policy assignments at handover so the incoming weights fit next
# to the outgoing ones. The supervision GPUs also render the new simulations.
PAIRS=[('stream_r2r300',0,2),('asena_r2r300',4,7),('stream_r2r300',5,3),('asena_r2r300',6,1)]
def log(*args):print(utc(),*args,flush=True)
def stop(*args):raise SystemExit(0)
def gpu_table():
    raw=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free','--format=csv,noheader,nounits'],text=True,timeout=20)
    return {int(i):(u.strip(),int(m)) for i,u,m in (r.split(',') for r in raw.splitlines())}
def occupied():
    raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader,nounits'],text=True,timeout=20)
    return [(u.strip(),int(p)) for u,p in (r.split(',') for r in raw.splitlines()) if p.strip().isdigit()]
def spawn(role,g,tag,nav,q,extra,work,device,temp):
    expert=GROUPS[g][0]
    env=model_environment(expert,nav)
    env.update(CUDA_VISIBLE_DEVICES=device,V3B_POOL_RUNTIME=str(temp))
    if expert=='asenavln':env['TRITON_CACHE_DIR']=str(Path(env['XDG_CACHE_HOME'])/'triton')
    args=[str(model_python(expert)),'-Bu',str(HERE/'service.py'),role,g,tag,str(nav),str(q),*extra]
    work.mkdir(exist_ok=True,parents=True)
    with (work/(role+'-'+str(time.time_ns())+'.log')).open('ab') as f:
        return subprocess.Popen(args,env=env,cwd=model_root(expert),stdout=f,stderr=f,stdin=subprocess.DEVNULL)

class Pair:
    def __init__(self,g,n,q,pool,temp):
        self.g,self.n,self.q,self.pool,self.temp=g,n,q,pool,temp
        self.tag=f'{n}-{q}-{time.time_ns()}'
        self.work=OUT/g/'workers'/self.tag
        self.proc=None
        self.lanes=pool.join(self.tag,g)
        self.clients={}
        self.retry={}
        self.donor=None
        self.after=0
        self.online=False
    def collect(self):
        for lane,(p,mode) in list(self.clients.items()):
            code=p.poll()
            if code is None:continue
            with self.pool.cv:
                self.pool._forget(lane)
                self.pool.cv.notify_all()
            del self.clients[lane]
            self.retry[lane]=time.time()+(20 if code else 5)
            log('client exit',self.g,mode,lane,code)
        if self.proc and self.proc.poll() is not None:
            log('resident exit',self.tag,self.proc.returncode)
            self.proc=None;self.online=False;self.after=time.time()+20
    def launch(self,devices,allowed):
        if self.proc or self.after>time.time():return
        g,n,q=self.g,self.n,self.q
        if self.donor:
            if not self.donor.proc or self.donor.proc.poll() is not None:
                self.donor=None
            elif not (self.donor.work/'mdw_ready.json').exists():return
            else:
                allowed.add(self.donor.proc.pid)
                reader=read(self.donor.work/'mdw_ready.json')['reader']
                if handoff.live(reader):
                    allowed.update(map(int,Path('/proc',str(reader),'task',str(reader),'children').read_text().split()))
        if any(u in {devices[n][0],devices[q][0]} and p not in allowed for u,p in occupied()):
            self.after=time.time()+20;log('waiting for foreign GPU workload',n,q);return
        if devices[n][1]<(21000 if g.startswith('stream') else 12500):
            self.after=time.time()+20;log('waiting for VRAM',n,devices[n][1]);return
        for name in ('resident.json','mdw_ready.json','locks.json'):
            (self.work/name).unlink(missing_ok=True)
        extra=[str(os.getpid())]+([self.donor.tag] if self.donor else [])
        self.proc=spawn('resident',g,self.tag,n,q,extra,self.work,devices[n][0],self.temp)
        log('loading',g,self.tag,self.proc.pid)
    def refresh(self):
        if not self.proc or not (self.work/'resident.json').exists():return
        if not self.online:
            if read(self.work/'resident.json')['pid']!=self.proc.pid:return
            broker.connect(self.temp,self.tag)
            log('resident online',self.g,self.tag,self.proc.pid)
            self.online=True
            if self.donor:(self.donor.work/'mdw_only').touch()
    def slot(self,mode,devices,needed):
        if not self.online:return
        if mode=='recovery' and not (self.work/'mdw_ready.json').exists():return
        out=(OUT/'native' if mode=='native' else OUT)/self.g
        if (out/'halt.json').exists() or (out.parent/'halt.json').exists():return
        if any(m!=mode for _,m in self.clients.values()):return
        for lane in self.lanes[:1 if mode=='native' else len(self.lanes)]:
            if needed<=0:return
            if lane in self.clients or self.retry.get(lane,0)>time.time():continue
            work=out/'workers'/self.tag/lane
            p=spawn('client',self.g,self.tag,self.n,self.q,[lane,mode],work,devices[self.q][0],self.temp)
            self.clients[lane]=(p,mode)
            log('claiming',mode,self.g,lane,p.pid)
            needed-=1
    def close(self):
        for p,_ in self.clients.values():
            if p.poll() is None:p.terminate()
        if self.proc and self.proc.poll() is None:(self.work/'retire').touch()
    def state(self):
        return dict(pid=self.proc.pid if self.proc else None,nav=self.n,qwen=self.q,online=self.online,
                    mdw=(self.work/'mdw_ready.json').is_file(),clients={k:v[0].pid for k,v in self.clients.items()})

class Scores:
    def __init__(self,ids):
        self.ids=ids
        self.refs={g:{} for g in GROUPS}
        self.seen=set()
        with (HERE/'cohort.csv').open() as f:self.rows={r['episode']:r for r in csv.DictReader(f)}
    def native(self,g):
        dest=OUT/'native'/g/'episodes'
        index=self.refs[g]
        old=len(index)
        failures={}
        for d in dest.iterdir():
            i=d.name
            if i in index:continue
            if not (d/'scored.json').exists():
                if i in self.rows:
                    failures[i]=len(list(d.glob('attempt-*/failure.json')))
                continue
            r=read(d/'scored.json')['result']
            meta=self.rows[i]
            assert (r['expert'],r['mode'],r['seed'],r['episode_id'],r['scene'],signature(r['instruction']))==(
                GROUPS[g][0],'native',100,i,meta['scene'],meta['instruction'])
            assert r['takeovers']==0 and not r['decisions'] and 0<=r['spl']<=1 and r['success'] in (0,1)
            index[i]=dict(subset='R2R',scene=r['scene'],instruction=meta['instruction'],success=r['success'],spl=r['spl'])
        if old!=len(index):
            save(HERE/g/'native.json',dict(expert=GROUPS[g][0],benchmark='r2r',seed=100,budget=500,
                 source='same-run native',episodes={i:index[i] for i in self.ids if i in index}))
        return len(index),failures
    def rendered(self,g):
        for ep in (OUT/'native'/g/'episodes').iterdir():
            for start in ep.glob('attempt-*/start.json'):
                if (start.parent/'rgb/0000.png').is_file():
                    self.seen.add(read(start)['worker'])
        return self.seen
    def summary(self,g,pairs):
        n,failures=self.native(g)
        shared.BASE=HERE/g/'native.json'
        row=shared.report(HERE/g,OUT/g,self.ids)
        done=row['scored']
        total=len(self.ids)
        mode='native' if n<total else 'recovery'
        base=OUT/'native' if mode=='native' else OUT
        if mode=='recovery':
            failures=Counter(f['episode'] for f in row['technical_interruptions'])
        # Only finished failures consume the retry allowance here. The sixth
        # attempt may still be running and must be allowed to produce a score.
        exhausted=sorted(i for i,count in failures.items() if count>=shared.EPISODE_ATTEMPTS
                         and not (base/g/'episodes'/i/'scored.json').exists())
        left=total-(n if mode=='native' else done)-len(exhausted)
        stage=mode if left else ('interrupted' if exhausted else 'complete')
        return dict(phase=stage,mode=mode,remaining=left,exhausted=exhausted,
                    scored=done,native=n,total=total,active={p.tag:p.proc.pid for p in pairs if p.g==g and p.proc},
                    in_progress=len(row['in_progress']),interruptions=len(row['technical_interruptions']),
                    baseline=row['baseline'],recovery=row['recovery'])

def allow_prior():
    pids=set()
    if not (CTL/'returned.json').exists():
        s=read(PREV/'status.json')
        for g in handoff.BEFORE:
            for tag in s['groups'][g]['active']:
                r=read(PREV/g/'workers'/tag/'resident.json')
                pids.add(r['pid'])
                pids.update(x['pid'] for x in handoff.members(s,g))
        # Qwen processes are direct descendants of our resident server.
        for _ in range(2):
            for p in list(pids):
                try:pids.update(map(int,Path('/proc',str(p),'task',str(p),'children').read_text().split()))
                except FileNotFoundError:pass
    return pids

def retire(pairs):
    for p in pairs:p.close()
    for pair in pairs:
        procs=[p for p,_ in pair.clients.values()]+([pair.proc] if pair.proc else [])
        for proc in procs:
            try:proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=45)

def dispatch(ids,temp,pool):
    scores=Scores(ids)
    pairs=[Pair(g,n,q,pool,temp) for g,n,q in PAIRS]
    donors=[]
    last=None
    ledger=None
    last_devices=0
    try:
        while not (OUT/'stop').exists():
            for p in pairs:
                p.collect()
                p.refresh()
            status={g:scores.summary(g,pairs) for g in GROUPS}
            n=sum(s['scored'] for s in status.values())
            total_native=sum(s['native'] for s in status.values())
            phase='complete' if n==600 else ('running' if any(s['native']==300 for s in status.values()) else 'native')
            if n<600 and not any(s['remaining'] for s in status.values()):
                phase='interrupted'
            state=dict(utc=utc(),pid=os.getpid(),phase=phase,total=600,scored=n,native_scored=total_native,
                       groups=status,services={p.tag:p.state() for p in pairs},max_recovery=CAP)
            if phase=='interrupted':state['reason']='attempts_exhausted'
            save(OUT/'status.json',state)
            for g,s in status.items():save(OUT/g/'status.json',dict(utc=utc(),**s))
            if last!=(total_native,n):
                last=(total_native,n);log('official scores: native, recovery',last)
            if phase in ('complete','interrupted'):return
            if not ledger or ledger.poll() is not None:
                with (OUT/'efficiency.log').open('ab') as f:
                    ledger=subprocess.Popen([sys.executable,'-Bu',str(HERE/'efficiency/ledger.py'),'--watch',str(os.getpid())],
                       stdin=subprocess.DEVNULL,stdout=f,stderr=f,cwd=ROOT)
            if time.time()-last_devices>20:
                cards=gpu_table();last_devices=time.time()
            if not (CTL/'returned.json').exists():
                for g in GROUPS:scores.rendered(g)
                if all(p.online and p.tag in scores.seen for p in pairs):
                    assert handoff.ready(read(PREV/'status.json'))
                    save(CTL/'receivers.json',dict(utc=utc(),services={p.tag:p.state() for p in pairs}))
                    handoff.release()
                    log('all R2R policies and renderers active, previous owners may now exit')
            # Move a whole finished pair to the remaining expert when there
            # are still unclaimed episodes. Never replace a live navigation leg.
            for k,p in enumerate(pairs):
                if status[p.g]['phase']!='complete' or p.clients:continue
                target=next(g for g in GROUPS if g!=p.g)
                if status[target]['remaining']<=sum(len(z.clients) for z in pairs if z.g==target):continue
                if p.tag in pool.leases or any(z.clients for z in pairs if z.g==p.g):continue
                pool.retire(p.tag)
                new=Pair(target,p.n,p.q,pool,temp)
                if p.proc and (p.work/'mdw_ready.json').exists():
                    new.donor=p
                else:p.close()
                pairs[k]=new;donors.append(p)
                log('rebalance',p.tag,new.tag,target)
            for p in pairs:
                if not status[p.g]['remaining']:continue
                if not p.proc:
                    allowed=allow_prior()|{v.pid for x in pairs for v,_ in x.clients.values()}
                    p.launch(cards,allowed)
            for g,s in status.items():
                if not s['remaining']:continue
                if not all(p.online for p in pairs if p.g==g):continue
                target=s['mode']
                base=OUT/'native' if target=='native' else OUT
                halt=base/g/'halt.json'
                if halt.exists() and read(halt).get('reason') in ('login','quota','model') and time.time()-halt.stat().st_mtime>180:
                    halt.replace(halt.with_name('retry-'+str(time.time_ns())+'.json'))
                left=s['remaining']
                matched=[p for p in pairs if p.g==g]
                for p in matched:
                    needed=left-sum(len(x.clients) for x in matched)
                    if needed>0:p.slot(target,cards,needed)
            time.sleep(6)
    finally:
        retire(pairs+donors)
        if ledger and ledger.poll() is None and (OUT/'status.json').exists() and read(OUT/'status.json')['phase'] in ('complete','interrupted'):
            ledger.wait(timeout=120)

def main():
    signal.signal(signal.SIGTERM,stop)
    os.umask(0o077)
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not handoff.ready(read(PREV/'status.json')):raise RuntimeError('RxR scores are incomplete')
        ids=prepare()
        v3b_api_pool.configure(CAP)
        pool=v3b_api_pool.ApiBroker(OUT,secret=routes.credentials(),cap=CAP)
        with tempfile.TemporaryDirectory(prefix='r2r-v3b-',dir='/tmp') as folder:
            d=Path(folder)
            (d/'key').write_bytes(os.urandom(32))
            with broker.publish(d,'broker',pool):dispatch(ids,d,pool)
    return 0
if __name__=='__main__':sys.exit(main())
