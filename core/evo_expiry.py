"""Optional local PNG lifetime for the single-alarm interface controller.

Not for the earlier b-cutoff policies. The last reader here uses sample_before(h)
and h is the actual return time. Use an empty episode-private scratch directory.
"""
from functools import lru_cache
from core.evo_handoff.stream import sample_before
from core.evo_recovery_nav import EvoRecoveryNav


@lru_cache(maxsize=4)
def expiry(budget=500):
    """Before writing frame t, evict exactly the indices in expiry()[t]."""
    # Keep the latest 64 transitions for the visual no-motion test.
    last = [min(i+64, budget-1) for i in range(budget)]
    # The judge's historical indices are a subset of these, even at t <= 8.
    for t in range(1, budget):
        for i in sample_before(t):
            last[i] = max(t, last[i])
    expire = [[] for _ in range(budget+1)]
    for i, t in enumerate(last):
        expire[t+1].append(i)
    return tuple(map(tuple, expire))


class ExpiringNav(EvoRecoveryNav):
    """Keep the sealed controller unchanged. Only release this episode's own PNGs."""

    def __init__(self, root, *args):
        super().__init__(root, *args)
        # Trace has created a fresh RGB directory with exist_ok=False.
        self.expire = expiry(self.trace.budget)
        self.keep = {0}
        self.peak = 1

    def _drop(self, frames):
        for i in frames:
            self.keep.remove(i)
            self.trace.image(i).unlink()

    def _step(self, trace, actions, action, who):
        # Only native pre-alarm steps use this API. The returner walks directly.
        t = trace.frame + 1
        self._drop(self.expire[t])
        super()._step(trace, actions, action, who)
        self.keep.add(t)
        self.peak = max(len(self.keep), self.peak)

    def _return(self, plan):
        # At this point the reader and anchor search have both finished.
        needed = set(sample_before(self.trace.frame + len(plan))) if plan else set()
        self._drop(self.keep - needed)
        done = super()._return(plan)
        self._drop(self.keep.copy())
        return done

    def run(self, bank, *, commit=None):
        record = super().run(bank, commit=commit)
        self._drop(self.keep.copy())
        record['scratch_png'] = dict(peak=self.peak, unpruned=self.trace.frame+1)
        return record
