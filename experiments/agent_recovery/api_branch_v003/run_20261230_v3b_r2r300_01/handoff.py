"""Keep the old services live at the last claim until the next GPU consumers are ready."""
import csv,os,sys,time,subprocess
from pathlib import Path
from prepare import ROOT, HERE, OUT, PREV, OLD, CTL, read, save, utc
from core.paths import model_environment, model_root, model_python

BEFORE=('stream_rxr300','asena_rxr300')
def ids(g):
    return (OLD/g/'episodes.txt').read_text().split()
def live(pid):
    return Path('/proc',str(pid)).exists()
def cmd(pid):
    p=Path('/proc',str(pid))
    assert p.stat().st_uid==os.getuid()
    return (p/'cmdline').read_bytes().decode().split(chr(0))
def value(pid,key):
    raw=next(s for s in Path('/proc',str(pid),'environ').read_bytes().split(b'\0') if s.startswith((key+'=').encode()))
    return raw.split(b'=',1)[1].decode()
def members(state,g):
    for tag,parent in state['groups'][g]['active'].items():
        proc=Path('/proc',str(parent))
        if not proc.exists():continue
        args=cmd(parent)
        assert g in args and tag in args and '--lane' not in args and str(OLD/'handover/pipeline.py') in args
        assert int((proc/'stat').read_text().split()[3])==state['pid']
        rec=PREV/g/'workers'/tag/'resident.json'
        if not rec.exists():continue
        r=read(rec)
        assert r.get('driver_pid',r['pid'])==parent and live(r['pid'])
        for pid in (proc/'task'/str(parent)/'children').read_text().split():
            try:
                words=cmd(pid)
                if '--lane' not in words:continue
                assert tag in words and g in words and str(OLD/'handover/pipeline.py') in words
                lane=words[words.index('--lane')+1]
                assert lane.startswith(tag+'.')
                yield dict(tag=tag,pid=int(pid),lane=lane,expert=r['expert'],gpu=r['gpu'],q=r['qwen_gpu'],
                           waiting=Path('/proc',pid,'wchan').read_text().strip()=='wait_for_partner')
            except (FileNotFoundError,ProcessLookupError):continue

def check_origin():
    s=read(PREV/'status.json')
    assert s['total']==600 and set(s['groups'])==set(BEFORE)
    assert str(OLD/'handover/pipeline.py') in cmd(s['pid']) and '--worker' not in cmd(s['pid'])
    assert read(PREV/'handover/controller.json')['pid']==s['pid']
    return s

def tail_command(g,v,mode):
    directory=Path(value(v['pid'],'V3B_POOL_RUNTIME'))
    assert directory.parent==Path('/tmp') and directory.stat().st_uid==os.getuid() and not directory.stat().st_mode&0o077
    env=model_environment(v['expert'],v['gpu'])
    env.update(V3B_POOL_RUNTIME=str(directory),CUDA_VISIBLE_DEVICES=value(v['pid'],'CUDA_VISIBLE_DEVICES'))
    if v['expert']=='asenavln':env['TRITON_CACHE_DIR']=str(Path(env['XDG_CACHE_HOME'])/'triton')
    args=[str(model_python(v['expert'])),'-Bu',str(HERE/'tail.py'),g,v['tag'],v['lane'],str(v['q']),mode]
    return args,dict(cwd=model_root(v['expert']),env=env,stdin=subprocess.DEVNULL)

def check():
    state=check_origin()
    cards=set()
    for g in BEFORE:
        rows=list(members(state,g))
        assert len(set(r['tag'] for r in rows))==2 and len(set(ids(g)))==300
        for v in rows:cards.update([v['gpu'],v['q']])
        args,kw=tail_command(g,rows[0],'check')
        subprocess.run(args,**kw,check=True)
        print(utc(),'existing cohort',g,state['groups'][g]['scored'],'live clients',len(rows),flush=True)
    assert cards==set(range(8))

def gate(g):
    return CTL/(g+'.fifo'),PREV/g/'episodes'/ids(g)[-1]/'worker.lock'

def install():
    state=check_origin()
    for g in BEFORE:
        fifo,lock=gate(g)
        if (CTL/(g+'.parked')).exists():continue
        if not fifo.exists():os.mkfifo(fifo,0o600)
        assert fifo.is_fifo()
        lock.parent.mkdir(exist_ok=True)
        if not lock.exists():os.link(fifo,lock)
        assert lock.is_fifo() and lock.samefile(fifo)
    save(CTL/'guard.json',dict(utc=utc(),owner=state['pid'],last={g:ids(g)[-1] for g in BEFORE}))

def release():
    # Only our own pipe. Existing writers wake up on the old inode. No running
    # or newly claimed episode is unlocked, signalled, or taken from a worker.
    for g in BEFORE:
        fifo,lock=gate(g)
        if not fifo.is_fifo():continue
        if lock.is_fifo() and lock.samefile(fifo):
            temp=CTL/(g+'.unlock')
            temp.touch();temp.replace(lock)
        fd=os.open(fifo,os.O_NONBLOCK|os.O_RDONLY)
        time.sleep(.3);os.close(fd)
    save(CTL/'returned.json',dict(utc=utc()))

def ready(s):
    if s['scored']!=600:return False
    for g in BEFORE:
        rows=list(csv.DictReader((OLD/g/'paired.csv').open()))
        if len(rows)!=300 or {(r['episode'],r['seed']) for r in rows}!={(i,'100') for i in ids(g)}:return False
        if read(OLD/g/'summary.json')['in_progress']:return False
        if any(not (PREV/g/'episodes'/i/'scored.json').exists() for i in ids(g)):return False
    c=read(PREV/'concurrency.json')
    return not any(c[k] for k in ('active','queued','leases','active_stages'))

def poll(s,g,tails):
    info=s['groups'][g]
    clients=list(members(s,g))
    state=dict(scored=info['scored'],active=len(clients),parked=sum(v['waiting'] for v in clients),
               errors=info['worker_errors'],exhausted=info['exhausted'])
    if g in tails:
        p=tails[g]
        if p.poll() is None:return dict(state,tail_pid=p.pid)
        print(utc(),'tail exit',g,p.returncode,flush=True)
        del tails[g]
    if not clients or not all(v['waiting'] for v in clients):return state
    fifo,lock=gate(g)
    c=read(PREV/'concurrency.json')
    if any(v['tag'] in c['leases'] or v['lane'] in c['active_stages'] for v in clients):return state
    if lock.is_fifo() and lock.samefile(fifo):
        # All original simulations are asleep in open(), before acquiring this ID.
        # Leave the writers parked on their old inode. The spare driver sees a normal lock.
        save(CTL/(g+'.parked'),dict(utc=utc(),clients=clients))
        temp=CTL/(g+'.regular')
        temp.touch();temp.replace(lock)
    missing=[i for i in ids(g) if not (PREV/g/'episodes'/i/'scored.json').exists()]
    if not missing:return state
    if set(missing)<=set(info['exhausted']):return dict(state,blocked=missing)
    v=clients[0]
    args,kw=tail_command(g,v,'run')
    with (CTL/(g+'.log')).open('ab') as log:
        tails[g]=subprocess.Popen(args,stdout=log,stderr=log,**kw)
    print(utc(),'retry unscored on idle lane',g,missing,tails[g].pid,flush=True)
    return dict(state,tail_pid=tails[g].pid)
