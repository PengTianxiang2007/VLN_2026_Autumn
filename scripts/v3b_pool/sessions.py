"""Keep the live Habitat world and MDW state in one process across all handbacks."""
import copy
from pathlib import Path
from threading import Lock
from time import perf_counter
from types import SimpleNamespace

from core.evo_recovery.prompt_branch import PromptEpisode
from .broker import connect


class Sensors:
    """Only the native policy receives pose and sensor data. No simulator RPC for Codex."""
    episode_over = False

    def __init__(self):
        self.sim = self
        self.current_episode = SimpleNamespace()
        self.state = None

    def get_agent_state(self):
        return self.state


class Resident:
    """One complete model and one ordered MDW pipe. They operate independently."""
    def __init__(self, factory, mdw):
        self.nav_lock, self.mdw_lock = Lock(), Lock()
        self.factory, self.mdw = factory, mdw
        self.factory.env = Sensors()
        self.session = self.owner = None

    def open(self, owner, expert, instruction):
        with self.nav_lock:
            if expert != self.factory.name:
                raise ValueError('Wrong navigation backbone')
            if self.session is not None:
                # The broker never reassigns a live lease. This can be an orphan
                # left behind by a crashed simulation process.
                self.session.close()
                self.session = None
            self.session = self.factory.open(instruction, [], None)
            self.owner = owner

    def propose(self, owner, obs, position, rotation, frame):
        with self.nav_lock:
            if owner != self.owner or self.session is None:
                raise RuntimeError('Stale navigation request')
            self.factory.env.state = SimpleNamespace(position=position, rotation=rotation)
            return self.session.propose(obs, frame)

    def close(self, owner):
        with self.nav_lock:
            if owner != self.owner or self.session is None:
                raise RuntimeError('Stale navigation close')
            self.session.close()
            self.owner = self.session = None

    def review(self, directory, frame, job, frames, data, system, options):
        event = {}
        # Use the unmodified MDWReader for request formatting, schema and result.
        def image(i):
            if not 0<=i<=frame:
                raise ValueError('Invalid observation')
            return Path(directory)/f'{i:04d}.png'
        trace = SimpleNamespace(frame=frame, image=image,
                                event=lambda kind, **kw: event.update(kw))
        with self.mdw_lock:
            answer = self.mdw(trace, job, frames, data, system, **options)
        return answer, event


def reader(resident):
    def ask(trace, job, frames, data, system, **options):
        answer, event = resident.review(str(trace.image(frames[-1]).parent), trace.frame,
                                        job, frames, data, system, options)
        trace.event('inference', **event)
        return answer
    return ask


class RemoteSession:
    """Hold one lease across the whole native leg, including false-alarm reviews."""
    def __init__(self, factory, trace, instruction, tag):
        self.factory, self.trace, self.tag = factory, trace, tag
        self.token = (factory.lane, str(trace.root), trace.frame)
        self.origin = trace.frame if factory.name=='streamvln' else 0
        self.reference = None
        self.closed = False
        self.remote = factory.lookup(tag)
        self.remote.open(self.token, factory.name, instruction)

    def propose(self, obs, frame):
        if self.closed:
            raise RuntimeError('Use after release')
        env = self.factory.env
        state = env.sim.get_agent_state()
        position, rotation = state.position, None
        if self.factory.name=='streamvln':
            rotation = state.rotation
            if self.origin:
                # Same re-anchoring as StreamSession, done next to the real sensor suite.
                if self.reference is None:
                    from habitat_sim.utils.common import quat_to_coeffs
                    self.reference = copy.copy(env.current_episode)
                    self.reference.start_position = position.tolist()
                    self.reference.start_rotation = quat_to_coeffs(rotation).tolist()
                obs = dict(obs)
                obs.update(env.task.sensor_suite.get_observations(
                    observations=obs, episode=self.reference, task=env.task))
            payload = {k:obs[k] for k in ('rgb','depth','gps','compass')}
        else:
            payload = {'rgb':obs['rgb']}
        # The resident sees a fresh segment starting at local frame 0; the trace
        # continues to use the original episode's global frame numbers.
        plan = self.remote.propose(self.token, payload, position, rotation, frame-self.origin)
        if self.origin:
            plan = dict(plan, frames=[f+self.origin for f in plan['frames']])
        return plan

    def close(self, recovery=False):
        if self.closed:
            return
        self.closed = True
        try:
            self.remote.close(self.token)
        finally:
            self.factory.release(recovery)
        self.trace.event('expert_released', frame=self.trace.frame,
                         resident=self.tag, recovery=recovery)


class Navigation:
    def __init__(self, name, broker, lane, directory, eid):
        self.name, self.broker, self.lane = name, broker, lane
        self.eid, self.directory = eid, directory
        self.env = self.tag = None

    def lookup(self, tag):
        return connect(self.directory, tag)

    def reserve(self, resume):
        if self.tag is not None:
            raise RuntimeError('Duplicate lease')
        self.tag = self.broker.acquire(self.lane, self.eid, resume)

    def release(self, recovery=False):
        if self.tag is not None:
            tag, self.tag = self.tag, None
            self.broker.release(self.lane, tag, recovery)

    def open(self, instruction, history, trace):
        if history:
            raise ValueError('V3-B always reopens with fresh native history')
        start = perf_counter()
        resume = self.tag is None
        if resume:
            self.reserve(True)
        try:
            session = RemoteSession(self, trace, instruction, self.tag)
            trace.event('expert_acquired', frame=trace.frame, resident=self.tag,
                        resume=resume, elapsed=perf_counter()-start)
            return session
        except BaseException:
            self.release()
            raise


class PooledEpisode(PromptEpisode):
    def _decide(self, plan, reviews, locked):
        if locked['verdict'] != 'false_alarm':
            # BranchEpisode closes the old session again at handback. This is
            # idempotent, even if another episode now owns the same resident.
            self.session.close(recovery=True)
        return super()._decide(plan, reviews, locked)
