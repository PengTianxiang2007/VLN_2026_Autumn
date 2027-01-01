"""CPU-only C tests. Exercise the real controller and HTTP serialization with local doubles."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(HERE.parent/'run_20261231_open200_r2r600_01'),
                str(ROOT), str(ROOT/'tests')]

import branches
import test_v3b_failures as fixture
from test_branch_recovery import choice, handoff, observe
from test_evo_recovery import cfg
from test_v3b_pool import ask, FakeFactory
from scripts.v3b_pool.sessions import Navigation
from core.evo_recovery.experts import proposal


class Queued(FakeFactory):
    """An uninterrupted session generates a three-action chunk at frame 3."""
    def open(self, command, history, trace):
        session = super().open(command, history, trace)
        original = session.propose
        def propose(obs, frame):
            if frame == 0:
                session.uninterrupted = True
            if getattr(session, 'uninterrupted', False) and frame >= 3:
                return proposal([1]*(5-frame)+[0], command, [3], frame == 3, stop_source='native')
            return original(obs, frame)
        session.propose = propose
        return session


class Delayed(fixture.ApiEpisode):
    """Mock a late detector on a three-frame fixture while the expert keeps walking."""
    def _monitor(self, restored=None):
        super()._monitor(restored)
        check = self.monitor.check
        def delayed(plan, *, force=False):
            if not self.takeovers and self.trace.frame == 3:
                self.alerts = check(dict(actions=['stop']))
                self.alerts[0].update(stop=False, reason='route', decided_at=4)
                return []
            if not self.takeovers and self.trace.frame == 4:
                return self.alerts
            return check(plan)
        self.monitor.check = delayed


class Native(Navigation):
    """Use real leases and no StreamVLN prompt generator."""
    factory = FakeFactory

    def open(self, instruction, history, trace):
        if self.tag is None:
            self.reserve(True)
        nav = self
        fake = self.factory().open(instruction, history, trace)
        self.opened.append((trace.root.name, trace.frame, instruction))

        class Session:
            closed = False

            def propose(self, obs, frame):
                assert not self.closed
                plan = fake.propose(obs, frame)
                return plan

            def close(self, recovery=False):
                if not self.closed:
                    self.closed = True
                    nav.release(recovery)

        return Session()


REWRITE = [choice(), 'chosen', handoff(3)]
RETURN = [choice('takeover', 'hidden', 1), 'chosen', ('forward', dict(count=1)), handoff(4, True)]
PROMPTS = dict(base='base', review='review', select='select', execute='execute')


class SameState(unittest.TestCase):
    def setUp(self):
        self.archive()

    def archive(self, delayed=False):
        ref = self.ref = fixture.FailureScoring()
        ref.setUp()
        self.addCleanup(ref.doCleanups)
        # Generate an archived public review through the actual v004-compatible scorer.
        if delayed:
            ref.host = fixture.Resident(Queued(), ask)
            with patch.object(fixture, 'ApiEpisode', Delayed):
                ref.drive([observe(1, 4), 'deviation', choice(), 'chosen', handoff(4)])
        else:
            ref.drive([observe(1, 3), 'uncertain'] + REWRITE)
        score = ref.folder/'scored.json'
        doc = branches._read(score)
        doc['result']['expert'] = 'asenavln'
        score.write_text(json.dumps(doc))
        ref.pool._secret = [('mock', 'https://mock.invalid/v1/responses', 'mock')]
        self.dest = ref.out/'C/episodes/1'
        self.nav = Native('asenavln', ref.pool, ref.lane, ref.out, '1')
        self.nav.factory = Queued if delayed else FakeFactory
        self.nav.opened = []

    def drive(self, attempt, replies):
        ref, nav = self.ref, self.nav
        folder = self.dest/attempt
        folder.mkdir(parents=True)
        sent = self.sent = []
        pending = iter(replies)

        def post(session, url, **kwargs):
            self.assertEqual(url, 'https://mock.invalid/v1/responses')
            sent.append((session.owner.stage, deepcopy(kwargs['json']['input'])))
            reply = next(pending)
            if isinstance(reply, Exception):
                raise reply
            if isinstance(reply, tuple):
                name, args = reply
                item = dict(type='function_call', name=name, call_id=str(session.owner.exchange),
                            arguments=json.dumps(args))
            else:
                item = dict(type='message', content=[dict(type='output_text', text=reply)])
            data = dict(status='completed', model=fixture.MODEL, output=[item])
            return SimpleNamespace(status_code=200, request=SimpleNamespace(headers={}), json=lambda:data)

        nav.reserve(False)
        try:
            with patch('requests.Session.post', post):
                row = branches.run(folder, ref.world, nav, ask, ref.out, PROMPTS,
                                   ref.pool, ref.lane, cfg(expert='asenavln', budget=500), ref.out)
        finally:
            nav.release()
            self.assertFalse(ref.pool.leases or ref.pool.active)
        self.assertEqual(list(pending), [])
        return row

    def test_five_one_shots_share_rgb_queue_budget_and_review(self):
        result = self.drive('attempt-1', REWRITE + RETURN + REWRITE)
        point, arms = result['point'], result['branches']
        self.assertEqual(list(arms), list(branches.ARMS))
        self.assertEqual((point['frame'], point['remaining'], point['verdict']), (3, 497, 'uncertain'))
        self.assertEqual(point['review_cost']['requests'], 2)
        self.assertEqual(point['native_generations'], 4)
        self.assertTrue(point['proposed_stop'])
        self.assertEqual([a['steps'] for a in arms.values()], [4, 4, 4, 5, 4])
        self.assertEqual([a['takeovers'] for a in arms.values()], [0, 1, 1, 1, 1])
        self.assertEqual([a['decisions'][0]['strategy'] for a in list(arms.values())[1:]],
                         ['restart', 'rewrite', 'takeover', 'rewrite'])
        self.assertEqual([a for a, _, _ in self.nav.opened].count('N'), 1)
        self.assertEqual([s for a, _, s in self.nav.opened if a == 'A1'], [self.ref.world.instruction]*2)
        for name, arm in arms.items():
            self.assertEqual(arm['common_prefix'], point['source_prefix'])
            self.assertEqual(arm['public_evidence_sha256'], point['public_evidence_sha256'])
            self.assertEqual(arm['prompt_state_sha256'], point['prompt_state_sha256'])
            self.assertEqual(arm, branches._read(self.dest/'attempt-1'/name/'result.json'))
        # The first request of each recovery contains the same pre-choice views.
        starts = [data[0] for stage, data in self.sent if len(data) == 2 and stage == 'select']
        self.assertEqual(len(starts), 3)
        self.assertEqual(starts, [starts[0]]*3)
        self.assertEqual(sum(p['type']=='input_image' for p in starts[0]['content']), 2)
        self.assertNotIn('review', {stage for stage, _ in self.sent})
        self.assertNotIn('success', json.dumps(starts[0]))
        self.assertNotIn('chosen', json.dumps(starts[0]))

    def test_delayed_alert_preserves_pending_chunk_and_suppresses_later_reviews(self):
        self.archive(delayed=True)
        rewrite = [choice(), 'chosen', handoff(4)]
        back = [choice('takeover', 'hidden', 1), 'chosen',
                ('forward', dict(count=5)), ('forward', dict(count=5)), handoff(14, True)]
        result = self.drive('attempt-1', rewrite + back + rewrite)
        m = result['point']
        self.assertEqual((m['alarm_frame'], m['frame'], m['remaining'], m['native_generations']),
                         (3, 4, 496, 4))
        self.assertFalse(m['proposed_stop'])
        arms = result['branches']
        self.assertEqual((arms['N']['steps'], arms['N']['native_calls']), (6, 4))
        self.assertEqual((arms['A1']['steps'], arms['A1']['native_calls']), (5, 5))
        self.assertEqual(arms['A3']['external_moves'], 10)
        self.assertNotIn('segment', arms['A3']['job_costs'])

    def test_retry_keeps_completed_policy_failure_and_resumes_at_failed_arm(self):
        with self.assertRaisesRegex(RuntimeError, 'outage'):
            self.drive('attempt-1', ['bad', 'invalid', RuntimeError('outage')])
        (self.dest/'attempt-1/failure.json').write_text('{}')
        result = self.drive('attempt-2', RETURN + REWRITE)
        self.assertEqual(result['reused_arms'], ['N', 'A1', 'A2'])
        self.assertEqual(result['branches']['A2']['policy_failure'], 'missing_choice')
        self.assertTrue((self.dest/'attempt-2/A2').is_symlink())
        self.assertFalse(result['branches']['A2']['success'])
        self.assertEqual([a for a, _, _ in self.nav.opened].count('N'), 1)

    def test_selection_includes_uncertain_and_never_filters_on_success(self):
        def source(_, eid):
            d = dict(verdict='false_alarm')
            accepted = [] if eid == '2' else [dict(verdict='uncertain')]
            return None, dict(decisions=[d] + accepted)
        with patch.object(branches, '_scored', source):
            ids = list(range(40))
            self.assertEqual(branches.select_points(ids, None), [str(i) for i in range(31) if i != 2])
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                branches.select_points(['1', '1'], None)

    def test_changed_observation_blocks_before_new_api_requests(self):
        original = self.ref.world.image
        def altered():
            img = original()
            if self.ref.world.obs['rgb'] == 1:
                img.putpixel((0, 0), (0, 0, 0))
            return img
        with patch.object(self.ref.world, 'image', altered), self.assertRaisesRegex(ValueError, 'RGB'):
            self.drive('attempt-1', [])
        self.assertFalse(self.sent)



if __name__ == '__main__':
    unittest.main()
