"""Overlap motion with one M192 review at a time. Resolve STOP before acting."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from time import perf_counter

from .m192_control import Recovery, RecoveryEpisode
from .m192_memory import history
from .m192_online import LiveMonitor
from .memory import save


class AsyncMonitor(LiveMonitor):
    def __init__(self, trace, instruction, ask, *, checkpoints=None):
        super().__init__(trace, instruction, ask, checkpoints=checkpoints)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = None

    def poll(self, barrier=None):
        if self.pending is None:
            return
        waiting = not self.pending.done()
        if waiting and not barrier:
            return
        future, self.pending = self.pending, None
        before = perf_counter()
        row, finished = future.result()
        now = perf_counter()
        frame = self.trace.frame
        review = dict(row, observed_at=row['end'], decided_at=frame, during_recovery=False)
        self.trace.event('review', **review, finished_s=finished-self.trace.start,
                         barrier=barrier if waiting else None, wait_s=now-before if waiting else 0.)
        if row['alarm'] and not row['stop']:
            self.trace.event('alarm_pause', observed_at=row['end'], frame=frame,
                             resume='native' if self.trace.left and
                             self.trace.rows[-1]['executed'] != 'stop' else 'terminal')
        return review

    def check(self, plan, *, force=False):
        if force:
            raise ValueError('Only native checkpoints are supported')
        self.poll()
        t = self.trace.frame
        stop = plan['actions'][0] == 'stop'
        if self._due(stop):
            self.poll('next_stop' if stop else 'next_window')
            # Only the worker touches memory until poll joins it. Freeze the
            # action prefix and image bounds, sharing Trace's locked event sink.
            view = copy(self)
            view.actions = self.actions.copy()
            view.trace = copy(self.trace)
            view.trace.rows = self.trace.rows.copy()
            timeline = history(self.memory)
            start = timeline[-1]['end'] if timeline else 0
            self.trace.event('review_start', start=start, end=t, stop=stop)

            def review():
                return view._review(start, t, stop), perf_counter()

            self.pending = self.pool.submit(review)
            if stop:
                # Join this proposal's entire review (including any approach
                # question), independently of the previous motion window.
                current = self.poll('next_stop')
                if not current['stop'] or current['end'] != t:
                    raise RuntimeError('STOP review does not match the pending proposal')
                self.origin = t
                return [current] if current['alarm'] else []
        self.poll()
        return []

    def close(self):
        try:
            self.poll('terminal')
            super().close()
        finally:
            self.pool.shutdown(wait=True)


class AsyncEpisode(RecoveryEpisode):
    """Motion alarms are observational. An alarming STOP can enter Recovery."""
    version = 'M192-async-stop-v2'

    def __init__(self, *args, checkpoints=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.checkpoints = checkpoints

    def _monitor(self, restored=None):
        if self.cfg.mode != 'online':
            raise ValueError('Asynchronous reviews require online mode')
        self.monitor = AsyncMonitor(self.trace, self.world.instruction.strip(), self.local,
                                    checkpoints=self.checkpoints)
        if self.cfg.max_interventions:
            reader = self.strong if self.strong is not None else self.local
            self.control = Recovery(self.monitor, reader, self.expert, self.cfg.max_moves,
                                    review_all_stops=True)

    def _predict(self, session, label):
        self.monitor.poll()
        return super()._predict(session, label)

    def run(self):
        result = super().run()
        save(self.trace.root / 'scored.json', result)
        return result


class PassiveEpisode(AsyncEpisode):
    version = 'M192-async-passive-v2'

    def _monitor(self, restored=None):
        if self.cfg.max_interventions or self.cfg.max_moves:
            raise ValueError('Set both recovery limits to zero for passive supervision')
        super()._monitor(restored)
