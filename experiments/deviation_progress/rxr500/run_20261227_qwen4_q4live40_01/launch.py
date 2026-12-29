"""One locked pair per expert. Use the live Q4 engine and asynchronous monitor unchanged."""
import fcntl,os,sys,signal,time,shutil,traceback
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.with_name('run_20261227_qwen4_live_01')))
expert=sys.argv[1]
assert expert in ('asena','streamvln')
period=int(os.environ.get('Q4_LIVE_PERIOD',10))
assert period in (5,10,15)
arm=f'fixed{period}'
os.environ.update(Q4_LIVE_PROFILE='q4live40' if period==10 else f'q4live{period}',Q4_LIVE_VARIANT='gguf',Q4_LIVE_EXPERT=expert)
import common as c
import watch as w
root=c.RUN_ROOT
c.OUT.mkdir(exist_ok=True,parents=True)
guard=(root/'watch.lock').open('a')
fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
def record(phase,**fields):
    c.write(root/'status.json',dict(phase=phase,utc=c.utc(),expert=expert,pid=os.getpid(),
        completed=w.counts('gguf'),target=20,**fields))
def stop(sig,frame):
    w.cancel.set()
    raise SystemExit(128+sig)
signal.signal(signal.SIGTERM,stop)
def run():
    assert len(c.tasks())==20 and list(c.CLOCKS)==[arm]
    if period!=10:
        prior='offline5' if period==5 else 'offline'
        assert c.load(root.parent.parent/prior/'status.json')['phase']=='complete'
    src=root/w.snapshot()
    info=c.load(src/'provenance.json')
    for p in [*here.iterdir(),c.INT_DIR/'intervals.py']:
        if p.suffix not in ('.py','.sh') and p.name!='panel40.json':continue
        k=str(p.relative_to(c.BASE))
        (src/k).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(p,src/k)
        info['files'][k]=c.digest(src/k)
    c.write(src/'provenance.json',info)
    attempts=0
    while w.counts('gguf')[arm]<20:
        if (root/'pause').exists() or (root.parent/'pause').exists():raise SystemExit('paused')
        group=w.allocate(['gguf'])
        if not group:
            record('waiting_for_gpus')
            w.delay(12)
            continue
        attempts+=1
        print(c.utc(),expert,'supervisor, navigation',group['gguf'][:2],flush=True)
        record('running',attempt=attempts,source=src.name)
        try:
            w.execute('gguf',group['gguf'],src.name,None)
        except Exception:
            traceback.print_exc()
            if attempts>=3:raise
            record('recovering',attempt=attempts,error=traceback.format_exc())
            w.delay(8)
    record('complete')
try:run()
except BaseException:
    record('interrupted',error=traceback.format_exc())
    raise
