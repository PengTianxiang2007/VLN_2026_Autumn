"""Overlap native navigation with MDW. Apply recovery to the real pause frame."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
from time import perf_counter

from . import alarm_review_once as v1
from .alarm_review import AlarmReview
from .branch_episode import BranchEpisode, MDWMonitor, ReviewGate
from .branch_recovery import alarm_snapshot
from .m192_memory import junctions
from .memory import save


class ParallelMDW(MDWMonitor):
    """One ordered writer. The foreground alone can advance the physical world."""

    def __init__(self, trace, instruction, ask):
        super().__init__(trace, instruction, ask)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='mdw')
        self.pending = None

    def _submit(self, stop):
        if self.pending is not None:
            raise RuntimeError('Overlapping memory writers')
        view = copy(self)
        view.actions = self.actions.copy()
        view.trace = copy(self.trace)
        view.trace.rows = self.trace.rows.copy()
        view.memory = deepcopy(self.memory)
        rows = view.memory['spatiotemporal']
        start, end = rows[-1]['end'] if rows else 0, view.trace.frame
        self.trace.event('review_start', start=start, end=end, stop=stop)

        def read():
            row = view._review(start, end, stop)
            return view.memory, row, perf_counter()

        self.pending = self.pool.submit(read)

    def _collect(self, barrier=None):
        if self.pending is None or (not barrier and not self.pending.done()):
            return []
        future, self.pending = self.pending, None
        started = perf_counter()
        self.memory, row, finished = future.result()
        now = perf_counter()
        row.update(observed_at=row['end'], decided_at=self.trace.frame, during_recovery=False)
        self.trace.event('review', **row, finished_s=finished-self.trace.start,
                         barrier=barrier, wait_s=max(0., finished-started), collected_s=now-self.trace.start)
        return [row] if row['alarm'] else []

    def check(self, plan, *, force=False):
        if force:
            raise ValueError('Parallel MDW requires native checkpoints')
        stop = plan['actions'][0] == 'stop'
        due = self._due(stop)
        # Never let a second window overtake the first. Poll even on queued native actions.
        alerts = self._collect(('next_stop' if stop else 'next_window') if due else None)
        if due:
            self._submit(stop)
            # A STOP must be judged before it is committed. If a previous alarm has just
            # arrived, finish the due window too, before sampling the recovery context.
            if stop or alerts:
                alerts.extend(self._collect('next_stop' if stop else 'before_recovery'))
                if stop:
                    self.origin = self.trace.frame
        return alerts

    def moved(self, action):
        if self.pending is not None:
            raise RuntimeError('Recovery cannot move during an outstanding review')
        return super().moved(action)

    def close(self):
        try:
            self._collect('terminal')
            super().close()
        finally:
            self.pool.shutdown(wait=True)


class DelayedReview(AlarmReview):
    """Preserve the actual alarm and any later observations without relabelling MDW rows."""

    def __init__(self, snapshot, image):
        self.memory, self.frame = snapshot['memory'], snapshot['frame']
        self.progress = self.memory['progress']
        self.rows = self.memory['spatiotemporal']
        self.forks = {f['at']: f for f in junctions(self.memory)}
        self.image, self.seen, self.result = image, set(), None
        self.moves = ''.join(row['executed'] for row in self.rows)
        self.moves += self.memory.get('unreviewed', {}).get('executed', '')
        if len(self.moves) != self.frame or not any(
                r['alarm'] and r['end'] == snapshot['alarm_frame'] for r in self.rows):
            raise ValueError('Missing triggering alarm or misaligned action prefix')
        self.state, _ = self.initial()
        self.state.update(alarm_frame=snapshot['alarm_frame'], proposed_stop=snapshot['proposed_stop'])
        self.frames = v1.select_frames(self)
        self.seen = {i for i, _ in self.frames}


class ParallelGate(ReviewGate):
    def lock(self, plan, reviews):
        t = self.monitor.trace
        alarm = reviews[-1]['observed_at']
        if alarm == t.frame:
            return super().lock(plan, reviews)
        self.count += 1
        folder = t.root / f'alarm-{self.count:03d}'
        folder.mkdir()
        snap = alarm_snapshot(self.monitor, plan['actions'][0] == 'stop')
        snap['alarm_frame'] = alarm
        bank = snap['memory']
        end = bank['spatiotemporal'][-1]['end']
        if end < t.frame:
            bank['unreviewed'] = dict(start=end, end=t.frame, executed=''.join(
                r['executed'][0].upper() for r in t.rows[end+1:]))
        save(folder/'snapshot.json', snap)
        review = DelayedReview(snap, t.image)
        verdict = self.agent.review(review, t)
        if verdict not in v1.VERDICTS:
            raise RuntimeError('No valid V1 verdict')
        save(folder/'review.json', dict(verdict=verdict, frames=review.frames))
        return dict(verdict=verdict, folder=folder, review=review)


class ParallelBranchEpisode(BranchEpisode):
    """Same V1 gate, recovery loop, handoff and budget as the provisional controller."""

    def _monitor(self, restored=None):
        self.monitor = ParallelMDW(self.trace, self.world.instruction, self.local)
        self.control = ParallelGate(self.monitor, self.strong)
