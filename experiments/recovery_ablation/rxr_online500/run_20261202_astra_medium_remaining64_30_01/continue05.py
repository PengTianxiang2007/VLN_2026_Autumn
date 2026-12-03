"""Adopt this cohort's live rollouts, then refill at most 5 slots using the frozen worker."""
from collections import deque
import argparse
import fcntl
import os
from pathlib import Path
import select
import signal
import time

from scripts import run_rxr_paired_checkpoint_recovery as batch

HERE = Path(__file__).resolve().parent
OUT = batch.ROOT / 'outputs' / HERE.relative_to(batch.ROOT / 'experiments')
DRIVER = OUT.parent / 'run_20261202_astra_medium_remaining76_01/source/scripts/run_rxr_paired_checkpoint_recovery.py'
SLOTS = 5
read, save = batch.robot.read, batch.robot.save


def argv(pid):
    try:
        return Path(f'/proc/{pid}/cmdline').read_bytes().decode().strip('\0').split('\0')
    except FileNotFoundError:
        return []


class LiveWorker:
    """The original supervisor owns waitpid; pidfd signals completion after exit."""
    def __init__(self, pid, folder):
        self.pid = pid
        self.fd = os.pidfd_open(pid)
        self.folder = folder

    def poll(self):
        if not select.select([self.fd], [], [], 0)[0]:
            return None
        return 0 if (self.folder / 'result.json').is_file() else 1

    def terminate(self):
        if self.poll() is None:
            signal.pidfd_send_signal(self.fd, signal.SIGTERM)

    def wait(self):
        select.select([self.fd], [], [])

    def progress(self):
        calls = self.folder / 'calls.jsonl'
        marker = calls if calls.is_file() else self.folder / 'placement.json'
        return (marker.stat().st_mtime if marker.exists() else time.time(), -self.pid)



def run(resume_interrupted=False):
    record = OUT / ('concurrency_05_resumed.json' if resume_interrupted else 'concurrency_05.json')
    status = read(OUT / 'status.json')
    old = status['supervisor']
    expected = [str(DRIVER), 'supervise', str(OUT)]
    old_fd = None
    children = {}
    paused = False
    if argv(old)[-3:] == expected:
        old_fd = os.pidfd_open(old)
    elif status['phase'] == 'running':
        raise RuntimeError('Could not identify the previous supervisor')

    def restore(pending, scores, running):
        nonlocal paused
        if old_fd is not None:
            signal.pidfd_send_signal(old_fd, signal.SIGSTOP)
            paused = True
            while Path(f'/proc/{old}/stat').read_text().split(') ')[1][0] != 'T':
                time.sleep(.02)
            for token in Path(f'/proc/{old}/task/{old}/children').read_text().split():
                pid = int(token)
                args = argv(pid)
                if not args:  # An exited child remains waitable by the first supervisor.
                    continue
                folder = Path(args[-1])
                if args[-3:-1] != [str(DRIVER), 'worker'] or folder.parent.parent != OUT / 'full':
                    raise RuntimeError(f'Unexpected child of the cohort supervisor: {pid}')
                children[folder.parent.name] = LiveWorker(pid, folder)
        live = sorted((p for p in children.values() if p.poll() is None),
                      key=LiveWorker.progress, reverse=True)
        kept = [p for p in live if time.time() - p.progress()[0] < 300][:SLOTS]
        released = [p for p in live if p not in kept]
        for p in released:
            p.terminate()
        for p in released:
            p.wait()
        for p in kept:
            running['full', p.folder.parent.name] = (p, 1, p.folder)
        queue = deque()
        for row in read(OUT / 'manifest.json')['cases']:
            case = row['case']
            base = OUT / 'full' / case
            if ('full', case) in running:
                continue
            score = base / 'score.json'
            if not score.exists():
                result = next(iter(sorted(base.glob('attempt_*/result.json'))), None)
                if result is not None:
                    save(score, dict(read(result), attempt=int(result.parent.name.split('_')[-1])))
            if score.exists():
                data = read(score)
                assert str(data['episode_id']) == str(row['episode_id'])
                scores['full'][case] = data
            else:
                queue.append((case, 1))
        pending['full'] = queue
        save(record, dict(utc=batch.pilot.stamp(), slots=SLOTS, original_supervisor=old,
             continued=[p.folder.parent.name for p in kept], released=[p.folder.parent.name for p in released],
             scored_at_switch=len(scores['full']), pending_at_switch=len(queue)))
        # The sleeping old supervisor can only reap its children. Retire it once those rollouts exit.
        if paused:
            reaper = os.fork()
            if reaper == 0:
                try:
                    for p in children.values():
                        p.wait()
                    signal.pidfd_send_signal(old_fd, signal.SIGKILL)
                finally:
                    os._exit(0)

    try:
        batch.schedule(OUT, slots=SLOTS, restore=restore, worker_script=DRIVER)
    except BaseException:
        if paused and not record.exists():
            signal.pidfd_send_signal(old_fd, signal.SIGCONT)
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume-interrupted', action='store_true')
    args = parser.parse_args()
    with (OUT / 'concurrency_05.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.resume_interrupted:
            assert read(OUT / 'status.json')['phase'] == 'interrupted'
            for proc in Path('/proc').glob('[0-9]*/cmdline'):
                cmd = argv(int(proc.parent.name))
                if cmd[-3:-1] in ([str(DRIVER), 'worker'], [str(DRIVER), 'supervise']):
                    raise RuntimeError('A previous cohort worker or supervisor is still running')
        elif (OUT / 'concurrency_05.json').exists():
            raise SystemExit('The 5-slot handover has already been recorded')
        run(args.resume_interrupted)
