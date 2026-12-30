"""Exercise the real alarm gate, tool validation and handoff with in-process Codex turns."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.evo_recovery.codex_branch import CodexAgent, SHARED, UNSEEN
from core.evo_recovery.parallel_branch import ParallelBranchEpisode
from test_branch_recovery import RGBWorld, Sessions, reader, choice, handoff
from test_evo_recovery import cfg


class NativeFlow(unittest.TestCase):
    def simulate(self, variant, verdict='deviation', physical=False):
        calls, threads, closed = [], [], []
        check = self

        class Native:
            def start(self, tools):
                threads.append(tools)
                return len(threads)

            def release(self, thread):
                closed.append(thread)

            def turn(self, thread, parts, stage, folder, on_tool=None):
                calls.append((thread, stage))
                if stage == 'review':
                    check.assertIsNone(on_tool)
                    check.assertTrue(any(x['type'] == 'image' and x['url'].startswith('data:image/jpeg;')
                                         for x in parts))
                    return verdict

                def tool(name, args):
                    return on_tool(name, args, name)['success']

                if stage != 'execute':
                    check.assertIn(UNSEEN if variant == 'v1' else SHARED, parts[0]['text'])
                    if variant == 'v1':
                        check.assertFalse(tool(*choice()))
                        check.assertTrue(tool('observe', dict(frames=[1, 3])))
                    check.assertTrue(tool('turn', dict(direction='right', count=2)))
                    check.assertTrue(tool(*(choice('takeover', 'hidden', 0) if physical else choice())))
                    if stage == 'select':
                        check.assertFalse(tool('forward', dict(count=1)))
                        check.assertFalse(tool(*handoff(5)))
                        return ''
                if stage == 'execute':
                    check.assertFalse(tool(*choice()))
                if physical:
                    check.assertTrue(tool('forward', dict(count=1)))
                check.assertTrue(tool(*handoff(6 if physical else 5, physical)))
                return ''

        world, expert = RGBWorld(), Sessions()
        with TemporaryDirectory() as tmp:
            result = ParallelBranchEpisode(Path(tmp), world, expert, reader, CodexAgent(Native(), variant),
                                           cfg(budget=30, max_interventions=3)).run()
        self.assertEqual(closed, list(range(1, len(threads)+1)))
        if verdict == 'false_alarm':
            self.assertEqual((result['takeovers'], len(expert.opened)), (0, 1))
            self.assertEqual(world.actions, [1, 1, 1, 0])
        else:
            self.assertEqual((result['takeovers'], result['external_moves']), (1, 3 if physical else 2))
            self.assertEqual(len(expert.opened), 2)
            self.assertEqual(result['decisions'][0]['strategy'], 'takeover' if physical else 'rewrite')
        return calls

    def test_separate_and_shared(self):
        self.assertEqual(self.simulate('v1'), [(1, 'review'), (2, 'recover')])
        self.assertEqual(self.simulate('v2'), [(1, 'review'), (1, 'recover')])

    def test_choice_barrier_and_physical_handoff(self):
        for physical in (False, True):
            self.assertEqual(self.simulate('v3', 'uncertain', physical),
                             [(1, 'review'), (1, 'select'), (1, 'execute')])

    def test_release_never_enters_recovery(self):
        for variant in ('v1', 'v2', 'v3'):
            self.assertEqual(self.simulate(variant, 'false_alarm'), [(1, 'review')])
