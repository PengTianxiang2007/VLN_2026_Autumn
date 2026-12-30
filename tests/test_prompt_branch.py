"""Exercise agent-selected observations, stage separation and expert restarts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.evo_recovery.prompt_branch import PromptAgent, PromptEpisode
from test_branch_recovery import RGBWorld, Sessions, reader, choice, handoff
from test_evo_recovery import cfg


class ExplicitViews(unittest.TestCase):
    def simulate(self, verdict):
        calls, closed = [], []
        check = self

        class Native:
            def start(self, tools):
                check.assertTrue(tools)
                return 1

            def release(self, thread):
                closed.append(thread)

            def turn(self, thread, parts, stage, folder, on_tool):
                calls.append((thread, stage))
                check.assertTrue(all(i['type'] == 'text' for i in parts))

                def tool(name, args):
                    return on_tool(name, args, name)['success']

                check.assertFalse(tool('observe', dict(frames=[])))
                if stage == 'review':
                    check.assertFalse(tool('turn', dict(direction='left', count=3)))
                    check.assertFalse(tool('observe', dict(frames=[4])))
                    check.assertTrue(tool('observe', dict(frames=[1, 3])))
                    return verdict
                if stage == 'select':
                    check.assertTrue(tool('turn', dict(direction='right', count=2)))
                    check.assertTrue(tool(*choice('takeover', 'hidden', 1)))
                    check.assertFalse(tool('forward', dict(count=1)))
                else:
                    check.assertFalse(tool(*choice()))
                    check.assertTrue(tool('forward', dict(count=1)))
                    check.assertTrue(tool(*handoff(6, True)))
                return ''

        world, expert = RGBWorld(), Sessions()
        agent = PromptAgent(Native(), dict(review='review', select='select', execute='execute'))
        with TemporaryDirectory() as tmp:
            result = PromptEpisode(Path(tmp), world, expert, reader, agent, cfg(budget=30, max_interventions=3)).run()
        self.assertEqual(closed, [1])
        if verdict == 'false_alarm':
            self.assertEqual((result['takeovers'], len(expert.opened)), (0, 1))
            self.assertEqual(world.actions, [1, 1, 1, 0])
        else:
            self.assertEqual((result['takeovers'], result['external_moves'], len(expert.opened)), (1, 3, 2))
        return calls

    def test_uncertainty_enters_same_thread(self):
        self.assertEqual(self.simulate('uncertain'), [(1,'review'), (1,'select'), (1,'execute')])

    def test_preserve_plan(self):
        self.assertEqual(self.simulate('false_alarm'), [(1,'review')])
