"""Native Codex V1/V2/V3 over the v003 async MDW and StreamVLN pipeline."""
import argparse
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.evo_recovery.codex_branch import (CodexAgent, CodexFailure, server, LAUNCHER,
                                           MODEL, EFFORT, TIER, VARIANTS)
from core.evo_recovery.mdw_reader import resident_mdw
from core.evo_recovery.parallel_branch import ParallelBranchEpisode
from core.evo_recovery.service import terminate
from core.paths import resource_root
from scripts import run_parallel_branch as shared
from scripts.evo_workers import claim, digest, freeze, resident, save, utc
from scripts.run_branch_recovery import configuration

SCRIPT = Path(__file__).resolve()
POOLS = dict(v1=(0, 2), v2=(1, 3), v3=(4, 5))
STAGES = dict(v1=[['review'], ['recover']], v2=[['review', 'recover']],
              v3=[['review', 'select', 'execute']])


def validated_inputs(ids, *, subset=False):
    policy, systems, files = configuration()
    if (policy['model'], policy['effort']) != (MODEL, EFFORT):
        raise RuntimeError('Codex and the frozen V1 reviewer must use the same model and effort')
    if not LAUNCHER.is_file() or not os.access(LAUNCHER, os.X_OK):
        raise FileNotFoundError(LAUNCHER)
    if digest(shared.BASE) != 'c30ba8de073edb3c679b86c7a350e21f5e01827dcd42ba13792507cbecf3f65e':
        raise RuntimeError('Original R2 comparison changed')
    original = shared.read(shared.BASE)
    with gzip.open(resource_root()/'assets/StreamVLN/opennav100/rand100.json.gz', 'rt') as f:
        episodes = json.load(f)['episodes']
    if not (ids and len(ids) == len(set(ids)) and (subset or len(ids) == 100) and
            len(episodes) == len(original['episodes']) == 100 and
            set(ids) <= set(original['episodes']) == {str(e['episode_id']) for e in episodes} and
            (original['seed'], original['budget'], original['expert']) == (100, 500, 'streamvln')):
        raise ValueError('OpenNav-100 cohort mismatch')
    for e in episodes:
        ref = original['episodes'][str(e['episode_id'])]
        if ref['instruction'] != hashlib.sha256(e['instruction']['instruction_text'].encode()).hexdigest():
            raise ValueError('Original instruction mismatch')
    return systems, files


def register(run, out, ids):
    systems, files = validated_inputs(ids)
    variant = run.name
    files.extend([SCRIPT, shared.BASE, run.parent/'start.sh', run/'episodes.txt', ROOT/'tests/test_codex_branch.py'])
    freeze(out, files, dict(ids=ids, benchmark='opennav100', expert='streamvln', workers=1,
                            gpu_pool=list(POOLS[variant]), seed=100, supervisor_seed=2,
                            budget=500, max_interventions=3, max_external_moves_per_takeover=None,
                            monitor='MDW fixed10 async, STOP barrier', controller='codex_branch_'+variant,
                            base='branch_recovery_v003', stage1='fixed V1', threads=STAGES[variant],
                            launcher=str(LAUNCHER), launcher_sha256=digest(LAUNCHER),
                            model=MODEL, effort=EFFORT, service_tier=TIER, network='dove-proxy',
                            technical_attempts=shared.EPISODE_ATTEMPTS,
                            stalled_worker_exits=shared.MAX_STALLED_EXITS))
    return systems


def worker(args, run, out, ids, systems, *, open_server=server, make_agent=CodexAgent,
           episode_type=ParallelBranchEpisode, benchmark='opennav100'):
    # The dispatcher's existing private stdin pipe carries only the variant identifier.
    if sys.stdin.readline().strip() != run.name:
        raise RuntimeError('Worker variant mismatch')
    work = out/'workers'/args.worker
    cfg = SimpleNamespace(mode='online', seed=100, budget=500, max_interventions=3)
    with resident(args, ids, work, seed=cfg.seed, budget=cfg.budget, benchmark=benchmark) as (world, expert, update), \
            resident_mdw(args.qwen_gpu, work, systems) as local, open_server(work) as api:
        for eid in ids:
            if (out/'halt.json').exists():
                return
            folder = out/'episodes'/eid
            with claim(folder) as available:
                if not available or len(list(folder.glob('attempt-*/failure.json'))) >= shared.EPISODE_ATTEMPTS:
                    continue
                attempt = folder/f'attempt-{time.time_ns()}'
                attempt.mkdir()
                start = time.time()
                update('running', episode=eid, attempt=attempt.name)
                save(attempt/'start.json', dict(start=start, utc=utc(), worker=args.worker, gpu=args.gpu,
                                                qwen_gpu=args.qwen_gpu, pid=os.getpid()))
                agent = make_agent(api, run.name)
                episode = None
                try:
                    episode = episode_type(attempt, world(eid), expert, local, agent, cfg)
                    episode.version = 'codex_branch_' + run.name
                    row = episode.run()
                    if (row['episode_id'], row['seed'], row['expert']) != (eid, cfg.seed, args.expert):
                        raise RuntimeError('Unexpected scored identity')
                    save(folder/'scored.json', dict(result=row, worker=args.worker, started=start,
                                                    finished=time.time(), attempt=attempt.name))
                    print(utc(), run.name, 'scored', eid, row['steps'], row['takeovers'], flush=True)
                except Exception as exc:
                    detail = dict(utc=utc(), error=type(exc).__name__, start=start, end=time.time(),
                                  worker=args.worker, frame=episode.trace.frame if episode is not None else None)
                    if isinstance(exc, CodexFailure):
                        detail['reason'] = str(exc)
                    save(attempt/'failure.json', detail)
                    if detail.get('reason') in ('login', 'quota', 'model'):
                        save(out/'halt.json', detail)
                    # Re-enter with a fresh world, worker and native server. Never replay a tool.
                    raise


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    parser.add_argument('--gpu', type=int, help=argparse.SUPPRESS)
    parser.add_argument('--qwen-gpu', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.expert, args.pairs = 'streamvln', 1
    signal.signal(signal.SIGTERM, terminate)
    run = args.run.resolve()
    if run.name not in VARIANTS:
        parser.error('Use a v1, v2 or v3 experiment folder')
    out = ROOT/'outputs'/run.relative_to(ROOT/'experiments')
    ids = (run/'episodes.txt').read_text().split()
    if args.worker:
        return worker(args, run, out, ids, register(run, out, ids))
    out.mkdir(parents=True, exist_ok=True)
    with (out/'dispatcher.lock').open('a') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        register(run, out, ids)
        for name in ('workers', 'episodes'):
            (out/name).mkdir(exist_ok=True)
        if shared.report(run, out, ids)['scored'] == len(ids):
            return 0
        return shared.dispatch(args, run, out, ids, run.name, script=SCRIPT,
                               gpu_pool=POOLS[run.name], poll_s=5)


if __name__ == '__main__':
    sys.exit(main())
