"""Admit an independent ASENA or MDW service on a genuinely free card."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
import xml.etree.ElementTree as ET

from common import LOCAL, OUT, WORK, read, save, utc
from core.evo_recovery import service as reservation
from core.paths import model_environment, model_python, model_root
from scripts.v3b_pool import broker
from scripts.v3b_pool.sessions import Resident
import service

SERVICES = WORK/'services'
MIN_FREE = {'nav':18000, 'mdw':36500}
GPU_LOAD_TIMEOUT = 1300


def devices():
    """Use NVML indices (not device minor numbers) and include graphics processes."""
    xml = subprocess.check_output(['nvidia-smi','-q','-x'],timeout=15)
    cards = {}
    for index, gpu in enumerate(ET.fromstring(xml).findall('gpu')):
        def number(key):
            value = (gpu.findtext(key) or '').split()
            return int(value[0]) if value and value[0].isdigit() else None
        pids = {}
        for p in gpu.findall('processes/process_info'):
            value = (p.findtext('used_memory') or '0').split()[0]
            pids[int(p.findtext('pid'))] = int(value) if value.isdigit() else 0
        cards[index] = dict(uuid=gpu.findtext('uuid'),used=number('fb_memory_usage/used'),
                            free=number('fb_memory_usage/free'),busy=number('utilization/gpu_util'),
                            pids=pids,process_list=gpu.find('processes') is not None)
    if not cards:
        raise RuntimeError('No GPU inventory available')
    return cards


def idle(card, role):
    return bool(card and card.get('uuid') and card.get('process_list') and not card['pids']
                and card['used'] is not None and card['used']<=512
                and card['busy'] is not None and card['busy']<=5
                and card['free'] is not None and card['free']>=MIN_FREE[role])


def enough_ram(allocated):
    # Allow 64 GiB per group, including the new one.
    kib = next(int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()
               if line.startswith('MemAvailable:'))
    return kib>=64*1024*1024*((len(allocated)+1)//2+1)


def choose(previous,current,excluded,roles):
    for role in roles:
        for i,card in sorted(current.items()):
            if (i not in excluded and idle(card,role) and idle(previous.get(i),role)
                    and previous[i]['uuid']==card['uuid']):
                return role,i,card['uuid']


def spawn(directory,tag,role,gpu,uid):
    folder = SERVICES/tag
    folder.mkdir(parents=True)
    env = model_environment('asenavln',gpu)
    env['TRITON_CACHE_DIR'] = str(Path(env['XDG_CACHE_HOME'])/'triton')
    env.update(CUDA_VISIBLE_DEVICES=uid,V3B_POOL_RUNTIME=str(directory))
    cmd = [str(model_python('asenavln')),'-Bu',str(LOCAL/'spare.py'),role,tag,str(gpu),uid,
           str(os.getpid())]
    with (folder/'service.log').open('xb') as log:
        return subprocess.Popen(cmd,env=env,cwd=model_root('asenavln'),stdin=subprocess.DEVNULL,
                                stdout=log,stderr=log)


def _ready(directory,tag,detail):
    info = read(SERVICES/tag/'ready.json')
    gpu,uid,pid = detail['gpu'],detail['uuid'],detail['pid']
    if (info['tag'],info['pid'],info['role'])!=(tag,pid,detail['role']):
        raise RuntimeError('Wrong spare ownership '+tag)
    if detail['role']=='nav':
        if (info['gpu'],info['uuid'],info['nav_pid'])!=(gpu,uid,pid):
            raise RuntimeError('Wrong navigation GPU '+tag)
    elif (info['qwen_gpu'],info['qwen_uuid'])!=(gpu,uid):
        raise RuntimeError('Wrong MDW GPU '+tag)
    broker.connect(directory,tag)
    return dict(info,runtime=str(directory))


class Spares:
    """A single owner. Tick never waits for weight loading.

    need_* means room for another ready service of that role. The owner limits
    all ready and starting services to one outstanding load per role.
    """
    def __init__(self,directory):
        self.directory = Path(directory)
        self.navs,self.readers,self.pending,self.inventory = {},{},{},{}
        self._processes,self._previous,self._started = {},{},{}
        self._closed = False

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()

    def _poll(self):
        for tag,proc in list(self._processes.items()):
            code = proc.poll()
            if code is not None:
                if code==75 and tag in self.pending:
                    print(utc(),'GPU admission lost',tag,flush=True)
                    self.release(tag)
                    self._previous.clear()
                    continue
                raise RuntimeError(f'Spare {tag} exited {code}, see {SERVICES/tag}/service.log')
            if tag in self.pending:
                if not (SERVICES/tag/'ready.json').exists():
                    if time.monotonic()-self._started[tag]>GPU_LOAD_TIMEOUT:
                        raise RuntimeError('Spare startup timeout '+tag)
                    continue
                info = _ready(self.directory,tag,self.pending[tag])
                (self.navs if info['role']=='nav' else self.readers)[tag] = info
                self.pending.pop(tag)
                print(utc(),'spare ready',tag,flush=True)
            if not (self.directory/tag).is_socket():
                raise RuntimeError('Spare lost RPC '+tag)

    def tick(self,excluded,need_nav=True,need_mdw=True):
        if self._closed:
            raise RuntimeError('Spares is closed')
        # A pending launch may turn ready in this very tick. It fills the
        # caller's outstanding request, not a second request of the same role.
        nav_target = min(4,len(self.navs)+int(bool(need_nav)))
        mdw_target = min(4,len(self.readers)+int(bool(need_mdw)))
        self._poll()
        try:
            self.inventory = devices()
        except (OSError,subprocess.SubprocessError,ET.ParseError) as exc:
            self.inventory,self._previous = {},{}
            print(utc(),'GPU admission deferred',type(exc).__name__,flush=True)
            return self.navs,self.readers
        reserved = set(excluded) | {v['gpu'] for v in self.pending.values()}
        for tag,row in {**self.navs,**self.readers}.items():
            nav = tag in self.navs
            index = row['gpu' if nav else 'qwen_gpu']
            card = self.inventory.get(index)
            pid = row['nav_pid' if nav else 'server']
            if (not card or card['uuid']!=row['uuid' if nav else 'qwen_uuid']
                    or card['pids'].get(pid,0)<(4000 if nav else 28000)):
                raise RuntimeError('GPU residency lost '+tag)
            reserved.add(index)
        loading = {d['role'] for d in self.pending.values()}
        request = {'nav':len(self.navs)<nav_target,'mdw':len(self.readers)<mdw_target}
        priority = ('nav','mdw') if len(self.navs)<=len(self.readers) else ('mdw','nav')
        roles = [r for r in priority if request[r] and r not in loading]
        choice = choose(self._previous,self.inventory,reserved,roles)
        self._previous = {i:c for i,c in self.inventory.items() if i not in reserved}
        if choice and enough_ram(reserved):
            role,gpu,uid = choice
            tag = (f'{gpu}-solo-' if role=='nav' else 'mdw-')+str(time.time_ns())
            proc = spawn(self.directory,tag,role,gpu,uid)
            self._processes[tag] = proc
            self._started[tag] = time.monotonic()
            self.pending[tag] = dict(role=role,gpu=gpu,uuid=uid,pid=proc.pid)
            self._previous.pop(gpu,None)
            print(utc(),'spare loading',tag,role,gpu,proc.pid,flush=True)
        return self.navs,self.readers

    def release(self,tag):
        """The caller must drain a ready RPC endpoint before releasing it."""
        proc = self._processes.get(tag)
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=55)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for mapping in (self.navs,self.readers,self.pending,self._processes,self._started):
            mapping.pop(tag,None)

    def close(self):
        self._closed = True
        for tag in list(self._processes):
            self.release(tag)


@contextmanager
def checked_reservation(role,gpu,uid):
    """Recheck the NVML index, UUID, process list, memory and load under the lock."""
    original = reservation.reserve
    @contextmanager
    def acquire(index,minimum):
        if index!=gpu or minimum!=MIN_FREE[role]:
            raise RuntimeError('Wrong spare reservation')
        with original(index,minimum):
            card = devices().get(index)
            if not idle(card,role) or card['uuid']!=uid or service.idle(index)!=uid:
                raise BlockingIOError('GPU occupancy changed')
            yield
    if role=='nav':
        with acquire(gpu,MIN_FREE[role]):
            yield
    else:
        # resident_mdw imports reserve when entered. Adapt only the new child's
        # local binding so the lock remains with resident_mdw until shutdown.
        reservation.reserve = acquire
        try:
            yield
        finally:
            reservation.reserve = original


def serve(role,tag,gpu,uid,parent):
    folder = SERVICES/tag
    directory = Path(os.environ['V3B_POOL_RUNTIME'])
    if parent!=os.getppid() or os.environ['CUDA_VISIBLE_DEVICES']!=uid or role not in MIN_FREE:
        raise RuntimeError('Spare assignment changed')
    service.OUT = OUT
    ready = folder/'ready.json'
    def publish(host,info,reader=None):
        with broker.publish(directory,tag,host):
            save(ready,dict(info,tag=tag,role=role,pid=os.getpid(),utc=utc()))
            try:
                while True:
                    if reader is not None and reader.proc.poll() is not None:
                        raise RuntimeError('MDW reader exited unexpectedly')
                    time.sleep(1)
            finally:
                ready.unlink(missing_ok=True)
    with service.watch(parent,lambda:(folder/'retire').exists()),checked_reservation(role,gpu,uid):
        if role=='nav':
            factory = service.Experts('asenavln',100)
            model = factory.policy.model.model
            if model.training or {str(x.device) for x in model.parameters()}!={'cuda:0'}:
                raise RuntimeError('Navigation weights are not fully on the assigned GPU')
            publish(Resident(factory,None),dict(gpu=gpu,uuid=uid,nav_pid=os.getpid(),
                    expert='asenavln',devices=['cuda:0'],parameters=sum(x.numel() for x in model.parameters())))
        else:
            _,systems,_ = service.configuration()
            with service.resident_mdw(gpu,folder,systems) as mdw:
                server = read(folder/'mdw/server.json')['pid']
                publish(Resident(SimpleNamespace(),mdw),
                        dict(qwen_gpu=gpu,qwen_uuid=uid,server=server,reader=mdw.proc.pid),mdw)


if __name__=='__main__':
    os.umask(0o077)
    _,role,tag,index,uid,parent = sys.argv
    try:
        serve(role,tag,int(index),uid,int(parent))
    except (BlockingIOError, RuntimeError) as exc:
        if isinstance(exc,BlockingIOError) or str(exc).startswith('GPU '+index+' '):
            print(utc(),'admission deferred',type(exc).__name__,flush=True)
            sys.exit(75)
        raise
