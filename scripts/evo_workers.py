"""Utilities for registered EvoRecoveryNav runs using the existing resident adapter."""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.paths import model_environment, model_python, model_root
from core.evo_recovery.service import reserve, terminate
from core.evo_recovery.habitat import World, cohort
from core.evo_recovery.experts import Experts


def utc():
    return time.strftime('%FT%TZ', time.gmtime())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1)+'\n')
    tmp.replace(path)


def enter(script, args):
    if not args.worker:
        python = str(model_python(args.expert))
        env = model_environment(args.expert, args.gpu)
        env['CUDA_VISIBLE_DEVICES'] = subprocess.check_output(
            ['nvidia-smi','-i',str(args.gpu),'--query-gpu=uuid','--format=csv,noheader'], text=True).strip()
        os.chdir(model_root(args.expert))
        os.execve(python,[python,'-Bu',str(script),*sys.argv[1:],'--worker'],env)
    signal.signal(signal.SIGTERM, terminate)


def freeze(out, files, protocol):
    """Refuse accidental code changes in a resumed or concurrent experiment."""
    prompts = protocol.get('navigation_prompts')
    if protocol.get('backend') == 'ResponsesTools' and prompts and 'base' in prompts:
        # Record the same system prompt the API sends when inheriting a Codex run.
        from core.v3b_responses import api_base_prompt
        protocol = dict(protocol, navigation_prompts=dict(prompts, base=api_base_prompt(prompts['base'])))
    out.mkdir(parents=True, exist_ok=True)
    with (out/'freeze.lock').open('a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        files = set(files) | set((ROOT/'core/evo_recovery').glob('*.py')) | {
            Path(__file__).resolve(), ROOT/'core/paths.py', ROOT/'core/rxr_handoff.py',
            ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py',
            ROOT/'backbone/streamvln/config/vln_r2r.yaml', ROOT/'scripts/evaluate.py'}
        snap = {str(p.relative_to(ROOT)): digest(p) for p in sorted(files)}
        dest = out/'launch.json'
        if dest.exists():
            old = json.loads(dest.read_text())
            if old['protocol']!=protocol or old['snapshot']!=snap:
                raise RuntimeError('Source or protocol changed. Register a new run directory.')
        else:
            for name in snap:
                target = out/'source'/name
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/name,target)
                if digest(target)!=snap[name]:
                    raise RuntimeError('Unstable source '+name)
            git = subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'], text=True).strip()
            save(dest,dict(utc=utc(), git=git, snapshot=snap, protocol=protocol))


@contextlib.contextmanager
def claim(folder):
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/'worker.lock').open('a') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield not (folder/'scored.json').exists()


@contextlib.contextmanager
def resident(args, ids, out, *, seed=100, budget=500, benchmark='opennav100'):
    """One complete GPU model and simulator per worker, one clean session per task."""
    cfg = SimpleNamespace(benchmark=benchmark, expert=args.expert, ids=list(dict.fromkeys(ids)),
                          seed=seed, budget=budget)
    progress=out/f'worker-{args.gpu}-{os.getpid()}.json'
    info=dict(gpu=args.gpu, pid=os.getpid(), started=utc(), expert=args.expert)
    def update(phase, **extra):
        save(progress,dict(info, utc=utc(), phase=phase, **extra))
    with reserve(args.gpu, 28000 if cfg.expert=='streamvln' else 18000):
        update('loading')
        try:
            import habitat
            import torch
            config, ds = cohort(cfg)
            lookup={str(ep.episode_id): ep for ep in ds.episodes}
            expert=Experts(cfg.expert, seed)
            model=expert.policy.model
            if cfg.expert == 'asenavln':
                # The ASENA adapter wraps the actual torch module and its processor.
                model = model.model
            devices={str(p.device) for p in model.parameters()}
            if devices!={'cuda:0'} or model.training:
                raise RuntimeError(f'Expert is not frozen on GPU 0: {devices}')
            info.update(devices=sorted(devices), parameters=sum(p.numel() for p in model.parameters()),
                        uuid=os.environ['CUDA_VISIBLE_DEVICES'])
            with habitat.Env(config=config, dataset=ds) as env:
                expert.env=env
                def world(eid):
                    return World(env, lookup[eid], seed)
                update('ready')
                yield world, expert, update
        except BaseException as e:
            update('interrupted', error=repr(e)[:400])
            raise
        else:
            update('completed', peak_mib=round(torch.cuda.max_memory_allocated()/2**20))
