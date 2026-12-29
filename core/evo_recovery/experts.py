"""One resident weight set per worker. Sessions own queues and temporal state."""
import copy
import random
from contextlib import contextmanager

from . import ACTIONS


@contextmanager
def isolated_rng():
    import numpy as np
    import torch
    py_state, np_state = random.getstate(), np.random.get_state()
    try:
        with torch.random.fork_rng(devices=[0]):
            yield
    finally:
        random.setstate(py_state)
        np.random.set_state(np_state)


def proposal(actions, instruction, frames, generated, **detail):
    if not actions or any(i not in range(len(ACTIONS)) for i in actions):
        raise ValueError("Invalid native action block")
    return dict(actions=[ACTIONS[int(i)] for i in actions], instruction=instruction,
                frames=frames, generated=generated, **detail)


class ASENASession:
    def __init__(self, factory, instruction, history, trace):
        from PIL import Image
        self.env, self.instruction = factory.env, instruction
        # reset() assigns new lists on the copy, never resets the shared network.
        self.agent = copy.copy(factory.policy)
        self.agent.reset()
        self.ids = list(history)
        for frame in self.ids:
            with Image.open(trace.image(frame)) as image:
                self.agent.frames.append(image.convert("RGB"))
        self.frames = []

    def propose(self, obs, frame):
        position = self.env.sim.get_agent_state().position.tolist()
        action, detail = self.agent.step(obs["rgb"], self.instruction, position)
        self.ids.append(frame)
        if detail["generated"]:
            self.frames = [self.ids[i] for i in detail["frame_ids"]]
            self.stop_source = ("stuck" if detail.get("reason") == "stuck" else
                                "native" if detail["actions"] else "empty")
            self.raw = dict(waypoints=detail["waypoints"], predicted_stop=detail["stop"],
                            decoded=detail["actions"])
        return proposal([action] + list(self.agent.pending), self.instruction, self.frames,
                        detail["generated"], stop_source=self.stop_source if not action else None,
                        **self.raw)

    def fingerprint(self):
        a = self.agent
        return (tuple(self.ids), tuple(a.pending), a.last_position, a.still, a.calls,
                tuple(map(id, a.frames)))

    def close(self):
        self.agent.reset()


class StreamSession:
    """Native generator (including tokens/KV) and an exclusive model cache slot."""
    def __init__(self, factory, instruction):
        self.factory, self.env = factory, factory.env
        self.policy, self.instruction = factory.policy, instruction
        self.slot = factory.slots.pop()
        self.policy.model.reset_for_env(self.slot)
        self.native = None
        self.pending = []

    def _plan(self, step, frames, actions, raw):
        self.generated = True
        self.frames = [self.origin+i for i in frames]
        self.raw = raw
        self.pending = actions or [0]
        self.stop_source = "native" if actions else "unparseable"

    def propose(self, obs, frame):
        from habitat_sim.utils.common import quat_to_coeffs
        self.generated = False
        if self.native is None:
            self.origin = frame
            self.reference = copy.copy(self.env.current_episode)
            state = self.env.sim.get_agent_state()
            self.reference.start_position = state.position.tolist()
            self.reference.start_rotation = quat_to_coeffs(state.rotation).tolist()
        if self.origin:
            # Only the native StreamVLN encoder receives its own re-anchored sensors.
            obs = dict(obs)
            obs.update(self.env.task.sensor_suite.get_observations(
                observations=obs, episode=self.reference, task=self.env.task))
        if self.native is None:
            intrinsic = self.policy.get_intrinsic_matrix(self.policy.sim_sensors_config.rgb_sensor)
            self.native = self.policy.policy_segment(self.env, obs, self.instruction, self.slot,
                                                      intrinsic, on_plan=self._plan)
            action = next(self.native)
        else:
            action = self.native.send(obs)
        if action != self.pending.pop(0):
            raise RuntimeError("Native StreamVLN queue diverged")
        return proposal([action] + self.pending, self.instruction, self.frames, self.generated,
                        stop_source=self.stop_source if not action else None, raw=self.raw)

    def fingerprint(self):
        model = self.policy.model
        return (self.slot, tuple(self.pending), model.curr_t[self.slot], id(self.native),
                tuple((k, id(v)) for k, v in model.cache[self.slot].items()))

    def close(self):
        if self.native is not None:
            self.native.close()
        self.policy.model.reset_for_env(self.slot)
        self.factory.slots.add(self.slot)


class Experts:
    def __init__(self, name, seed):
        self.name = name
        if name == "asenavln":
            from backbone.asenavln.rsi import load_agent
            self.policy = load_agent()
            self.options = ("B", "C", "D")
        elif name == "streamvln":
            from core.rxr_handoff import load_policy
            self.policy = load_policy(0, seed)
            self.slots = set(range(3))
            self.policy.model.reset(len(self.slots))
            self.options = ("B", "C")
        else:
            raise ValueError("Unknown expert")

    def open(self, instruction, history, trace):
        if self.name == "asenavln":
            return ASENASession(self, instruction, history, trace)
        if history:
            raise ValueError("StreamVLN D requires a native RGB-D/pose timeline")
        return StreamSession(self, instruction)

    isolate = staticmethod(isolated_rng)
