"""Session-local adaptation of InternNav's Habitat dual-system evaluator.

A published proposal is always a real navigation action. Looking down, local
waypoint completion and internal replanning never advance the outer world.
"""
import random
import re

import numpy as np
from PIL import Image

from core.evo_recovery.experts import proposal


HISTORY = 8
LOCAL_BLOCK = 4
GOAL_HORIZON = 8
TOKENS = {'STOP': 0, '↑': 1, '←': 2, '→': 3, '↓': 5}
PREFIXES = ('you can see ', 'in front of you is ', 'there is ', 'you can spot ',
            'you are toward the ', 'ahead of you is ', 'in your sight is ')
PROMPT = ("You are an autonomous navigation assistant. Your task is to {} "
          "Where should you go next to stay on track? Please output the next "
          "waypoint's coordinates in the image. Please output STOP when you have "
          "successfully completed the task.")


class DualVLN:
    """One frozen model per resident. Only a session owns a route or action queue."""
    name = 'dualvln'
    options = ('B', 'C')

    def __init__(self, seed=100, attention='auto'):
        from .model import DualModel
        self.seed = seed
        self.policy = DualModel(attention)
        self.model, self.attention = self.policy.model, self.policy.attention

    def open(self, instruction, history, trace):
        if history:
            raise ValueError('DualVLN starts each handback with fresh observations')
        return DualVLNSession(self.policy, instruction, self.seed)


class DualVLNSession:
    def __init__(self, policy, instruction, seed):
        self.policy = policy
        self.instruction = instruction
        self.rng = random.Random(seed)
        self.generator = policy.generator(seed)
        self.history = []
        self.pending = []
        self.frames = []
        self.raw = ''
        self.closed = False
        self._clear_goal()

    def _clear_goal(self):
        self.latents = self.goal_image = self.pixel_goal = None
        self.goal_steps = 0
        self.pending.clear()

    def _ground(self, down, calls):
        # Use the native evaluator's logical history indices. Internal replans
        # can sample the same physical frame twice, never a synthetic trace ID.
        i = len(self.history) - 1
        ids = np.unique(np.linspace(0, i - 1, HISTORY, dtype=np.int32)).tolist() if i else []
        selected = [self.history[j] for j in ids + [i]]
        self.frames = [frame for frame, _ in selected]
        images = [image for _, image in selected]
        text = PROMPT.format(self.instruction.rstrip().removesuffix('.'))
        if ids:
            text += ' These are your historical observations: ' + '<image>\n' * len(ids) + '.'
        messages = []
        while True:
            text += ' ' + self.rng.choice(PREFIXES) + '<image>.'
            reply, latents = self.policy.ground(messages, text, images)
            self.raw = reply
            calls.append(dict(system=2, text=reply, down=bool(len(messages) > 1)))
            if latents is not None:
                coords = re.findall(r'\d+', reply)
                if len(coords) < 2:
                    raise ValueError('DualVLN pixel goal requires two coordinates')
                self.pixel_goal = [int(coords[1]), int(coords[0])]
                self.latents, self.goal_image = latents, down
                return
            actions = [TOKENS[t] for t in re.findall(r'STOP|[↑←→↓]', reply)]
            if not actions:
                # Match the official evaluator's unparsed high-level fallback.
                self.pending = [0]
                return
            if actions[0] != 5:
                self.pending = actions
                return
            if len(images) > len(selected):
                raise ValueError('DualVLN requested an additional pitch beyond the down view')
            messages.append(dict(role='assistant', content=[dict(type='text', text=reply)]))
            images.append(down)
            text = ''

    def propose(self, obs, frame):
        if self.closed:
            raise RuntimeError('Closed DualVLN session')
        image = Image.fromarray(obs['rgb'][..., :3]).convert('RGB').resize((384, 384))
        down = Image.fromarray(obs['rgb_down'][..., :3]).convert('RGB')
        calls = []
        while True:
            self.history.append((frame, image))
            if self.latents is None:
                if not self.pending:
                    self._ground(down, calls)
                if self.latents is None:
                    # A view request following a turn belongs to the new pose.
                    if self.pending[0] == 5:
                        self.pending.clear()
                        self.history.pop()
                        continue
                    break
            if not self.pending:
                actions = self.policy.trajectory(self.latents, self.goal_image, down, self.generator)
                calls.append(dict(system=1, actions=actions))
                self.pending = (actions + [0] * LOCAL_BLOCK)[:LOCAL_BLOCK]
            # Native evaluator performs a left turn if the very first local
            # prediction is empty. A later local STOP only ends this waypoint.
            if self.goal_steps == 0 and self.pending[0] == 0:
                self._clear_goal()
                self.pending = [2]
                break
            if self.goal_steps == GOAL_HORIZON or self.pending[0] == 0:
                self._clear_goal()
                continue
            self.goal_steps += 1
            break

        action = self.pending.pop(0)
        block = [action]
        for following in self.pending:
            if following == 5 or not block[-1] or (not following and self.latents is not None):
                break
            block.append(following)
        stop = None if action else ('native' if 'STOP' in self.raw else 'unparseable')
        return proposal(block, self.instruction, self.frames, bool(calls), stop_source=stop,
                        raw=self.raw, pixel_goal=self.pixel_goal, dual_calls=calls)

    def close(self):
        self.closed = True
        self._clear_goal()
        self.history.clear()
        self.frames = []
        self.generator = None
