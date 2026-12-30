"""One additional ASENA worker, sharing the frozen parallel policy and scoring code."""
from getpass import getpass
import fcntl
from collections import Counter
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts import run_parallel_branch as pipeline
from scripts.evo_workers import claim, digest, freeze, resident, save, utc
from scripts.run_branch_recovery import configuration
from core.evo_recovery.branch_episode import SolAgent
from core.evo_recovery.parallel_branch import ParallelBranchEpisode
from core.evo_recovery.mdw_reader import resident_mdw
from core.evo_recovery.service import terminate
from core.paths import model_environment, model_python, model_root

EXPERT = 'asenavln'
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
STREAM = OUT.with_name('run_20261229_stream_opennav100_01')
IDS = (HERE/'episodes.txt').read_text().split()
# report() reads the original for the current process. StreamVLN uses its own interpreter.
pipeline.BASE = HERE/'native.json'


def prepare():
    policy, systems, files = configuration()
    selected = pipeline.read(pipeline.SELECTION)
    native = pipeline.read(pipeline.BASE)
    if (len(IDS) != 100 or set(IDS) != set(native['episodes']) or
            (native['expert'], native['seed'], native['budget']) != (EXPERT, 100, 500) or
            digest(ROOT/native['source']) != native['source_sha256']):
        raise RuntimeError('ASENA baseline or episode list changed')
    for name, sha in selected['sha256'].items():
        if digest(ROOT/name) != sha:
            raise RuntimeError('Changed provisional source: '+name)
        files.append(ROOT/name)
    files += [pipeline.SELECTION, pipeline.SCRIPT, pipeline.BASE, HERE/'pipeline.py', HERE/'episodes.txt',
              ROOT/'backbone/asenavln/rsi.py', ROOT/'backbone/asenavln/evaluation.py',
              ROOT/'backbone/asenavln/vlnverse/adapter.py']
    freeze(OUT, files, dict(ids=IDS, expert=EXPERT, workers=1, benchmark='opennav100', seed=100,
                            monitor='MDW fixed10 async, STOP barrier', supervisor_seed=2,
                            controller=selected['version'], stage1='V1', network='direct',
                            recovery=selected['recovery'], budget=500, max_interventions=3))
    return policy, systems


def worker(tag, nav, qwen):
    policy, systems = prepare()
    key = sys.stdin.readline().strip()
    if not key:
        raise RuntimeError('Missing key in worker pipe')
    agent = SolAgent(key, policy)
    cfg = SimpleNamespace(mode='online', expert=EXPERT, gpu=nav, seed=100, budget=500, max_interventions=3)
    work = OUT/'workers'/tag
    with resident(cfg, IDS, work, seed=cfg.seed, budget=cfg.budget) as (world, expert, update):
        with resident_mdw(qwen, work, systems) as local:
            for eid in IDS:
                folder = OUT/'episodes'/eid
                with claim(folder) as available:
                    if not available or len(list(folder.glob('attempt-*/failure.json'))) >= 2:
                        continue
                    attempt = folder/f'attempt-{time.time_ns()}'
                    attempt.mkdir()
                    start = time.time()
                    update('running', episode=eid, attempt=attempt.name)
                    save(attempt/'start.json', dict(start=start, utc=utc(), worker=tag, gpu=nav,
                                                     qwen_gpu=qwen, pid=os.getpid()))
                    try:
                        row = ParallelBranchEpisode(attempt, world(eid), expert, local, agent, cfg).run()
                        if (row['episode_id'],row['seed'],row['expert']) != (eid,cfg.seed,EXPERT):
                            raise RuntimeError('Scored identity mismatch')
                        save(folder/'scored.json', dict(result=row, worker=tag, started=start,
                                                         finished=time.time(), attempt=attempt.name))
                        print(utc(), 'scored', eid, row['steps'], row['takeovers'], flush=True)
                    except Exception as exc:
                        failure = dict(utc=utc(), error=type(exc).__name__, start=start, end=time.time(), worker=tag)
                        if 'HTTP ' in str(exc):
                            failure['http'] = str(exc).split('HTTP ',1)[1][:3]
                        save(attempt/'failure.json', failure)
                        if failure.get('http') in ('401','402','403','404'):
                            save(OUT/'halt.json', failure)
                        raise


def available_cards(previous):
    cards = pipeline.idle_cards()
    ready = [i for i in cards if i in previous and previous[i][0]==cards[i][0]]
    # StreamVLN can reserve a GPU before it becomes visible in nvidia-smi. Exclude
    # both members of each starting pair, and yield its first choice while waiting.
    path = STREAM/'status.json'
    if path.exists() and time.time() - path.stat().st_mtime < 120:
        status = pipeline.read(path)
        for tag in status['active']:
            nav, qwen, _ = tag.split('-')
            ready = [i for i in ready if i not in (int(nav),int(qwen))]
        if (status['phase'] in ('waiting_for_idle_pair','running') and
                len(status['active']) < 2 and len(ready) >= 2):
            ready.remove(max(ready, key=lambda i: cards[i][1]))
            ready.remove(min(ready))
    return cards, ready


def dispatch(key):
    started = time.time()
    proc, previous, errors, last = None, {}, 0, None
    try:
        while True:
            if proc and proc.poll() is not None:
                errors += int(proc.returncode != 0)
                print(utc(), tag, 'exit', proc.returncode, flush=True)
                proc = None
            summary = pipeline.report(HERE, OUT, IDS)
            cards, ready = available_cards(previous)
            previous = cards
            failed = Counter(r['episode'] for r in summary['technical_interruptions'])
            exhausted = sum(n >= 2 and not (OUT/'episodes'/eid/'scored.json').is_file()
                            for eid, n in failed.items())
            if proc:
                phase = 'running'
            elif summary['scored'] == 100:
                phase = 'complete'
            elif errors >= 3 or summary['scored']+exhausted == 100 or (OUT/'halt.json').exists():
                phase = 'interrupted'
            elif len(ready) >= 2 and max(cards[i][1] for i in ready) >= 36500:
                qwen = max(ready, key=lambda i: cards[i][1])
                nav = max(i for i in ready if i != qwen)
                tag = f'{nav}-{qwen}-{time.time_ns()}'
                work = OUT/'workers'/tag
                work.mkdir()
                env = model_environment(EXPERT, nav)
                env['CUDA_VISIBLE_DEVICES'] = cards[nav][0]
                env.pop('RECOVERY_API_KEY', None)
                cmd = [str(model_python(EXPERT)), '-Bu', str(HERE/'pipeline.py'), tag, str(nav), str(qwen)]
                with (work/'worker.log').open('xb') as log:
                    proc = subprocess.Popen(cmd, env=env, cwd=model_root(EXPERT), stdin=subprocess.PIPE,
                                            stdout=log, stderr=subprocess.STDOUT, text=True)
                proc.stdin.write(key+'\n')
                proc.stdin.close()
                phase = 'running'
            else:
                phase = 'waiting_for_idle_pair'
            save(OUT/'status.json', dict(utc=utc(),started=started,elapsed=round(time.time()-started,2),
                                         pid=os.getpid(),phase=phase, idle=sorted(cards),scored=summary['scored'],
                                         active={tag:proc.pid} if proc else {},worker_errors=errors))
            brief = phase, summary['scored'], sorted(cards)
            if brief != last:
                print(utc(), brief, flush=True)
                last = brief
            if phase in ('complete','interrupted'):
                return int(phase!='complete')
            time.sleep(15)
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            proc.wait()


def main():
    os.umask(0o077)
    signal.signal(signal.SIGTERM, terminate)
    if len(sys.argv) == 4:
        return worker(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        prepare()
        for p in ('workers','episodes'):
            (OUT/p).mkdir(exist_ok=True)
        if pipeline.report(HERE, OUT, IDS)['scored'] == 100:
            return 0
        key = os.environ.pop('RECOVERY_API_KEY','') or getpass('Codebot key (hidden): ').strip()
        if not key:
            raise SystemExit('Missing Codebot credential')
        return dispatch(key)


if __name__ == '__main__':
    sys.exit(main())
