"""Resident GPU pair and independent processes owning Habitat worlds."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

from core.evo_recovery.codex_branch import CodexFailure
from core.evo_recovery.experts import Experts
from core.evo_recovery.habitat import World, cohort
from core.evo_recovery.mdw_reader import resident_mdw
from core.evo_recovery.service import reserve
from scripts.evo_workers import claim, save, utc
from scripts import run_parallel_branch as shared
from scripts import run_v3b_transfer as transfer
from .agents import PooledAgent
from .broker import Broker, connect, publish
from .sessions import Navigation, PooledEpisode, Resident, reader


def blocked(out):
    return (out.parent/'halt.json').exists() or (out/'halt.json').exists()


def drive(args, out, cfg, prompts, pool, directory):
    import habitat
    host = connect(directory, args.worker)
    work = out/'workers'/args.worker/args.lane
    config, dataset = cohort(cfg)
    lookup = {str(ep.episode_id):ep for ep in dataset.episodes}
    with habitat.Env(config=config, dataset=dataset) as env:
        for eid in cfg.ids:
            if blocked(out):
                return 0
            folder = out/'episodes'/eid
            with claim(folder) as available:
                if not available or len(list(folder.glob('attempt-*/failure.json')))>=shared.EPISODE_ATTEMPTS:
                    continue
                nav = Navigation(cfg.expert, pool, args.lane, directory, eid, seed=cfg.seed)
                nav.reserve(False)
                agent = PooledAgent(work, prompts, pool, args.lane)
                episode = None
                try:
                    if blocked(out):
                        return 0
                    attempt = folder/f'attempt-{time.time_ns()}'
                    attempt.mkdir()
                    start = time.time()
                    save(attempt/'start.json', dict(start=start, utc=utc(), worker=args.worker,
                         lane=args.lane, gpu=int(nav.tag.split('-')[0]), qwen_gpu=args.qwen_gpu,
                         resident=nav.tag, pid=os.getpid()))
                    try:
                        world = World(env, lookup[eid], cfg.seed)
                        episode = PooledEpisode(attempt, world, nav, reader(host), agent, cfg)
                        episode.version = 'codex_v3b_pool_'+args.group
                        row = episode.run()
                        if (row['episode_id'],row['seed'],row['expert'])!=(eid,cfg.seed,cfg.expert):
                            raise RuntimeError('Unexpected scored identity')
                        save(folder/'scored.json', dict(result=row, worker=args.worker, lane=args.lane,
                             started=start, finished=time.time(), attempt=attempt.name))
                        print(utc(),'scored',eid,row['steps'],row['takeovers'], flush=True)
                    except Exception as exc:
                        detail = dict(utc=utc(), error=type(exc).__name__, start=start, end=time.time(),
                                      worker=args.worker, lane=args.lane,
                                      frame=episode.trace.frame if episode else None)
                        if isinstance(exc,CodexFailure):
                            detail['reason'] = str(exc)
                        save(attempt/'failure.json', detail)
                        if detail.get('reason') in ('login','quota','model'):
                            save(out/'halt.json',detail)
                        # Never replay a physical tool after failure. The dispatcher
                        # retries unscored IDs only, from a fresh official start.
                        raise
                finally:
                    try:
                        agent.abort()
                    finally:
                        nav.release()
    return 0


def run_lanes(args, work, pool):
    uid = subprocess.check_output(['nvidia-smi','-i',str(args.qwen_gpu),'--query-gpu=uuid',
                                   '--format=csv,noheader'],text=True).strip()
    pending = {}
    failed = False
    try:
        for index,lane in enumerate(pool.join(args.worker, args.group)):
            sub = work/lane
            sub.mkdir()
            # One native simulator on the policy card as before. Additional
            # worlds render on the paired supervisor card, with their own EGL context.
            env = os.environ.copy()
            if index:
                env['CUDA_VISIBLE_DEVICES'] = uid
            with (sub/'driver.log').open('xb') as log:
                proc = subprocess.Popen([sys.executable, '-Bu', *sys.argv, '--lane',lane],
                                        env=env, stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT)
            pending[lane] = proc
        while pending:
            for lane,proc in list(pending.items()):
                code = proc.poll()
                if code is None:
                    continue
                print(utc(),lane,'exited',code,flush=True)
                pool.lane_exit(lane)
                del pending[lane]
                failed |= bool(code)
            if pending:
                time.sleep(.5)
        pool.retire(args.worker)
        return int(failed)
    finally:
        for proc in pending.values():
            if proc.poll() is None:
                proc.terminate()
        for proc in pending.values():
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def worker(args, run, out):
    directory = Path(os.environ['V3B_POOL_RUNTIME'])
    pool = connect(directory,'broker')
    expert, benchmark, _ = transfer.GROUPS[args.group]
    if args.lane:
        # Parent verified these against its immutable launch manifest before loading.
        protocol = shared.read(out/'launch.json')['protocol']
        if (protocol['expert'],protocol['benchmark'])!=(expert,benchmark):
            raise ValueError('Foreign experiment')
        cfg = SimpleNamespace(mode='online', seed=protocol['seed'], budget=500, max_interventions=3,
                              ids=protocol['ids'], expert=expert, benchmark=benchmark)
        return drive(args,out,cfg,protocol['navigation_prompts'],pool,directory)
    if sys.stdin.readline().strip()!=run.name:
        raise RuntimeError('Resident cohort mismatch')
    _, systems, _ = transfer.register(run,out)
    work = out/'workers'/args.worker
    with reserve(args.gpu, 28000 if expert=='streamvln' else 18000):
        import torch
        policy = Experts(expert, shared.read(out/'launch.json')['protocol']['seed'])
        model = policy.policy.model
        if expert=='asenavln':
            model = model.model
        devices = {str(p.device) for p in model.parameters()}
        if devices!={'cuda:0'} or model.training:
            raise RuntimeError('The navigation policy must stay frozen on its GPU')
        save(work/'resident.json',dict(utc=utc(), expert=expert, gpu=args.gpu, qwen_gpu=args.qwen_gpu,
             parameters=sum(p.numel() for p in model.parameters()), devices=sorted(devices),
             uuid=os.environ['CUDA_VISIBLE_DEVICES'],pid=os.getpid()))
        with resident_mdw(args.qwen_gpu, work, systems) as mdw:
            with publish(directory, args.worker, Resident(policy,mdw)):
                code = run_lanes(args,work,pool)
        print(utc(),'released',args.worker,torch.cuda.max_memory_allocated()//2**20,flush=True)
        return code


def dispatch(args, dest, ids):
    # Use the original resource checks, retry policy, per-ID scoring and output layout.
    pool = Broker(dest)
    launch = transfer.launch
    def track(*params):
        tag, item = launch(*params)
        proc = item[0]
        poll = proc.poll
        def checked():
            status = poll()
            if status is not None:
                pool.retire(tag,crashed=True)
            return status
        proc.poll = checked
        return tag,item
    with tempfile.TemporaryDirectory(prefix='v3b-',dir='/tmp') as tmp:
        directory = Path(tmp)
        (directory/'key').write_bytes(os.urandom(32))
        os.environ['V3B_POOL_RUNTIME'] = tmp
        transfer.launch = track
        try:
            with publish(directory,'broker',pool):
                return transfer.dispatch(args,dest,ids)
        finally:
            transfer.launch = launch
            os.environ.pop('V3B_POOL_RUNTIME',None)
