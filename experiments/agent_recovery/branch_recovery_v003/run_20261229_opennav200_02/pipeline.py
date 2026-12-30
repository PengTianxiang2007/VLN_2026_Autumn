"""Run one of two independent v003 OpenNav-100 queues, sharing the frozen evaluation code."""
import argparse
import fcntl
import gzip
from getpass import getpass
import hashlib
import json
import os
from pathlib import Path
import signal
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))

from core.evo_recovery.service import terminate
from core.paths import resource_root
from scripts.evo_workers import digest, freeze, save, utc
from scripts.run_branch_recovery import SELECTION, configuration

from scripts import run_parallel_branch as shared

EXPERT = Path(sys.argv[sys.argv.index('--run')+1]).name
POOLS = {'streamvln': (0, 1, 2, 3), 'asenavln': (4, 5, 6, 7)}
if EXPERT == 'asenavln':
    shared.BASE = HERE/'asenavln/native.json'
BASE = shared.BASE
SCRIPT = Path(__file__).resolve()


def read(p):
    return json.loads(p.read_bytes())


def register(run, out, ids, files):
    selected = read(SELECTION)
    if EXPERT == 'streamvln' and digest(BASE) != 'c30ba8de073edb3c679b86c7a350e21f5e01827dcd42ba13792507cbecf3f65e':
        raise RuntimeError('Original R2 comparison has changed')
    original = read(BASE)
    if EXPERT == 'asenavln':
        if digest(ROOT/original['source']) != original['source_sha256']:
            raise ValueError('Original ASENA comparison has changed')
        files += [ROOT/'backbone/asenavln/rsi.py', ROOT/'backbone/asenavln/evaluation.py',
                  ROOT/'backbone/asenavln/vlnverse/adapter.py']
    with gzip.open(resource_root()/'assets/StreamVLN/opennav100/rand100.json.gz', 'rt') as f:
        dataset = json.load(f)['episodes']
    if not (len(ids) == len(set(ids)) == len(dataset) == 100 and
            set(ids) == set(original['episodes']) == {str(e['episode_id']) for e in dataset} and
            (original['seed'], original['budget'], original['expert']) == (100, 500, EXPERT)):
        raise ValueError('OpenNav-100 cohort mismatch')
    for e in dataset:
        reference = original['episodes'][str(e['episode_id'])]
        if reference['instruction'] != hashlib.sha256(e['instruction']['instruction_text'].encode()).hexdigest():
            raise ValueError('Instruction mismatch')
    files += [SCRIPT, BASE, run/'episodes.txt']
    freeze(out, files, dict(ids=ids, expert=EXPERT, workers=2, gpu_pool=list(POOLS[EXPERT]), benchmark='opennav100', seed=100,
                            monitor='MDW fixed10 async, STOP barrier', supervisor_seed=2,
                            controller=selected['version'], stage1='V1', network='direct',
                            recovery=selected['recovery'], budget=500, max_interventions=3,
                            resumed_from=PREVIOUS, technical_attempts=shared.EPISODE_ATTEMPTS,
                            stalled_worker_exits=shared.MAX_STALLED_EXITS))


PREVIOUS = 'run_20261229_opennav200_01'


def inherit(out, ids):
    """Keep prior attempts read-only. In-flight episodes share their claim lock until handoff."""
    prior = out.parents[1]/PREVIOUS/EXPERT
    previous = read(prior/'launch.json')['protocol']
    if (previous['ids'] != ids or previous['expert'] != EXPERT or previous['seed'] != 100
            or previous['controller'] != read(SELECTION)['version'] or not (prior/'halt.json').exists()):
        raise ValueError('Predecessor protocol or drain marker mismatch')
    if (out/'carryover.json').exists():
        return
    carried, pending, retriable = [], [], []
    for source in (prior/'episodes').iterdir():
        if source.name not in ids:
            raise ValueError('Unknown predecessor episode')
        folder = out/'episodes'/source.name
        folder.mkdir(exist_ok=True)
        def link(path):
            target = folder/path.name
            if not target.is_symlink() and not target.exists():
                target.symlink_to(os.path.relpath(path,folder))
        attempts = list(source.glob('attempt-*'))
        for attempt in attempts:
            link(attempt)
        score = source/'scored.json'
        if score.exists():
            link(score)
            carried.append(source.name)
        elif any(not (a/'failure.json').exists() for a in attempts):
            # Atomic publication of scored.json is visible even if an old worker finishes later.
            # A new score replaces the local link, never the predecessor's result.
            link(source/'worker.lock')
            link(score)
            pending.append(source.name)
        elif attempts:
            retriable.append(source.name)
    save(out/'carryover.json',dict(utc=utc(),source=PREVIOUS,carried=carried,
                                   finishing=pending,requeued=retriable))


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--pairs', type=int, default=2)
    p.add_argument('--worker', help=argparse.SUPPRESS)
    p.add_argument('--gpu', type=int, help=argparse.SUPPRESS)
    p.add_argument('--qwen-gpu', type=int, help=argparse.SUPPRESS)
    args=p.parse_args()
    args.expert=EXPERT
    signal.signal(signal.SIGTERM, terminate)
    run=args.run.resolve()
    if run != HERE/EXPERT or EXPERT not in POOLS:
        raise ValueError('Invalid experiment path')
    out=ROOT/'outputs'/run.relative_to(ROOT/'experiments')
    ids=(run/'episodes.txt').read_text().split()
    if args.worker:
        return shared.run_worker(args, run, out, ids, prepare=register)
    out.mkdir(parents=True, exist_ok=True)
    with (out/'dispatcher.lock').open('a') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        policy, systems, files = configuration()
        register(run, out, ids, files)
        for folder in ('episodes','workers'):
            (out/folder).mkdir(exist_ok=True)
        inherit(out, ids)
        if shared.report(run, out, ids)['scored']==len(ids):
            print('All episodes are already scored')
            return 0
        key=os.environ.pop('RECOVERY_API_KEY', '') or getpass('Codebot key (hidden): ').strip()
        if not key:
            raise SystemExit('Missing Codebot credential')
        return shared.dispatch(args, run, out, ids, key, script=SCRIPT, gpu_pool=POOLS[EXPERT], poll_s=5)


if __name__ == '__main__':
    sys.exit(main())
