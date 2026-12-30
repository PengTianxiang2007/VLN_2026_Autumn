"""Add native resident pairs to this live run, without replacing its broker or dispatcher."""
from collections import Counter, deque
import fcntl
import os
from pathlib import Path
import signal
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from prepare import OUT, ROOT, GROUPS, read
sys.path.insert(0, str(ROOT))
from scripts import run_v3b_transfer as transfer
from scripts.evo_workers import save, utc
from scripts.v3b_pool.broker import connect

CONTROL = OUT/'resources_1230_1233'
SCRIPT = HERE.parent/'runner.py'
OWNER = 1578823
SOURCE = 1578881
# The old dispatcher continues to choose pairs with >=46500 MiB on both cards.
# Qwen uses about 35000 MiB, up to three renderers use another ~3100 MiB.
QWEN_MIN = 42500
NAV_MIN = {'streamvln': 33000, 'asenavln': 28000}


def same_owner():
    p = Path('/proc', str(OWNER))
    try:
        argv = (p/'cmdline').read_bytes().decode().split('\0')
        return str(SCRIPT) in argv and '--worker' not in argv and str(HERE.parent) in argv
    except (FileNotFoundError, ProcessLookupError):
        return False


def runtime():
    p = Path('/proc', str(SOURCE))
    argv = (p/'cmdline').read_bytes().decode().split('\0')
    assert same_owner() and int((p/'stat').read_text().split()[3]) == OWNER
    assert str(SCRIPT) in argv and '--worker' in argv and '--lane' not in argv
    tag = argv[argv.index('--worker')+1]
    group = argv[argv.index('--group')+1]
    assert read(OUT/'status.json')['groups'][group]['active'][tag] == SOURCE
    directory = Path(next(e.split(b'=',1)[1].decode() for e in (p/'environ').read_bytes().split(b'\0')
                          if e.startswith(b'V3B_POOL_RUNTIME=')))
    assert directory.parent == Path('/tmp') and directory.name.startswith('v3b-')
    assert directory.stat().st_uid == os.getuid() and directory.stat().st_mode & 0o077 == 0
    assert (directory/tag).is_socket() and (directory/'broker').is_socket()
    return directory


def pick(history, used, group):
    if len(history) < history.maxlen:
        return
    cards = history[-1]
    free = {i:min(h[i][1] for h in history) for i in cards if i not in used
            and all(i in h and h[i][0] == cards[i][0] for h in history)}
    if sum(x >= 46500 for x in free.values()) >= 2:
        return
    # Give the main controller priority when two full cards may start together.
    if sum(i not in used and x[1] >= 46500 for i,x in cards.items()) >= 2:
        return
    qwen = max(free, key=free.get, default=None)
    if qwen is None or free.pop(qwen) < QWEN_MIN:
        return
    nav = max(free, key=free.get, default=None)
    if nav is None or free[nav] < NAV_MIN[GROUPS[group][0]]:
        return
    return nav, qwen, cards[nav][0]


def main():
    directory = runtime()
    os.environ['V3B_POOL_RUNTIME'] = str(directory)
    broker = connect(directory, 'broker')
    transfer.SCRIPT, transfer.GROUPS = SCRIPT, GROUPS
    args = SimpleNamespace(root=HERE.parent)
    children, failures, samples = {}, Counter(), deque(maxlen=3)
    control = CONTROL/'status.json'
    def status(phase, **fields):
        save(control, dict(utc=utc(), phase=phase, owner=OWNER, pid=os.getpid(),
             workers={k:dict(pid=p.pid, group=g, nav=n, qwen=q) for k,(p,g,n,q) in children.items()},
             errors=dict(failures), **fields))
    try:
        while same_owner() and (directory/'broker').is_socket():
            state = read(OUT/'status.json')
            if state['pid'] != OWNER or state['phase'] in ('complete','interrupted'):
                break
            for tag,(p,g,_,_) in list(children.items()):
                if p.poll() is not None:
                    print(utc(),'exit',g,tag,p.returncode,flush=True)
                    broker.retire(tag, crashed=True)
                    failures[g] += int(bool(p.returncode))
                    del children[tag]
            paused = any((d/'halt.json').exists() for d in [OUT]+[OUT/g for g in GROUPS])
            residents = read(OUT/'concurrency.json')['residents'].copy()
            residents.update({t:g for g,v in state['groups'].items() for t in v['active']})
            residents.update({t:x[1] for t,x in children.items()})
            used = {int(i) for t in residents for i in t.split('-')[:2]}
            groups = [g for g in reversed(GROUPS) if g not in residents.values()
                      and state['groups'][g]['phase']=='waiting_for_idle_pair'
                      and failures[g] < transfer.shared.MAX_STALLED_EXITS]
            cards = {}
            if groups and not paused and len(residents)<transfer.MAX_PAIRS:
                try:
                    cards = transfer.shared.idle_cards()
                except (OSError, transfer.subprocess.SubprocessError):
                    samples.clear()
                samples.append(cards)
                for group in groups:
                    choice = pick(samples,used,group)
                    if not choice:
                        continue
                    n,q,uuid = choice
                    print(utc(),'admit',group,n,q,[(s[n][1],s[q][1]) for s in samples],flush=True)
                    tag,item = transfer.launch(args,OUT,group,n,q,uuid)
                    children[tag] = item
                    samples.clear()
                    break
            else:
                samples.clear()
            status('draining' if paused else 'tracking', residents=residents,
                   candidates={i:f for i,(_,f) in cards.items() if i not in used})
            time.sleep(5)
    finally:
        for p,_,_,_ in children.values():
            if p.poll() is None:
                p.terminate()
        for tag,(p,_,_,_) in children.items():
            p.wait()
            if same_owner() and (directory/'broker').is_socket():
                broker.retire(tag, crashed=True)
        children.clear()
        status('stopped')


if __name__=='__main__':
    os.umask(0o077)
    signal.signal(signal.SIGTERM,transfer.terminate)
    signal.signal(signal.SIGINT,transfer.terminate)
    with (CONTROL/'attach.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        main()
