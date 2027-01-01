"""Own a GPU pair across cohorts. Only an explicit expert change replaces the policy process."""
from contextlib import contextmanager
import os
from pathlib import Path
import signal
import subprocess
import sys
from threading import Event, Thread
import time
from types import SimpleNamespace

from prepare import CAP, GROUPS, OUT, read, save, utc
from core.evo_recovery.experts import Experts
from core.evo_recovery.mdw_reader import resident_mdw
from core.evo_recovery.service import reserve
from core.paths import model_environment, model_python, model_root
from scripts import v3b_api_pool
from scripts.run_branch_recovery import configuration
from scripts.v3b_pool import broker, workers
from scripts.v3b_pool.sessions import Resident
import routes, isolation, transport
from prepare import native
from core.evo_recovery.runtime import Episode

class Control(Episode):
    thumbnails=False
    def run(self):
        self.version='native_episode_rng'
        return super().run()

class NoAgent:
    def __init__(self,*args): pass
    def abort(self): pass



def work(tag):
    return OUT/'services'/tag


def protocol(group):
    p = read(OUT/group/'launch.json')['protocol']
    if ((p['expert'], p['benchmark'], len(p['ids'])) != GROUPS[group]
            or p['mode'] != ('native' if native(group) else 'recovery')
            or (p['budget'], p['seed'], p['max_interventions']) != (500, 100, 0 if native(group) else 3)):
        raise ValueError('Unexpected V3-B cohort')
    return p


def client(group, tag, nav, q, lane, directory):
    p = protocol(group)
    ready = read(work(tag)/'ready.json')
    if ((ready['expert'], ready['gpu'], ready['qwen_gpu']) != (p['expert'], nav, q)
            or lane.rsplit('.', 1)[0] != tag):
        raise ValueError('Wrong resident for client')
    v3b_api_pool.configure(CAP)
    transport.install()
    isolation.install()
    if native(group):
        workers.PooledAgent, workers.PooledEpisode = NoAgent, Control
    else:
        assert q>=0
        workers.PooledAgent = routes.Agent
    args = SimpleNamespace(group=group, worker=tag, lane=lane, qwen_gpu=q)
    cfg = SimpleNamespace(mode='native' if native(group) else 'online', **{k:p[k] for k in (
        'expert', 'benchmark', 'ids', 'seed', 'budget', 'max_interventions')})
    root = OUT/group
    (root/'workers'/tag/lane).mkdir(exist_ok=True, parents=True)
    return workers.drive(args, root, cfg, p['navigation_prompts'], broker.connect(directory, 'broker'), directory)


def idle(index):
    # On this host NVML may hide processes in other namespaces while still
    # reporting their allocations. Never infer exclusivity from the PID list alone.
    output = subprocess.check_output(['nvidia-smi', '-i', str(index),
        '--query-gpu=uuid,memory.used', '--format=csv,noheader,nounits'], text=True, timeout=20)
    uuid, used = output.strip().split(',')
    if int(used) > 512:
        raise BlockingIOError(f'GPU {index} is already allocated ({used.strip()} MiB used)')
    return uuid.strip()


@contextmanager
def watch(parent, retiring):
    # This also covers a parent exiting while the weights are still loading.
    done = Event()
    def watch_parent():
        while not done.wait(1):
            if os.getppid() != parent or (OUT/'stop').exists() or retiring():
                os.kill(os.getpid(), signal.SIGTERM)
                return
    def finish(*_):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, finish)
    Thread(target=watch_parent, daemon=True).start()
    try:
        yield
    finally:
        done.set()


def policy(group, tag, nav, q, parent, directory):
    p = protocol(group)
    expert = p['expert']
    with watch(parent, lambda: (work(tag)/'retire').exists()):
        factory = Experts(expert, p['seed'])
        model = factory.policy.model
        if expert == 'asenavln':
            model = model.model
        if model.training or {str(x.device) for x in model.parameters()} != {'cuda:0'}:
            raise RuntimeError('Expected an entirely GPU-resident frozen navigation model')
        host = Resident(factory, None)
        # The MDW reader remains in the parent when an expert changes Python environments.
        host.review = broker.connect(directory, 'mdw-'+str(parent)).review
        with broker.publish(directory, tag, host):
            save(work(tag)/'policy.json', dict(utc=utc(), nav_pid=os.getpid(), expert=expert,
                 parameters=sum(x.numel() for x in model.parameters()), devices=['cuda:0']))
            while True:
                time.sleep(2)


@contextmanager
def launch_policy(group, tag, nav, q, uuid):
    expert = GROUPS[group][0]
    env = model_environment(expert, nav)
    env['CUDA_VISIBLE_DEVICES'] = uuid
    if expert == 'asenavln':
        env['TRITON_CACHE_DIR'] = str(Path(env['XDG_CACHE_HOME'])/'triton')
    command = [str(model_python(expert)), '-Bu', str(Path(__file__).resolve()), 'policy',
               group, tag, str(nav), str(q), str(os.getpid())]
    with (work(tag)/'policy.log').open('xb') as log:
        proc = subprocess.Popen(command, env=env, cwd=model_root(expert),
                                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        try:
            yield proc
        finally:
            (work(tag)/'ready.json').unlink(missing_ok=True)
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def resident(group, tag, nav, q, parent, directory):
    _, systems, _ = configuration()
    initial = work(tag)
    with watch(parent, lambda: (work(tag)/'retire').exists()), \
            reserve(nav, 28000 if GROUPS[group][0] == 'streamvln' else 18000):
        uuid, q_uuid = idle(nav), idle(q)
        # resident_mdw reserves the second card and shuts down the GGUF
        # reader and its llama-server before releasing that card.
        with resident_mdw(q, initial, systems) as mdw, \
                broker.publish(directory, 'mdw-'+str(os.getpid()), Resident(SimpleNamespace(), mdw)):
            server = read(initial/'mdw/server.json')['pid']
            while True:
                if idle(nav) != uuid:
                    raise RuntimeError('Navigation device changed')
                folder = work(tag)
                with launch_policy(group, tag, nav, q, uuid) as proc:
                    published = False
                    while True:
                        if proc.poll() is not None or mdw.proc.poll() is not None:
                            raise RuntimeError(f'Lost resident {tag}, see {folder}/policy.log and {initial}/mdw')
                        if not published and (folder/'policy.json').is_file():
                            info = read(folder/'policy.json')
                            if info['nav_pid'] != proc.pid:
                                raise RuntimeError('Stale policy marker')
                            broker.connect(directory, tag)
                            info.update(utc=utc(), pid=os.getpid(), reader=mdw.proc.pid, server=server,
                                        gpu=nav, qwen_gpu=q, uuid=uuid, qwen_uuid=q_uuid, tag=tag)
                            save(folder/'ready.json', info)
                            published = True
                        if published and (folder/'switch.json').is_file():
                            # Dispatcher drained the old leases and retired the old tag.
                            switch = read(folder/'switch.json')
                            group, tag = switch['group'], switch['tag']
                            work(tag).mkdir(exist_ok=True)
                            break
                        time.sleep(1)


def main():
    role, group, tag, nav, q, arg = sys.argv[1:]
    nav, q = int(nav), int(q)
    if nav == q or int(tag.split('-')[0]) != nav:
        raise ValueError('Expected different navigation and supervision GPUs and a matching tag')
    directory = Path(os.environ['V3B_POOL_RUNTIME'])
    if role == 'client':
        with watch(os.getppid(), lambda: (work(tag)/'retire').exists()):
            return client(group, tag, nav, q, arg, directory)
    if role == 'policy':
        return policy(group, tag, nav, q, int(arg), directory)
    if role=='resident' and q<0:
        assert native(group)
        with watch(int(arg),lambda:(work(tag)/'retire').exists()), reserve(nav,28000):
            uuid=idle(nav)
            expert=GROUPS[group][0]
            factory=Experts(expert,100)
            model=factory.policy.model
            if expert=='asenavln':model=model.model
            assert not model.training and {str(x.device) for x in model.parameters()}=={'cuda:0'}
            with broker.publish(directory,tag,Resident(factory,None)):
                save(work(tag)/'ready.json',dict(pid=os.getpid(),expert=expert,gpu=nav,qwen_gpu=q,uuid=uuid,tag=tag))
                while True: time.sleep(2)
    if role != 'resident':
        raise ValueError(role)
    try:
        return resident(group, tag, nav, q, int(arg), directory)
    except BlockingIOError as exc:
        print('GPU reservation unavailable:', exc, flush=True)
        return 75
    except RuntimeError as exc:
        if str(exc).startswith(('GPU '+str(nav)+' ', 'GPU '+str(q)+' ')):
            print('GPU reservation unavailable:', exc, flush=True)
            return 75
        raise


if __name__ == '__main__':
    sys.exit(main())
