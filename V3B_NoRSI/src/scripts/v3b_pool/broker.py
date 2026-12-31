"""One coordinator per evaluation. Local RPC uses a private, ephemeral Unix directory."""
from collections import Counter, defaultdict
from contextlib import contextmanager
import json
from multiprocessing.managers import BaseManager
from pathlib import Path
from threading import Condition, Thread
import time

MAX_CODEX = 10
MAX_PAIRS = 4
QUIET_SECONDS = 300


@contextmanager
def publish(directory, name, instance):
    class Local(BaseManager):
        pass
    Local.register('service', callable=lambda: instance)
    manager = Local(address=str(directory/name), authkey=(directory/'key').read_bytes())
    server = manager.get_server()
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield
    finally:
        if hasattr(server, 'stop_event'):
            server.stop_event.set()
        server.listener.close()


def connect(directory, name):
    class Local(BaseManager):
        pass
    Local.register('service')
    manager = Local(address=str(directory/name), authkey=(directory/'key').read_bytes())
    manager.connect()
    return manager.service()


class Broker:
    """The owner of a world stays fixed. Only its exclusive native session migrates."""

    def __init__(self, dest):
        self.dest = Path(dest)
        self.cv = Condition()
        self.groups, self.lanes, self.leases = {}, {}, {}
        self.retiring = set()
        self.queue = defaultdict(list)
        self.active, self.waiting = {}, []
        self.limit, self.peak = MAX_CODEX, 0
        self.throttled = self.cooldown = self.last_change = 0
        self.counts = Counter()
        self.timing = defaultdict(lambda: [0, 0., 0])
        self.episodes = {}

    def _record(self, event, lane=None, **fields):
        n = len(self.active)
        row = dict(utc=time.strftime('%FT%TZ', time.gmtime()), event=event,
                   lane=lane, episode=self.episodes.get(lane), concurrent=n, cap=self.limit, **fields)
        self.counts[event] += 1
        with (self.dest/'scheduling.jsonl').open('a') as f:
            f.write(json.dumps(row)+'\n')
        timings = {k:dict(turns=count, mean_s=round(seconds/count, 3), tool_calls=calls,
                          s_per_exchange=round(seconds/(calls+count), 3))
                   for k,(count,seconds,calls) in self.timing.items()}
        state = dict(utc=row['utc'], active=n, peak=self.peak, cap=self.limit,
                     queued=len(self.waiting), rate_signals=self.throttled,
                     active_stages=self.active, residents=self.groups, leases=self.leases,
                     recovery_queue=[l for q in self.queue.values() for p,l in q if p==0],
                     counts=dict(self.counts), by_concurrency_and_stage=timings)
        tmp = self.dest/'.concurrency.tmp'
        tmp.write_text(json.dumps(state, indent=1)+'\n')
        tmp.replace(self.dest/'concurrency.json')

    def join(self, tag, group):
        with self.cv:
            if tag in self.groups or len(self.groups) >= MAX_PAIRS:
                raise RuntimeError('Invalid resident registration')
            # Two drivers per resident, plus two spare worlds across the whole pool.
            count = 2 + int(sum(len(v)-2 for v in self.lanes.values()) < MAX_CODEX-2*MAX_PAIRS)
            self.groups[tag] = group
            self.lanes[tag] = [tag+'.'+str(i) for i in range(count)]
            self._record('resident_ready', resident=tag, group=group)
            self.cv.notify_all()
            return self.lanes[tag][:]

    def _group(self, lane):
        tag = lane.rsplit('.', 1)[0]
        if lane not in self.lanes.get(tag, ()):
            raise RuntimeError('Disconnected episode lane')
        return self.groups[tag]

    def acquire(self, lane, eid, resume):
        with self.cv:
            group = self._group(lane)
            if lane in self.leases.values():
                raise RuntimeError('Duplicate navigation lease')
            self.episodes[lane] = eid
            q = self.queue[group]
            entry = (0 if resume else 1, lane)
            q.append(entry)
            q.sort(key=lambda item:item[0])  # Stable FIFO within a priority.
            self.cv.notify_all()
            start = time.monotonic()
            try:
                self._record('handback_queued' if resume else 'new_queued', lane)
                while True:
                    self._group(lane)
                    free = [tag for tag,g in self.groups.items() if g==group
                            and tag not in self.leases and tag not in self.retiring]
                    if free and q[0]==entry:
                        tag = free[0]
                        self.leases[tag] = lane
                        q.remove(entry)
                        self._record('resume' if resume else 'start', lane, resident=tag,
                                     queued_s=round(time.monotonic()-start,3))
                        return tag
                    self.cv.wait()
            finally:
                if entry in q:
                    q.remove(entry)
                self.cv.notify_all()

    def release(self, lane, tag, recovery):
        with self.cv:
            if self.leases.get(tag) != lane:
                raise RuntimeError('Stale session release')
            del self.leases[tag]
            self._record('yield_for_recovery' if recovery else 'finish_leg', lane, resident=tag)
            self.cv.notify_all()

    def enter(self, lane):
        with self.cv:
            if lane in self.active or lane in self.waiting:
                raise RuntimeError('Duplicate Codex permit')
            self.waiting.append(lane)
            try:
                while True:
                    self._group(lane)
                    now = time.monotonic()
                    if self.waiting[0]==lane and len(self.active)<self.limit and now>=self.cooldown:
                        self.waiting.pop(0)
                        self.active[lane] = 'review'
                        self.peak = max(self.peak, len(self.active))
                        self._record('codex_start', lane)
                        self.cv.notify_all()
                        return
                    self.cv.wait(timeout=max(.1,self.cooldown-now) if self.cooldown>now else None)
            finally:
                if lane in self.waiting:
                    self.waiting.remove(lane)
                self.cv.notify_all()

    def stage(self, lane, stage):
        with self.cv:
            if lane not in self.active:
                raise RuntimeError('No Codex permit')
            self.active[lane] = stage
            return len(self.active)

    def turn(self, lane, stage, concurrency, elapsed, calls):
        with self.cv:
            data = self.timing[f'{concurrency}/{stage}']
            data[0] += 1
            data[1] += elapsed
            data[2] += calls
            if self.limit<MAX_CODEX and time.monotonic()-self.last_change>=QUIET_SECONDS:
                self.limit += 1
                self.last_change = time.monotonic()
                self.cv.notify_all()
            self._record('turn', lane, stage=stage, start_concurrency=concurrency,
                         seconds=round(elapsed,3), calls=calls)

    def throttle(self, lane, reason):
        with self.cv:
            now = time.monotonic()
            self.throttled += 1
            if now>=self.cooldown:
                self.limit = max(1, min(self.limit, len(self.active))//2)
            self.last_change = now
            self.cooldown = now+60
            self._record('rate_limit', lane, reason=reason, stage=self.active.get(lane))
            self.cv.notify_all()

    def leave(self, lane):
        with self.cv:
            if self.active.pop(lane, None) is not None:
                self._record('codex_stop', lane)
            self.cv.notify_all()

    def _forget(self, lane):
        for tag, holder in list(self.leases.items()):
            if holder==lane:
                del self.leases[tag]
        self.active.pop(lane, None)
        self.episodes.pop(lane, None)
        self.waiting[:] = [i for i in self.waiting if i!=lane]
        for q in self.queue.values():
            q[:] = [i for i in q if i[1]!=lane]

    def lane_exit(self, lane):
        with self.cv:
            self._forget(lane)
            tag = lane.rsplit('.', 1)[0]
            if lane in self.lanes.get(tag, ()):
                self.lanes[tag].remove(lane)
            self.cv.notify_all()

    def retire(self, tag, crashed=False):
        with self.cv:
            if tag not in self.groups:
                return
            self.retiring.add(tag)
            for lane in self.lanes[tag]:
                self._forget(lane)
            self.cv.notify_all()
            # Another world's handback can still be using this expert.
            while tag in self.leases and not crashed:
                self.cv.wait()
            self.leases.pop(tag, None)
            self.retiring.discard(tag)
            self.lanes.pop(tag, None)
            self.groups.pop(tag, None)
            self._record('resident_lost' if crashed else 'resident_exit', resident=tag)
            self.cv.notify_all()
