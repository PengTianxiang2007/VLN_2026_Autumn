"""CPU checks for async alarm delivery, exposure of the actual pause frame and STOP ordering."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest

from core.evo_recovery.branch_recovery import BranchRecovery
from core.evo_recovery.parallel_branch import ParallelBranchEpisode, ParallelGate
from test_evo_recovery import Picture, World, cfg


class ParallelRecovery(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.started, self.release = Event(), Event()
        agent = SimpleNamespace(review=lambda review, trace: 'false_alarm')
        self.episode = ParallelBranchEpisode(Path(temp.name), World(), None, self.ask, agent, cfg(budget=100))
        self.trace = self.episode.trace
        self.trace.observe(Picture(0))
        self.episode._monitor()
        self.monitor = self.episode.monitor
        self.addCleanup(self.monitor.close)
        self.addCleanup(self.release.set)
        self.plan = dict(actions=['forward'])
        self.stop_label = 'B'
        self.jobs = []

    def ask(self, trace, job, frames, data, system, **kw):
        self.jobs.append((job, trace.frame))
        if job == 'stop':
            return dict(answer=self.stop_label, frames=frames, data=data)
        if job == 'segment' and trace.frame == 20:
            self.started.set()
            if not self.release.wait(5):
                raise AssertionError('StreamVLN could not advance during the review')
            self.assertEqual(trace.frame, 20)
            self.assertEqual(frames[-1], 20)
        return dict(answer=dict(cuts=[3,4], verdict='off' if job == 'initial' else 'OFF_ROUTE',
                                evidence=trace.frame, fact='wrong hall', proof=[], forks=[]))

    def advance(self, stop_at):
        while self.trace.frame < stop_at:
            self.trace.observe(Picture(self.trace.frame+1), 'expert', 1)
            self.assertFalse(self.monitor.check(self.plan))

    def test_motion_overlaps_and_recovery_starts_at_live_frame(self):
        self.advance(20)
        self.assertTrue(self.started.wait(3))
        self.advance(22)
        self.release.set()
        self.monitor.pending.result(timeout=3)
        self.trace.observe(Picture(23), 'expert', 2)
        alarms = self.monitor.check(self.plan)
        self.assertEqual((alarms[0]['observed_at'], alarms[0]['decided_at']), (20,23))
        gate = ParallelGate(self.monitor, SimpleNamespace(review=lambda r,t:'deviation'))
        review = gate.lock(self.plan, alarms)['review']
        self.assertEqual(review.frames[-1][0], 23)
        self.assertEqual(review.memory['unreviewed']['executed'], 'FFL')
        self.assertEqual(review.rows[-1]['end'], 20)
        loop = BranchRecovery(review, self.trace, None, verdict='deviation')
        state, images = loop.initial()
        self.assertEqual((state['alarm_frame'], state['current_frame'], images), (20, 23, []))
        self.assertEqual(loop.seen, set())
        evidence, images = loop.dispatch('observe', dict(frames=[]))
        self.assertEqual((len(images), evidence['frames'][-1], images[-1][0]), (8, 23, 'F23 (current)'))
        _, images = loop.dispatch('observe', dict(frames=[20, 23]))
        self.assertEqual([label for label, _ in images], ['F20', 'F23 (current)'])
        self.assertIsNone(self.monitor.pending)

    def test_stop_waits_and_does_not_drop_previous_alarm(self):
        self.advance(22)
        self.release.set()
        stop = dict(actions=['stop'])
        alarms = self.monitor.check(stop)
        self.assertEqual(self.jobs, [('initial',10), ('segment',20), ('stop',22)])
        self.assertEqual([a['end'] for a in alarms], [20])
        gate = ParallelGate(self.monitor, SimpleNamespace(review=lambda r,t:'false_alarm'))
        review = gate.lock(stop, alarms)['review']
        self.assertTrue(review.state['proposed_stop'])
        self.assertEqual(review.rows[-1]['verdict'], 'ok')
        self.assertEqual(review.state['alarm_frame'], 20)
        self.assertIsNone(self.monitor.pending)

    def test_checkpoints_drain_before_recovery(self):
        self.advance(20)
        self.assertTrue(self.started.wait(3))
        self.advance(29)
        self.release.set()
        self.trace.observe(Picture(30), 'expert', 1)
        self.assertEqual([r['end'] for r in self.monitor.check(self.plan)], [20,30])
        self.assertIsNone(self.monitor.pending)
        self.assertEqual([r['end'] for r in self.monitor.memory['spatiotemporal']], [10,20,30])

    def test_delayed_false_alarm_requires_two_new_off_route_reviews(self):
        self.advance(23)
        self.release.set()
        alarms = self.monitor._collect('before_recovery')
        self.assertEqual([r['observed_at'] for r in alarms], [20])
        plan = dict(self.plan, proposal_id=1)
        self.assertIs(self.episode._intervene(plan, alarms), plan)
        self.assertEqual(self.episode.takeovers, 0)
        self.assertEqual(self.monitor.memory['handoffs'], [])

        self.advance(40)
        self.assertEqual([r['end'] for r in self.monitor._collect('next_window')], [40])
        rows = self.monitor.memory['spatiotemporal']
        self.assertEqual([r['verdict'] for r in rows], ['off'] * 4)
        self.assertEqual([r['end'] for r in rows if r['alarm']], [20, 40])

    def test_recovery_and_mixed_windows_update_memory_without_counting_as_alarms(self):
        self.release.set()
        self.advance(20)
        self.assertEqual(self.monitor._collect('before_recovery')[0]['end'], 20)
        self.monitor.boundary(20, 'takeover')
        for frame in range(21, 34):
            self.trace.observe(Picture(frame), 'external', 1)
            self.monitor.moved('forward')
        recovery = self.monitor.memory['spatiotemporal'][-1]
        self.assertTrue(recovery['during_recovery'])
        self.assertEqual((recovery['verdict'], recovery['fact']), ('off', 'wrong hall'))
        self.assertEqual((recovery['alarm'], recovery['reason']), (False, None))
        self.monitor.boundary(33, 'handoff')
        self.advance(60)
        self.assertEqual([r['end'] for r in self.monitor._collect('next_window')], [60])
        rows = self.monitor.memory['spatiotemporal']
        self.assertEqual([r['end'] for r in rows if r['alarm']], [20, 60])

    def test_zero_move_handoff_resets_route_streak_but_stop_stays_immediate(self):
        self.release.set()
        self.stop_label = 'C'
        self.advance(10)
        stop = dict(actions=['stop'])
        self.assertEqual(self.monitor.check(stop)[0]['reason'], 'stop')
        self.monitor.boundary(10, 'takeover')
        self.monitor.boundary(10, 'handoff')
        self.advance(20)
        alarms = self.monitor.check(stop)
        self.assertEqual([r['reason'] for r in alarms], ['stop'])
        self.assertFalse(self.monitor.memory['spatiotemporal'][-2]['alarm'])
