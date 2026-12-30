"""Process-local adaptations of the frozen resident pool for the API experiment."""
from functools import partial

from core.v3b_responses import ApiAgent
from scripts.v3b_pool import broker, workers
from scripts.v3b_pool.sessions import PooledEpisode


class ApiEpisode(PooledEpisode):
    def run(self):
        # The shared driver supplies the legacy controller name before entering run().
        self.version = self.version.replace('codex_v3b_pool_', 'api_v3b_pool_', 1)
        return super().run()


class ApiBroker(broker.Broker):
    def __init__(self, dest, *, secret, cap):
        super().__init__(dest)
        self._secret = secret
        self.limit = self.maximum = cap

    def credential(self, lane):
        # The broker lives inside the dispatcher, behind the pool's authenticated Unix socket.
        with self.cv:
            self._group(lane)
            if lane not in self.active:
                raise RuntimeError('No active recovery permit')
            return self._secret

    def join(self, tag, group):
        with self.cv:
            if tag in self.groups or len(self.groups)>=broker.MAX_PAIRS:
                raise RuntimeError('Invalid resident registration')
            used = sum(len(v) for v in self.lanes.values())
            count = min(4,self.maximum-used)
            if count<=0:
                raise RuntimeError('No simulator slots left')
            self.groups[tag] = group
            self.lanes[tag] = [tag+'.'+str(i) for i in range(count)]
            self._record('resident_ready',resident=tag,group=group)
            self.cv.notify_all()
            return self.lanes[tag][:]

    def _record(self, event, lane=None, **fields):
        super()._record(event.replace('codex_', 'api_'),lane,**fields)


def configure(cap, secret=None):
    # Imported in this run's own processes only. Codex workers keep their original settings.
    broker.MAX_CODEX = cap  # also the ceiling for the inherited post-429 ramp
    workers.PooledEpisode = ApiEpisode
    workers.PooledAgent = ApiAgent
    if secret:
        workers.Broker = partial(ApiBroker,secret=secret,cap=cap)
