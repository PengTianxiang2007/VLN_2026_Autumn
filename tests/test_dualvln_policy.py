"""DualVLN adapter contract tests, without loading a GPU or a checkpoint."""
import json
import random
import unittest
from unittest.mock import patch

import numpy as np

from backbone.dualvln.policy import DualVLN


OBS = dict(rgb=np.full((8, 10, 3), 9, dtype=np.uint8),
           rgb_down=np.full((8, 10, 3), 45, dtype=np.uint8))


class FakeModel:
    attention = 'test'
    model = None
    generator = staticmethod(random.Random)

    def __init__(self, texts, moves):
        self.texts, self.moves = iter(texts), iter(moves)
        self.inputs, self.sampling = [], []

    def ground(self, messages, text, images):
        self.inputs.append((len(messages), text, [i.getpixel((0, 0))[0] for i in images]))
        messages.append(dict(role='user', content=text))
        reply = next(self.texts)
        return reply, object() if ',' in reply else None

    def trajectory(self, latents, goal, current, generator):
        self.sampling.append((generator.random(), goal.getpixel((0, 0)), current.getpixel((0, 0))))
        return next(self.moves)


def factory(texts, moves=()):
    with patch('backbone.dualvln.model.DualModel', return_value=FakeModel(texts, moves)):
        return DualVLN(seed=100)


class TestDualVLN(unittest.TestCase):
    def test_down_view_is_internal_and_local_stop_replans(self):
        f = factory(['↓', '20, 30', 'STOP'], [[1, 2]])
        session = f.open('Walk to the chair', [], None)
        first = session.propose(OBS, 11)
        self.assertEqual(first['actions'], ['forward', 'left'])
        self.assertEqual(first['pixel_goal'], [30, 20])
        self.assertEqual(first['frames'], [11])
        self.assertEqual([c['system'] for c in first['dual_calls']], [2, 2, 1])
        self.assertIn('Walk to the chair ', f.policy.inputs[0][1])
        self.assertEqual(f.policy.inputs[1][0], 2)
        self.assertEqual(f.policy.inputs[1][-1], [9, 45])
        self.assertEqual(f.policy.sampling[0][1:], ((45,)*3, (45,)*3))
        queued = session.propose(OBS, 12)
        self.assertEqual(queued['actions'], ['left'])
        self.assertFalse(queued['generated'])
        final = session.propose(OBS, 13)
        self.assertEqual(final['actions'], ['stop'])
        self.assertEqual(final['stop_source'], 'native')
        self.assertEqual(len(f.policy.inputs), 3)
        json.dumps([first, queued, final])

    def test_native_zero_length_first_segment(self):
        s = factory(['↓', '3, 4', '→'], [[]]).open('Turn.', [], None)
        self.assertEqual(s.propose(OBS, 0)['actions'], ['left'])
        self.assertEqual(s.propose(OBS, 1)['actions'], ['right'])

    def test_reset_discards_goal_and_stale_queue_and_restarts_rng(self):
        f = factory(['9, 5', '7, 8'], [[1, 1], [3]])
        old = f.open('Original.', [], None)
        self.assertEqual(old.propose(OBS, 0)['actions'], ['forward', 'forward'])
        old.close()
        self.assertIsNone(old.latents)
        with self.assertRaises(RuntimeError):
            old.propose(OBS, 1)
        new = f.open('Turn right', [], None)
        row = new.propose(OBS, 36)
        self.assertEqual((row['actions'], row['frames']), (['right'], [36]))
        self.assertNotIn('historical', f.policy.inputs[-1][1])
        self.assertEqual(f.policy.sampling[0][0], f.policy.sampling[1][0])
        with self.assertRaises(ValueError):
            f.open('Original.', [0], None)

    def test_horizon_is_internal_and_no_stale_actions_leak(self):
        f = factory(['1, 2', '←STOP'], [[1]*6, [3]*6, [2]*6])
        s = f.open('Go.', [], None)
        actions = [s.propose(OBS, i)['actions'][0] for i in range(10)]
        self.assertEqual(actions, ['forward']*4 + ['right']*4 + ['left', 'stop'])
        self.assertEqual(len(f.policy.inputs), 2)

    def test_history_sampling_and_discrete_actions(self):
        f = factory(['→'*12, 'STOP'])
        s = f.open('Right.', [], None)
        for frame in range(60, 72):
            self.assertEqual(s.propose(OBS, frame)['actions'][0], 'right')
        last = s.propose(OBS, 72)
        self.assertEqual(last['frames'], [60, 61, 63, 64, 66, 67, 69, 71, 72])
        self.assertEqual(last['actions'], ['stop'])


if __name__ == '__main__':
    unittest.main()
