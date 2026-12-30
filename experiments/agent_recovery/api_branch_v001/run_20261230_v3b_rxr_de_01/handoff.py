"""Transfer project GPU lock descriptors directly to the next resident process."""
from collections import deque
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import subprocess
import time

from prepare import GROUPS, PREV, PREVIOUS, read
from core.paths import model_environment, model_python, model_root
from scripts import run_v3b_transfer as transfer
from scripts.evo_workers import utc

NAV = {'streamvln': 33000, 'asenavln': 28000}
MDW = 42500
LAUNCH = transfer.launch


def lock_path(card):
    return Path(f'/tmp/vln_2026_gpu_{card}.lock')


def take(pair):
    locks = []
    try:
        for card in pair:
            handle = lock_path(card).open('a')
            locks.append(handle)
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return locks
    except BlockingIOError:
        for handle in locks:
            handle.close()
        return []


class Transfer:
    def __init__(self):
        self.recent = {}
        self.held = {}
        self.samples = deque(maxlen=3)

    def observe(self, state):
        # Remember only the actual, project-owned pairs. Never signal the old worker.
        tags = {t:g for g,v in state['groups'].items() for t in v['active']}
        tags.update(read(PREV/'concurrency.json')['residents'])
        for tag, group in tags.items():
            try:
                rec = read(PREV/group/'workers'/tag/'resident.json')
                proc = Path('/proc',str(rec['pid']))
                args = (proc/'cmdline').read_bytes().decode().split('\0')
                pair = (rec['gpu'],rec['qwen_gpu'])
                if (str(PREVIOUS/'runner.py') in args and tag in args and '--lane' not in args
                        and set(map(lock_path,pair)) <= {f.resolve() for f in (proc/'fd').iterdir()}):
                    self.recent[pair] = time.monotonic()
            except (OSError, KeyError, ValueError):
                continue

    def collect(self):
        # Called only once every predecessor score exists. No reservation during inference.
        now = time.monotonic()
        for pair, seen in sorted(self.recent.items(),key=lambda p:-p[1]):
            if now-seen>90 or pair in self.held or any(set(pair)&set(p) for p in self.held):
                continue
            locks=take(pair)
            if locks:
                self.held[pair]=locks
                print(utc(),'retained project locks',pair,flush=True)

    def drop(self,pair):
        for handle in self.held.pop(pair,()):
            handle.close()

    def close(self):
        for pair in list(self.held):
            self.drop(pair)

    def choose(self,able,busy,used):
        # Same role-specific admission checks as the 500-run supplementary controller.
        try:
            cards=transfer.shared.idle_cards()
        except (OSError,subprocess.SubprocessError):
            self.samples.clear()
            return
        self.samples.append(cards)
        if len(self.samples)<3:
            return
        free={i:min(x[i][1] for x in self.samples) for i in cards
              if i not in used and all(i in x and x[i][0]==cards[i][0] for x in self.samples)}
        groups=sorted(able,key=lambda g:(not busy[g],able[g]/(1+busy[g])),reverse=True)
        for n,q in list(self.held):
            if n not in free or q not in free or free[q]<MDW or not any(free[n]>=NAV[GROUPS[g][0]] for g in groups):
                self.drop((n,q))
                continue
            g=next(g for g in groups if free[n]>=NAV[GROUPS[g][0]])
            return g,n,q,cards[n][0]
        for g in groups:
            for q in sorted(free,key=free.get,reverse=True):
                if free[q]<MDW:
                    break
                for n in sorted(free,key=free.get,reverse=True):
                    if n!=q and free[n]>=NAV[GROUPS[g][0]]:
                        return g,n,q,cards[n][0]

    def launch(self,args,dest,group,nav,qwen,uuid):
        pair=(nav,qwen)
        if pair not in self.held:
            return LAUNCH(args,dest,group,nav,qwen,uuid)
        # As in transfer.launch, with the retiring pair's project locks kept open across exec.
        expert=GROUPS[group][0]
        tag=f'{nav}-{qwen}-{time.time_ns()}'
        work=dest/group/'workers'/tag
        work.mkdir()
        env=model_environment(expert,nav)
        fds=tuple(h.fileno() for h in self.held[pair])
        env.update(CUDA_VISIBLE_DEVICES=uuid,V3B_GPU_FDS=','.join(map(str,fds)))
        if expert=='asenavln':
            env['TRITON_CACHE_DIR']=str(Path(env['XDG_CACHE_HOME'])/'triton')
        cmd=[str(model_python(expert)),'-Bu',str(transfer.SCRIPT),'--root',str(args.root),
             '--group',group,'--worker',tag,'--gpu',str(nav),'--qwen-gpu',str(qwen)]
        with (work/'worker.log').open('xb') as log:
            p=subprocess.Popen(cmd,cwd=model_root(expert),env=env,stdin=subprocess.PIPE,
                               stdout=log,stderr=subprocess.STDOUT,text=True,pass_fds=fds)
        self.drop(pair)
        p.stdin.write(group+'\n')
        p.stdin.close()
        print(utc(),'launch with inherited locks',group,tag,p.pid,flush=True)
        return tag,(p,group,nav,qwen)


def accept(args):
    info=os.environ.pop('V3B_GPU_FDS',None)
    if not info:
        return
    from core.evo_recovery import service
    from scripts.v3b_pool import workers
    from scripts.evaluate import check_gpu
    if args.lane:
        raise RuntimeError('Unexpected simulator lock')
    held=dict(zip((args.gpu,args.qwen_gpu),map(int,info.split(','))))
    if len(held)!=2:
        raise RuntimeError('Expected one pair')
    for card,fd in held.items():
        os.set_inheritable(fd,False)
        if not os.path.samestat(os.fstat(fd),lock_path(card).stat()):
            raise RuntimeError('Unexpected GPU lock')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)

    @contextmanager
    def inherited(card, minimum):
        if card not in held:
            raise RuntimeError('Unregistered GPU')
        check_gpu(card,minimum)
        yield

    # Only in this resident. OS closes both descriptors even on an abnormal exit.
    workers.reserve=service.reserve=inherited
