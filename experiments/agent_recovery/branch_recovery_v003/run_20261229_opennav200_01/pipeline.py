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
import subprocess
import sys
import time
import requests
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))

from core.evo_recovery.branch_episode import SolAgent
from core.evo_recovery.parallel_branch import ParallelBranchEpisode
from core.evo_recovery.mdw_reader import BACKEND, resident_mdw
from core.evo_recovery.service import terminate
from core.paths import model_environment, model_python, model_root, resource_root
from scripts.evo_workers import claim, digest, freeze, resident, save, utc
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
                            recovery=selected['recovery'], budget=500, max_interventions=3))


def run_worker(args, run, out, ids):
    policy, systems, files = configuration()
    register(run, out, ids, files)
    key = sys.stdin.readline().strip()
    if not key:
        raise RuntimeError('Missing key in worker pipe')
    agent = SolAgent(key, policy)
    work = out/'workers'/args.worker
    cfg = SimpleNamespace(mode='online', budget=500, seed=100, max_interventions=3)
    failures_in_a_row = 0
    with resident(args, ids, work, seed=cfg.seed, budget=cfg.budget) as (world, expert, update):
        with resident_mdw(args.qwen_gpu, work, systems) as local:
            for eid in ids:
                folder = out/'episodes'/eid
                with claim(folder) as available:
                    if not available:
                        continue
                    if (out/'halt.json').exists():
                        return
                    if len(list(folder.glob('attempt-*/failure.json'))) >= 2:
                        continue
                    attempt = folder/f'attempt-{time.time_ns()}'
                    attempt.mkdir()
                    start = time.time()
                    update('running', episode=eid, attempt=attempt.name)
                    save(attempt/'start.json', dict(start=start, utc=utc(), worker=args.worker, gpu=args.gpu,
                                                     qwen_gpu=args.qwen_gpu, pid=os.getpid()))
                    episode = None
                    try:
                        episode = ParallelBranchEpisode(attempt, world(eid), expert, local, agent, cfg)
                        row = episode.run()
                        if row['episode_id'] != eid or row['seed'] != cfg.seed or row['expert'] != EXPERT:
                            raise RuntimeError('Unexpected scored identity')
                        save(folder/'scored.json', dict(result=row, worker=args.worker, started=start,
                                                        finished=time.time(), attempt=attempt.name))
                        failures_in_a_row = 0
                        print(utc(), 'scored', eid, row['steps'], row['takeovers'], flush=True)
                    except Exception as exc:
                        detail = dict(utc=utc(), error=type(exc).__name__, start=start, end=time.time(),
                                      worker=args.worker, frame=episode.trace.frame if episode is not None else None)
                        msg = str(exc)
                        if 'HTTP ' in msg:
                            detail['http'] = msg.split('HTTP ', 1)[1][:3]
                        save(attempt/'failure.json', detail)
                        if detail.get('http') in ('401', '402', '403', '404'):
                            save(out/'halt.json', detail)
                        if isinstance(exc, (requests.Timeout, requests.ConnectionError)):
                            failures_in_a_row += 1
                            print(utc(), 'network interruption', eid, type(exc).__name__, flush=True)
                            if failures_in_a_row < 3:
                                continue
                        raise


def idle_cards():
    return {i: card for i, card in shared.idle_cards().items() if i in POOLS[EXPERT]}


def dispatch(args, run, out, ids, key):
    workers, previous, errors = {}, {}, 0
    begin = time.time()
    last = None
    try:
        while True:
            for tag, (proc, nav, qwen) in list(workers.items()):
                if proc.poll() is not None:
                    del workers[tag]
                    if proc.returncode:
                        errors += 1
                    print(utc(), tag, 'exit', proc.returncode, flush=True)
            result = shared.report(run, out, ids)
            done = result['scored'] == len(ids)
            cards = idle_cards()
            used = {i for _,n,q in workers.values() for i in (n,q)}
            ready = [i for i in cards if i not in used and i in previous and previous[i][0]==cards[i][0]]
            previous = cards
            halted = (out/'halt.json').exists() or errors>=3
            exhausted = {e['episode'] for e in result['technical_interruptions']
                         if not (out/'episodes'/e['episode']/'scored.json').exists() and
                         sum(f['episode']==e['episode'] for f in result['technical_interruptions'])>=2}
            if not workers and (halted or len(ids)-result['scored']==len(exhausted)):
                phase = 'complete' if done else 'interrupted'
            elif workers:
                phase = 'running'
            else:
                phase = 'waiting_for_idle_pair'
            if (not done and not halted and len(workers)<args.pairs and len(ready)>=2 and
                    len(ids)-result['scored']-len(exhausted)>len(workers)):
                qwen = max(ready, key=lambda i: cards[i][1])
                if cards[qwen][1] >= 36500:
                    nav = next(i for i in sorted(ready) if i != qwen)
                    tag = f'{nav}-{qwen}-{time.time_ns()}'
                    dest = out/'workers'/tag
                    dest.mkdir()
                    env = model_environment(EXPERT, nav)
                    env['CUDA_VISIBLE_DEVICES'] = cards[nav][0]
                    env.pop('RECOVERY_API_KEY', None)
                    cmd = [str(model_python(EXPERT)), '-Bu', str(SCRIPT), '--run', str(run),
                           '--worker', tag, '--gpu', str(nav), '--qwen-gpu', str(qwen)]
                    with (dest/'worker.log').open('xb') as log:
                        proc = subprocess.Popen(cmd, env=env, cwd=model_root(EXPERT), stdin=subprocess.PIPE,
                                                stdout=log, stderr=subprocess.STDOUT, text=True)
                    workers[tag] = (proc, nav, qwen)
                    proc.stdin.write(key+'\n')
                    proc.stdin.close()
                    phase = 'running'
                    print(utc(), 'launch', tag, 'pid', proc.pid, flush=True)
            status = dict(utc=utc(), started=begin, elapsed=round(time.time()-begin,2), pid=os.getpid(),
                          phase=phase, idle=sorted(cards), scored=result['scored'],
                          active={k:v[0].pid for k,v in workers.items()}, worker_errors=errors)
            save(out/'status.json', status)
            short = (phase, result['scored'], tuple(status['idle']), tuple(workers))
            if short != last:
                print(utc(), short, flush=True)
                last=short
            if phase in ('complete', 'interrupted'):
                return int(not done)
            time.sleep(5 if not done else 2)
    finally:
        for proc, _, _ in workers.values():
            if proc.poll() is None:
                proc.terminate()
        for proc, _, _ in workers.values():
            proc.wait()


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
        return run_worker(args, run, out, ids)
    out.mkdir(parents=True, exist_ok=True)
    with (out/'dispatcher.lock').open('a') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        policy, systems, files = configuration()
        register(run, out, ids, files)
        for folder in ('episodes','workers'):
            (out/folder).mkdir(exist_ok=True)
        if shared.report(run, out, ids)['scored']==len(ids):
            print('All episodes are already scored')
            return 0
        key=os.environ.pop('RECOVERY_API_KEY', '') or getpass('Codebot key (hidden): ').strip()
        if not key:
            raise SystemExit('Missing Codebot credential')
        return dispatch(args, run, out, ids, key)


if __name__ == '__main__':
    sys.exit(main())
