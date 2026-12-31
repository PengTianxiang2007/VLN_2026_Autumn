"""One OpenNav-100 pipeline. Wait for idle pairs, keep both models resident and score by ID."""
import argparse
import csv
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
from collections import Counter
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.evo_recovery.attempt_timing import failure_times
from core.evo_recovery.branch_episode import SolAgent
from core.evo_recovery.codex_branch import CodexFailure, POLICY_FAILURES
from core.evo_recovery.parallel_branch import ParallelBranchEpisode
from core.evo_recovery.mdw_reader import BACKEND, resident_mdw
from core.evo_recovery.service import terminate
from core.recovery_responses import TRANSIENT_HTTP, TRANSPORT_ERRORS
from core.paths import model_environment, model_python, model_root, resource_root
from scripts.evaluate import HABITAT_STEP_LIMIT
from scripts.evo_workers import claim, digest, freeze, resident, save, utc
from scripts.run_branch_recovery import SELECTION, configuration

BASE = ROOT/'experiments/agent_recovery/evo_recovery_v002/reproductions/native_r2.json'
SCRIPT = Path(__file__).resolve()
EPISODE_ATTEMPTS = 6
MAX_STALLED_EXITS = 10


def read(p):
    return json.loads(p.read_bytes())


def retryable(exc):
    """Only identified, transient infrastructure faults allow a fresh episode."""
    if isinstance(exc, CodexFailure):
        return str(exc) in {'network', '429', 'app_server_closed'}
    if isinstance(exc, TRANSPORT_ERRORS + (ConnectionError, TimeoutError)):
        return True
    return isinstance(exc, RuntimeError) and str(exc) in {
        f'Responses HTTP {code}' for code in TRANSIENT_HTTP}


def record_interruption(out, attempt, exc, detail):
    detail['retryable'] = retryable(exc) and not (attempt/'policy_failure.json').exists()
    if isinstance(exc, CodexFailure):
        detail['reason'] = str(exc)
    save(attempt/'failure.json', detail)
    if not detail['retryable']:
        # A supervisor may automatically clear login/quota/model halts.
        save(out/'halt.json', dict(reason='manual_review', attempt=str(attempt), failure=detail))
    return detail['retryable']


def interrupted_request(attempt):
    """An outage can stop the process before the worker writes failure.json."""
    alarm = max(attempt.glob('alarm-*'), default=None)
    if not alarm or not (alarm/'http.jsonl').exists() or not (alarm/'turns.jsonl').exists():
        return False
    try:
        request = json.loads((alarm/'http.jsonl').read_text().splitlines()[-1])
        turn = json.loads((alarm/'turns.jsonl').read_text().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return False
    # Earlier 502s that already recovered say nothing about the final turn.
    return (turn['status'] == 'failed' and turn['stage'] == request['stage']
            and (request.get('http') in TRANSIENT_HTTP or request.get('error') in {
                'ConnectionError', 'SSLError', 'Timeout', 'ConnectTimeout', 'ReadTimeout', 'ChunkedEncodingError'}))


def can_attempt(out, folder):
    """Called under claim(), only for an unscored ID. Fail closed on partial writes."""
    attempts = list(folder.glob('attempt-*'))
    for attempt in attempts:
        failure = attempt/'failure.json'
        if not (attempt/'policy_failure.json').exists() and not (attempt/'result.json').exists():
            if failure.exists():
                detail = read(failure)
                if detail.get('reason') not in POLICY_FAILURES and detail.get('retryable') is True:
                    continue
            elif interrupted_request(attempt):
                detail = dict(utc=utc(), error='InterruptedRequest', retryable=True,
                              reason='network', recovered_from_logs=True)
                start, end = failure_times(attempt, detail)
                if start is not None:
                    detail['start'] = start
                if end is not None:
                    detail['end'] = end
                save(failure, detail)
                continue
        save(out/'halt.json', dict(reason='manual_review', attempt=str(attempt)))
        return False
    return len(attempts) < EPISODE_ATTEMPTS


def register(run, out, ids, files):
    selected = read(SELECTION)
    if digest(BASE) != 'c30ba8de073edb3c679b86c7a350e21f5e01827dcd42ba13792507cbecf3f65e':
        raise RuntimeError('Original R2 comparison has changed')
    original = read(BASE)
    with gzip.open(resource_root()/'assets/StreamVLN/opennav100/rand100.json.gz', 'rt') as f:
        dataset = json.load(f)['episodes']
    if not (len(ids) == len(set(ids)) == len(dataset) == 100 and
            set(ids) == set(original['episodes']) == {str(e['episode_id']) for e in dataset} and
            (original['seed'], original['budget'], original['expert']) == (100, 500, 'streamvln')):
        raise ValueError('OpenNav-100 cohort mismatch')
    for e in dataset:
        reference = original['episodes'][str(e['episode_id'])]
        if reference['instruction'] != hashlib.sha256(e['instruction']['instruction_text'].encode()).hexdigest():
            raise ValueError('Instruction mismatch')
    files += [SCRIPT, BASE, run/'episodes.txt']
    freeze(out, files, dict(ids=ids, expert='streamvln', benchmark='opennav100', seed=100,
                            monitor='MDW fixed10 async, STOP barrier', supervisor_seed=2,
                            controller=selected['version'], stage1='V1', network='direct',
                            recovery=selected['recovery'], budget=500, max_interventions=3))


def run_worker(args, run, out, ids, *, prepare=register):
    policy, systems, files = configuration()
    prepare(run, out, ids, files)
    key = sys.stdin.readline().strip()
    if not key:
        raise RuntimeError('Missing key in worker pipe')
    agent = SolAgent(key, policy)
    work = out/'workers'/args.worker
    cfg = SimpleNamespace(mode='online', budget=500, seed=100, max_interventions=3)
    with resident(args, ids, work, seed=cfg.seed, budget=cfg.budget) as (world, expert, update):
        with resident_mdw(args.qwen_gpu, work, systems) as local:
            for eid in ids:
                folder = out/'episodes'/eid
                with claim(folder) as available:
                    if not available:
                        continue
                    if (out/'halt.json').exists():
                        return
                    if not can_attempt(out, folder):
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
                        if row['episode_id'] != eid or row['seed'] != cfg.seed or row['expert'] != args.expert:
                            raise RuntimeError('Unexpected scored identity')
                        save(folder/'scored.json', dict(result=row, worker=args.worker, started=start,
                                                        finished=time.time(), attempt=attempt.name))
                        print(utc(), 'scored', eid, row['steps'], row['takeovers'], flush=True)
                    except Exception as exc:
                        detail = dict(utc=utc(), error=type(exc).__name__, start=start, end=time.time(),
                                      worker=args.worker, frame=episode.trace.frame if episode is not None else None)
                        msg = str(exc)
                        if 'HTTP ' in msg:
                            detail['http'] = msg.split('HTTP ', 1)[1][:3]
                        if record_interruption(out, attempt, exc, detail):
                            print(utc(), 'network interruption', eid, detail['error'], detail.get('http'), flush=True)
                            continue
                        raise


def check_native_budget(native):
    # These mixed-expert exports used 200 steps for ASENA only. Their imported
    # native.json files mistakenly declare 500. Preserve the historical files.
    if native.get('expert') == 'asenavln' and native.get('source') in {
        'experiments/deviation_progress/rxr500/run_20261217_memory_04/rxr_pairs.csv',
        'experiments/deviation_progress/rxr500/run_20261218_m192_de_01/M192_DE_cases.csv',
    }:
        raise ValueError('Historical ASENA RxR baseline used 200 steps, not 500')
    if native.get('budget') != HABITAT_STEP_LIMIT:
        raise ValueError(f'Expected a {HABITAT_STEP_LIMIT}-step native baseline')


def report(run, out, ids):
    native = read(BASE)
    check_native_budget(native)
    reference = native['episodes']
    scores, active, failures, blocked, policy_failures = [], [], [], [], []
    for folder in (out/'episodes').iterdir():
        eid = folder.name
        if eid not in reference:
            raise RuntimeError('Unknown episode ' + eid)
        failed = sorted(folder.glob('attempt-*/failure.json'))
        for path in failed:
            detail = read(path)
            if detail.get('reason') in POLICY_FAILURES:
                raise ValueError('Historical policy failure recorded as a technical interruption: ' + eid)
            target = blocked if detail.get('retryable') is False else failures
            target.append(dict(episode=eid, **detail))
        if not (folder/'scored.json').is_file():
            for path in folder.glob('attempt-*/start.json'):
                if not (path.parent/'failure.json').exists():
                    item = read(path)
                    if Path('/proc', str(item['pid'])).exists():
                        active.append(dict(episode=eid, elapsed=round(time.time()-item['start'], 1), **item))
            continue
        done = read(folder/'scored.json')
        x, b = done['result'], reference[eid]
        failure = x.get('policy_failure')
        if failure is not None or x.get('stop_reason') == 'policy_failure':
            if (failure not in POLICY_FAILURES or x.get('stop_reason') != 'policy_failure'
                    or x['success'] != 0 or x['spl'] != 0):
                raise RuntimeError('Invalid policy failure score for episode ' + eid)
            policy_failures.append(dict(episode=eid, reason=failure, frame=x['steps']))
        minimum = 0 if failure else 1
        if x.get('budget') != native['budget'] or not minimum <= x['steps'] <= native['budget']:
            raise RuntimeError('Invalid recovery action budget for episode ' + eid)
        if (x['seed'] != 100 or eid != x['episode_id'] or b['scene'] != x['scene'] or
                b['instruction'] != hashlib.sha256(x['instruction'].encode()).hexdigest()):
            raise RuntimeError('Pairing mismatch ' + eid)
        moves = [len(d['moves']) for d in x['decisions'] if d['option'] != 'A']
        starts = [d['takeover_seconds'] for d in x['decisions'] if 'takeover_seconds' in d]
        if len(moves) != x['takeovers'] or sum(moves) != x['external_moves']:
            raise RuntimeError('Intervention accounting mismatch ' + eid)
        scores.append(dict(episode=eid, seed=100, before=b['success'], base_spl=b['spl'],
                           success=x['success'], spl=x['spl'], steps=x['steps'], alarms=len(x['decisions']),
                           takeovers=len(moves), moves_each=' '.join(map(str,moves)), moves=sum(moves),
                           first_takeover_to_score_s=round(x['seconds']-starts[0],3) if starts else '',
                           strategies=' '.join(d['strategy'] or ('failed' if d.get('policy_failure') else
                                                'budget_fallback' if d.get('budget_fallback') else 'release')
                                               for d in x['decisions']),
                           budget_fallback=' '.join(d['budget_fallback'] for d in x['decisions']
                                                    if d.get('budget_fallback')),
                           policy_failure=failure or '',
                           delay_steps=' '.join(str(d['effective_at']-d['observed_at']) for d in x['decisions']),
                           sol_full_success='NA', sol_full_spl='NA', sol_full_moves='NA', sol_full_s='NA',
                           elapsed_s=round(x['seconds'],3), worker=done['worker'], attempt=done['attempt']))
    scores.sort(key=lambda row: ids.index(row['episode']))
    n = len(scores)
    if scores:
        tmp = run/'.paired.tmp'
        with tmp.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(scores[0]))
            writer.writeheader()
            writer.writerows(scores)
        tmp.replace(run/'paired.csv')
    def stats(success, spl):
        wins = sum(r[success] for r in scores)
        return dict(success=wins, sr=wins/n if n else None,
                    spl=sum(r[spl] for r in scores)/n if n else None)
    result = dict(utc=utc(), scored=n, total=len(ids), baseline=stats('before','base_spl'),
                  recovery=stats('success','spl'), rescued=sum(r['success']>r['before'] for r in scores),
                  harmed=sum(r['success']<r['before'] for r in scores), in_progress=active,
                  technical_interruptions=failures, blocked_interruptions=blocked, policy_failures=policy_failures,
                  takeovers=sum(r['takeovers'] for r in scores),
                  external_moves=sum(r['moves'] for r in scores))
    save(run/'summary.json', result)
    return result


def idle_cards():
    def query(target, fields):
        text = subprocess.check_output(['nvidia-smi', '--query-'+target+'='+fields,
                                        '--format=csv,noheader,nounits'], text=True, timeout=20)
        return [list(map(str.strip, row.split(','))) for row in text.splitlines() if row.strip()]
    busy = {row[0] for row in query('compute-apps','gpu_uuid,pid')}
    return {int(i): (uuid, int(free)) for i, uuid, free, util in
            query('gpu','index,uuid,memory.free,utilization.gpu')
            if uuid not in busy and int(util)<10 and int(free)>=28000}


def dispatch(args, run, out, ids, key, *, script=SCRIPT, gpu_pool=None, poll_s=15):
    workers, previous, errors = {}, {}, 0
    stalled, last_scored = 0, None
    begin = time.time()
    last = None
    try:
        while True:
            for tag, (proc, nav, qwen) in list(workers.items()):
                if proc.poll() is not None:
                    del workers[tag]
                    if proc.returncode:
                        errors += 1
                        stalled += 1
                    print(utc(), tag, 'exit', proc.returncode, flush=True)
            result = report(run, out, ids)
            if last_scored is not None and result['scored'] > last_scored:
                stalled = 0
            last_scored = result['scored']
            done = result['scored'] == len(ids)
            cards = idle_cards()
            if gpu_pool is not None:
                cards = {i: card for i, card in cards.items() if i in gpu_pool}
            used = {i for _,n,q in workers.values() for i in (n,q)}
            ready = [i for i in cards if i not in used and i in previous and previous[i][0]==cards[i][0]]
            previous = cards
            halted = (out/'halt.json').exists() or stalled >= MAX_STALLED_EXITS
            failures = Counter(e['episode'] for e in result['technical_interruptions'])
            exhausted = {eid for eid,n in failures.items() if n >= EPISODE_ATTEMPTS
                         and not (out/'episodes'/eid/'scored.json').exists()}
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
                    env = model_environment(args.expert, nav)
                    env['CUDA_VISIBLE_DEVICES'] = cards[nav][0]
                    env.pop('RECOVERY_API_KEY', None)
                    cmd = [str(model_python(args.expert)), '-Bu', str(script), '--run', str(run),
                           '--worker', tag, '--gpu', str(nav), '--qwen-gpu', str(qwen)]
                    with (dest/'worker.log').open('xb') as log:
                        proc = subprocess.Popen(cmd, env=env, cwd=model_root(args.expert), stdin=subprocess.PIPE,
                                                stdout=log, stderr=subprocess.STDOUT, text=True)
                    workers[tag] = (proc, nav, qwen)
                    proc.stdin.write(key+'\n')
                    proc.stdin.close()
                    phase = 'running'
                    print(utc(), 'launch', tag, 'pid', proc.pid, flush=True)
            status = dict(utc=utc(), started=begin, elapsed=round(time.time()-begin,2), pid=os.getpid(),
                          phase=phase, idle=sorted(cards), scored=result['scored'],
                          active={k:v[0].pid for k,v in workers.items()}, worker_errors=errors,
                          stalled_exits=stalled, exhausted=sorted(exhausted))
            save(out/'status.json', status)
            short = (phase, result['scored'], tuple(status['idle']), tuple(workers))
            if short != last:
                print(utc(), short, flush=True)
                last=short
            if phase in ('complete', 'interrupted'):
                return int(not done)
            time.sleep(poll_s if not done else 2)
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
    p.add_argument('--pairs', type=int, default=1)
    p.add_argument('--worker', help=argparse.SUPPRESS)
    p.add_argument('--gpu', type=int, help=argparse.SUPPRESS)
    p.add_argument('--qwen-gpu', type=int, help=argparse.SUPPRESS)
    args=p.parse_args()
    args.expert='streamvln'
    signal.signal(signal.SIGTERM, terminate)
    run=args.run.resolve()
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
        if report(run, out, ids)['scored']==len(ids):
            print('All episodes are already scored')
            return 0
        key=os.environ.pop('RECOVERY_API_KEY', '') or getpass('Codebot key (hidden): ').strip()
        if not key:
            raise SystemExit('Missing Codebot credential')
        return dispatch(args, run, out, ids, key)


if __name__ == '__main__':
    sys.exit(main())
