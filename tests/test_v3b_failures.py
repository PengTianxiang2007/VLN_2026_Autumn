"""Exercise the V3-B worker and paired scoring without Habitat, a GPU or HTTP."""
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import requests

from core.v3b_responses import ApiAgent, MODEL
from scripts import run_parallel_branch as scoring
from scripts.v3b_api_pool import ApiBroker, ApiEpisode
from scripts.v3b_pool import workers
from scripts.v3b_pool.sessions import Resident
from test_branch_recovery import choice, handoff, observe
from test_evo_recovery import cfg
from test_v3b_pool import FakeFactory, Route, ask


class FailureScoring(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.folder = self.out/'episodes/1'
        self.pool = ApiBroker(self.out, secret='mock', cap=1)
        self.lane = self.pool.join('0-1', 'g')[0]
        self.host = Resident(FakeFactory(), ask)
        self.world = Route()
        self.base = self.out/'native.json'
        ref = dict(scene='test', instruction=sha256(self.world.instruction.encode()).hexdigest(),
                   success=1, spl=1.0)
        scoring.save(self.base, dict(expert='asenavln', budget=500, episodes={'1': ref}))

    def drive(self, replies, budget=500, agent=ApiAgent):
        pending = iter(replies)
        def post(session, url, **kwargs):
            reply = next(pending)
            if isinstance(reply, Exception):
                raise reply
            if isinstance(reply, int):
                return SimpleNamespace(status_code=reply, headers={}, close=lambda: None,
                                       request=SimpleNamespace(headers={}))
            if isinstance(reply, tuple):
                name, args = reply
                item = dict(type='function_call', name=name, call_id=str(session.owner.exchange),
                            arguments=args if isinstance(args, str) else json.dumps(args))
            else:
                item = dict(type='message', content=[dict(type='output_text', text=reply)])
            data = dict(status='completed', model=MODEL, output=[item])
            return SimpleNamespace(status_code=200, request=SimpleNamespace(headers={}), json=lambda:data)

        args = SimpleNamespace(worker='0-1', lane=self.lane, group='g', qwen_gpu=1)
        dataset = SimpleNamespace(episodes=[SimpleNamespace(episode_id='1')])
        habitat = SimpleNamespace(Env=lambda **kw: nullcontext())
        prompts = dict(base='base', review='review', select='select', execute='execute')
        with patch.dict(sys.modules, habitat=habitat), patch('requests.Session.post', post), \
                patch('core.recovery_responses.time.sleep'), \
                patch.multiple(workers, connect=lambda *_:self.host, World=lambda *_:self.world,
                               cohort=lambda _:(None,dataset), PooledAgent=agent, PooledEpisode=ApiEpisode), \
                patch('scripts.v3b_pool.sessions.connect', return_value=self.host):
            workers.drive(args, self.out, cfg(budget=budget, max_interventions=3), prompts, self.pool, self.out)
        self.assertEqual(list(pending), [])
        self.assertFalse(self.pool.active or self.pool.leases)

    def check_failure(self, reason, takeovers, moves):
        self.drive([])  # The dispatcher cannot give a scored ID a second attempt.
        self.assertEqual(len(list(self.folder.glob('attempt-*'))), 1)
        result = scoring.read(self.folder/'scored.json')['result']
        self.assertEqual((result['stop_reason'], result['policy_failure']), ('policy_failure', reason))
        self.assertEqual((result['steps'], result['takeovers'], result['external_moves']),
                         (3 + moves, takeovers, moves))
        self.assertNotIn(0, self.world.actions)
        with patch.object(scoring, 'BASE', self.base):
            summary = scoring.report(self.out, self.out, ['1'])
        self.assertEqual(summary['scored'], 1)
        self.assertEqual(summary['recovery'], dict(success=0, sr=0., spl=0.))
        self.assertEqual(summary['policy_failures'][0]['reason'], reason)
        self.assertEqual(summary['technical_interruptions'], [])

    def test_rejected_choice_after_turn(self):
        self.drive([observe(3), 'deviation', ('turn', dict(direction='left', count=2)),
                    choice(anchor=1), 'done', 'still missing'])
        self.check_failure('missing_choice', 1, 2)

    def test_rejected_handoff(self):
        self.drive([observe(1, 3), 'deviation', choice('takeover', 'hidden', 1), 'chosen',
                    ('forward', dict(count=1)), handoff(4, True, at_fork=False), 'done', 'still missing'])
        self.check_failure('missing_handoff', 1, 1)

    def test_invalid_review(self):
        self.drive(['bad verdict', 'still invalid'])
        self.check_failure('invalid_verdict', 0, 0)

    def test_corrections_preserve_position_history_and_single_attempt(self):
        turn = ('turn', dict(direction='left', count=2))
        self.drive([observe(3), 'deviation', turn, choice(anchor=76), 'done',
                    turn, choice(), 'chosen', handoff(5, aligned=False), 'done',
                    handoff(5)])
        result = scoring.read(self.folder/'scored.json')['result']
        self.assertEqual((result['success'], result['takeovers'], result['external_moves']), (1, 1, 2))
        self.assertEqual(self.world.actions, [1, 1, 1, 2, 2, 0])
        attempt, = self.folder.glob('attempt-*')
        events = [json.loads(line) for line in (attempt/'events.jsonl').read_text().splitlines()]
        self.assertEqual([(e['stage'], e['frame']) for e in events if e['kind']=='recovery_correction'],
                         [('select', 5), ('execute', 5)])
        turns = [json.loads(line) for line in (attempt/'alarm-001/turns.jsonl').read_text().splitlines()]
        self.assertEqual(len({row['thread'] for row in turns}), 1)
        self.assertEqual([r['stage'] for r in turns if r['status']=='completed'], ['review','select','execute'])

    def test_malformed_tool_arguments_can_be_corrected(self):
        self.drive(['invalid', 'deviation', observe(3), ('choose_recovery', '{'),
                    choice(), 'chosen', handoff(3)])
        self.assertEqual(self.world.actions, [1, 1, 1, 0])
        self.assertEqual(scoring.read(self.folder/'scored.json')['result']['success'], 1)

    def test_last_action_returns_to_expert_without_claiming_alignment(self):
        self.drive([observe(1, 3), 'deviation', choice('takeover', 'hidden', 1), 'chosen',
                    ('forward', dict(count=1)), handoff(4, True, at_fork=False), 'done'], budget=5)
        result = scoring.read(self.folder/'scored.json')['result']
        self.assertEqual((result['success'], result['spl'], result['steps'], result['takeovers']), (1, 1., 5, 1))
        self.assertEqual(self.world.actions, [1, 1, 1, 1, 0])
        self.assertEqual(self.host.factory.opened, [self.world.instruction]*2)
        self.assertEqual(result['decisions'][0]['budget_fallback'], 'missing_handoff')
        handback = scoring.read(next(self.folder.glob('attempt-*/alarm-001/handoff.json')))
        self.assertNotIn('at_fork', handback)
        self.assertNotIn('aligned', handback)

    def test_last_turn_before_choice_uses_same_fallback(self):
        self.drive([observe(3), 'deviation', ('turn', dict(direction='left', count=1)), 'done'], budget=5)
        result = scoring.read(self.folder/'scored.json')['result']
        self.assertEqual(result['decisions'][0]['budget_fallback'], 'missing_choice')
        self.assertEqual(self.world.actions, [1, 1, 1, 2, 0])

    def test_network_outage_allows_retry(self):
        with self.assertRaises(requests.ConnectionError):
            self.drive([requests.ConnectionError()] * 6)
        self.assertFalse((self.folder/'scored.json').exists())
        self.drive(['false_alarm'])
        with patch.object(scoring, 'BASE', self.base):
            summary = scoring.report(self.out, self.out, ['1'])
        self.assertEqual(summary['recovery']['success'], 1)
        self.assertEqual(len(summary['technical_interruptions']), 1)
        self.assertEqual(summary['policy_failures'], [])

    def test_route_changes_count_against_the_same_http_budget(self):
        path = scoring.ROOT/'experiments/agent_recovery/api_branch_v003/run_20261230_v3b_r2r300_01/routes.py'
        with patch.dict(sys.modules, prepare=SimpleNamespace(ROOT=scoring.ROOT, read=scoring.read)):
            agent = runpy.run_path(str(path))['Agent']
        self.pool._secret = [(name, 'https://mock.invalid', 'mock') for name in ('a', 'b', 'c')]
        for last, error in [(503, RuntimeError), (requests.ConnectionError(), requests.ConnectionError)]:
            with self.assertRaises(error) as caught:
                self.drive([401, 403, 502, 502, 502, last], agent=agent)
            self.assertTrue(scoring.retryable(caught.exception))
            self.assertFalse(workers.blocked(self.out))
            attempt = max(self.folder.glob('attempt-*'))
            log = attempt/'alarm-001/routes.jsonl'
            self.assertEqual([json.loads(line)['route'] for line in log.read_text().splitlines()],
                             ['a', 'b', 'c', 'c', 'c', 'c'])
            self.assertFalse((self.folder/'scored.json').exists())
        with self.assertRaisesRegex(scoring.CodexFailure, 'login'):
            self.drive([401, 403, 502, 502, 502, 403], agent=agent)
        self.assertTrue(workers.blocked(self.out))

    def test_unclassified_error_blocks_replay(self):
        with self.assertRaises(ValueError):
            self.drive([ValueError('unclassified')])
        self.assertTrue(workers.blocked(self.out))
        self.assertFalse(scoring.can_attempt(self.out, self.folder))
        self.assertFalse((self.folder/'scored.json').exists())

    def test_outage_during_shutdown_requires_an_unresolved_request(self):
        alarm = self.folder/'attempt-1/alarm-001'
        alarm.mkdir(parents=True)
        (alarm/'turns.jsonl').write_text(json.dumps(dict(stage='review', status='failed'))+'\n')
        (alarm/'http.jsonl').write_text(json.dumps(dict(stage='review', error='ConnectionError'))+'\n')
        self.assertTrue(scoring.interrupted_request(alarm.parent))
        with (alarm/'http.jsonl').open('a') as stream:
            print(json.dumps(dict(stage='review', http=200)), file=stream)
        self.assertFalse(scoring.interrupted_request(alarm.parent))

    def test_recovered_outage_uses_attempt_start_and_failed_turn_time(self):
        attempt = self.folder/'attempt-1'
        alarm = attempt/'alarm-001'
        alarm.mkdir(parents=True)
        scoring.save(attempt/'start.json', dict(start=100.25))
        (alarm/'turns.jsonl').write_text(json.dumps(dict(stage='review', status='failed',
                                        at='1970-01-01T00:01:52.750+00:00'))+'\n')
        (alarm/'http.jsonl').write_text(json.dumps(dict(stage='review', http=503))+'\n')
        self.assertTrue(scoring.can_attempt(self.out, self.folder))
        failure = scoring.read(attempt/'failure.json')
        self.assertEqual((failure['start'], failure['end']), (100.25, 112.75))
        self.assertTrue(failure['recovered_from_logs'] and failure['retryable'])
        self.assertFalse((self.folder/'scored.json').exists())
