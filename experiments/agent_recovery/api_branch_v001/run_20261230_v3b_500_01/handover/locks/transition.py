"""Keep project locks on a retiring pair until the queued controller takes over."""
from pathlib import Path
import fcntl,json,sys,time,os
def status(path):return json.loads(path.read_bytes())
root=Path(sys.argv[1])
owner=int(sys.argv[2])
cards=list(map(int,sys.argv[3:]))
p=Path('/proc',str(owner))
args=(p/'cmdline').read_bytes().decode().split('\0')
assert 'run_20261230_v3b_opennav_memory_01/runner.py' in ' '.join(args) and args[args.index('--group')+1]=='neither'
paths=[Path('/tmp/vln_2026_gpu_%s.lock'%i) for i in cards]
assert set(paths)<=set(f.resolve() for f in (p/'fd').iterdir() if f.is_symlink())
locks=[x.open('a') for x in paths]
def need():
    ctl=status(root/'controller.json')
    return (ctl['phase']=='waiting' and Path('/proc',str(ctl['pid'])).exists() and
        not (root/'stop').exists() and not (root.parent/'halt.json').exists())
def log(msg): print(time.strftime('%FT%TZ',time.gmtime()),cards,msg,flush=True)
log('queued for project handover')
for handle in locks:
    while need():
        try:
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
            log('project lock '+handle.name)
            break
        except BlockingIOError:
            time.sleep(.1)
    else:
        sys.exit(0)
while need():time.sleep(.1)
log('end handover reservation')
