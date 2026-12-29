"""Score at most two recent checkpoints on demand, without revising old decisions."""
from probe import spread
from trail import pivot, TRACK, BREAK


class LazyTrail:
    def __init__(self, ask):
        self.ask = ask
        self.ends = []
        self.track = {}
        self.rows = {}
        self.requests = []

    def review(self, a, active, required):
        assert len(a) == active
        last = self.ends[-1] if self.ends else 0
        if a[last:].count(1) >= 8 or active - last >= 18:
            self.ends.append(active)
        if not required:
            return

        def query(t, job):
            # Reconstruct the exact earlier prompt, even when called on a later frame.
            assert t <= active
            sample, prompt = (spread, TRACK) if job == 'track' else (pivot, BREAK)
            ids = sample(a[:t], t)
            context = 'Current frame ' + str(t) + '. No stop has been proposed.'
            self.requests.append(dict(job=job, end=t, effective=active))
            return self.ask(ids, t, job, prompt, context)

        def track(t):
            if t not in self.track:
                self.track[t] = query(t, 'track')
            return self.track[t]

        for j in range(max(0, len(self.ends) - 2), len(self.ends)):
            t = self.ends[j]
            if t in self.rows:
                continue
            score = track(t)
            cross = None
            if score >= -2 or (j and track(self.ends[j - 1]) >= 0):
                cross = -query(t, 'exit')
            self.rows[t] = dict(t=t, track=score, cross=cross)

    def observations(self):
        return [self.rows[t] for t in sorted(self.rows)]
