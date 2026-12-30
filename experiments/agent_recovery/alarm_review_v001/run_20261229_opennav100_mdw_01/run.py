"""One isolated Codebot Responses session per recording with a first alarm."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
import fcntl
from getpass import getpass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from common import ROOT, HERE, OUT, MODEL, EFFORT, utc, save, read, digest
from core.evo_recovery.alarm_review import AlarmReview, SYSTEM, TOOLS
from core.recovery_responses import ResponsesTools
from core.rsi_harness import run_tools

ENDPOINT = 'https://codebot.one/v1/responses'
LIMIT = 12


def freeze(workers):
    files = [HERE/n for n in ('common.py','prepare_run.py','run.py')]
    files += [ROOT/'core'/n for n in ('recovery_responses.py','rsi_harness.py','recovery_harness.py')]
    files += [ROOT/'core/evo_recovery'/n for n in (
        'alarm_review.py','m192_memory.py','route_review_interval.py','structured.py',
        'route_review_stop.py','simple.py')]
    paths = {str(p.relative_to(ROOT)):digest(p) for p in files}
    policy = dict(model=MODEL, effort=EFFORT, endpoint=ENDPOINT, system=SYSTEM,
                  tools=TOOLS, max_calls=LIMIT, manifest=digest(OUT/'manifest.json'), sources=paths)
    if (OUT/'policy.json').exists():
        if read(OUT/'policy.json') != policy:
            raise ValueError('Frozen run has changed')
        return
    for p in files:
        dest = OUT/'source'/p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dest)
    save(OUT/'policy.json',policy)
    save(HERE/'launch.json',dict(utc=utc(), base=subprocess.check_output(
        ['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(), workers=workers,
        policy=digest(OUT/'policy.json'), **{k:v for k,v in policy.items() if k not in ('tools','system')}))


def case(item, key, proxy):
    tag = item['tag']
    dest = OUT/'episodes'/tag
    if (dest/'decision.json').exists():
        return read(dest/'decision.json')
    if 'frame' not in item:
        record = dict(tag=tag, status='no_alarm', calls=0)
        save(dest/'decision.json',record)
        return record
    path = OUT/'snapshots'/(tag+'.json')
    if digest(path) != item['snapshot']:
        raise ValueError('Changed snapshot')
    bank = read(path)
    review = AlarmReview(bank, lambda i:ROOT/item['capture']/f'{i:04d}.png')
    state, images = review.initial()
    record = dict(tag=tag, frame=review.frame, stop=bank['proposed_stop'], snapshot=item['snapshot'])
    trial = dest/f'try-{time.time_ns()}'
    save(trial/'initial.json',dict(**record, images=[label for label,_ in images], utc=utc()))
    start = time.monotonic()
    transport = ResponsesTools(ENDPOINT, timeout=300, sequential=True)
    try:
        n = run_tools(trial, json.dumps(state, ensure_ascii=False, separators=(',',':')),
                      TOOLS, review.dispatch, lambda:review.result is not None,
                      key=key, model=MODEL, effort=EFFORT, backend='codebot_responses',
                      transport=transport, service_tier=None, first_tool_timeout_s=300,
                      next_tool_timeout_s=300, finish_on_done=True, https_proxy=proxy,
                      instructions=SYSTEM, initial_images=images, max_calls=LIMIT)
    except Exception as exc:
        # Never persist HTTP bodies, headers or proxy URLs in failure logs.
        msg = str(exc)
        reason = type(exc).__name__
        if msg.startswith('Responses HTTP '):
            reason += ' '+msg.partition(':')[0]
        elif msg.startswith(('Unexpected Responses','Tool budget','Agent ended','Responses returned')):
            reason += ' '+msg[:110].replace(key, '[redacted]')
        save(trial/'failure.json', dict(utc=utc(), reason=reason, seconds=round(time.monotonic()-start,3)))
        return dict(tag=tag,status='technical',error=reason)
    record.update(status='reviewed', calls=n, result=review.result, seen=sorted(review.seen),
                  trial=trial.name, utc=utc(), seconds=round(time.monotonic()-start,3))
    save(dest/'decision.json',record)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=6)
    workers = parser.parse_args().workers
    os.umask(0o077)
    proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
    if not proxy:
        raise SystemExit('Source dove-proxy/proxy-on.sh first')
    lock = (OUT/'queue.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    entries = read(OUT/'manifest.json')['entries']
    assert len(entries) == len({e['tag'] for e in entries}) == 200
    freeze(workers)
    jobs, counts = [], Counter()
    for entry in entries:
        dest=OUT/'episodes'/entry['tag']/'decision.json'
        if dest.exists() or 'frame' not in entry:
            counts[case(entry, None, None)['status']]+=1
        else:
            jobs.append(entry)
    def report(**extra):
        data = dict(utc=utc(), pid=os.getpid(), workers=workers, counts=dict(counts), **extra)
        save(OUT/'status.json',data)
        print(json.dumps(data),flush=True)
    if not jobs:
        report(phase='complete')
        return
    report(phase='ready', pending=len(jobs))
    key = getpass('Codebot key (hidden): ') if sys.stdin.isatty() else sys.stdin.readline().strip()
    if not key.strip():
        raise SystemExit('Empty input')
    # The first request is itself scored, never a separate pilot or tuning example.
    result = case(jobs[0], key, proxy)
    counts[result['status']] += 1
    if result['status'] != 'reviewed':
        report(phase='blocked', error=result['error'], tag=result['tag'])
        return 1
    report(phase='running',tag=result['tag'])
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(case, item, key, proxy) for item in jobs[1:]]
        for future in as_completed(futures):
            result = future.result()
            counts[result['status']] += 1
            report(phase='running',tag=result['tag'],error=result.get('error'))
    report(phase='incomplete' if counts['technical'] else 'complete')
    return int(bool(counts['technical']))


if __name__ == '__main__':
    sys.exit(main())
