"""CPU-only A/B integration tests using the real v004 transport and fake HTTP/robot."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(HERE.parent/'run_20261231_open200_r2r600_01'),
                str(ROOT), str(ROOT/'tests')]

import arms
from test_branch_recovery import choice, handoff, observe
import test_v3b_failures as fixture


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


class Interventions(unittest.TestCase):
    def drive(self, arm, replies, budget=500):
        ref = fixture.FailureScoring()
        ref.setUp()
        self.addCleanup(ref.doCleanups)
        ref.pool._secret = [('mock', 'https://mock.invalid/v1/responses', 'mock')]
        episode, agent = arms.install(arm)
        with patch.object(fixture, 'ApiEpisode', episode):
            ref.drive(replies, budget=budget, agent=agent)
        attempt, = ref.folder.glob('attempt-*')
        self.alarm = attempt/'alarm-001'
        self.world = ref.world
        self.events = lines(attempt/'events.jsonl')
        self.opened = ref.host.factory.opened
        return json.loads((ref.folder/'scored.json').read_text())['result']

    def test_restart_keeps_active_command_without_recovery_calls(self):
        result = self.drive('A1', [observe(3), 'deviation'])
        self.assertEqual(self.opened, [self.world.instruction]*2)
        self.assertEqual(self.world.actions, [1, 1, 1, 0])
        self.assertEqual(result['external_moves'], 0)
        self.assertEqual(result['decisions'][0]['strategy'], 'restart')
        self.assertEqual({r['stage'] for r in lines(self.alarm/'turns.jsonl')}, {'review'})

    def test_rewrite_accepts_hidden_rejects_takeover_and_forward(self):
        result = self.drive('A2', [observe(3), 'uncertain', choice('takeover', 'hidden', 1),
                                   choice('rewrite', 'hidden'), 'chosen', ('forward', {'count': 1}),
                                   ('turn', dict(direction='left', count=1)), handoff(4)])
        self.assertEqual(self.world.actions, [1, 1, 1, 2, 0])
        self.assertEqual(result['decisions'][0]['strategy'], 'rewrite')
        self.assertEqual(result['external_moves'], 1)
        self.assertNotEqual(*self.opened)

    def test_takeover_even_if_visible_needs_earlier_anchor_and_motion(self):
        result = self.drive('A3', [observe(1, 3), 'deviation', choice('takeover', 'visible', 3),
                                   choice('takeover', 'visible', 1), 'chosen', handoff(3, True),
                                   ('forward', {'count': 1}), handoff(4, True)])
        self.assertEqual(result['decisions'][0]['choice']['fork_frame'], 1)
        self.assertEqual(self.world.actions, [1, 1, 1, 1, 0])
        self.assertEqual(result['external_moves'], 1)

    def test_backtrack_fallback_records_reason(self):
        for reason in ('early_stop', 'no_anchor'):
            with self.subTest(reason=reason):
                result = self.drive('A3', [observe(1, 3), 'deviation', choice(), choice('rewrite', reason),
                                           'chosen', handoff(3)])
                decision = result['decisions'][0]
                self.assertEqual(decision['strategy'], 'rewrite')
                self.assertEqual(decision['choice']['fallback_reason'], reason)

    def test_no_anchor_requires_historical_inspection(self):
        fallback = choice('rewrite', 'no_anchor')
        self.drive('A3', [observe(3), 'deviation', fallback, observe(1), fallback, 'chosen', handoff(3)])
        log = lines(self.alarm/'recovery/context.jsonl')
        self.assertIn('error', log[0])
        self.assertEqual(log[2]['result']['fallback_reason'], 'no_anchor')

    def test_full_control_commits_stop_exactly_once(self):
        result = self.drive('A4', [observe(3), 'deviation', handoff(3),
                                   ('forward', {'count': 2}), ('stop', {'frame': 4}),
                                   ('stop', {'frame': 5})], budget=6)
        self.assertEqual(self.opened, [self.world.instruction])
        self.assertFalse((self.alarm/'handoff.json').exists())
        self.assertEqual(self.world.actions, [1, 1, 1, 1, 1, 0])
        self.assertEqual((result['steps'], result['external_moves'], result['success']), (6, 2, 1))
        self.assertEqual(result['stop_reason'], 'external_stop')
        self.assertEqual(result['decisions'][0]['next_actor'], 'none')
        self.assertTrue(result['decisions'][0]['allow_external_stop'])
        self.assertFalse(any(e['kind']=='adopt' for e in self.events))

    def test_full_control_can_spend_only_remaining_action_on_stop(self):
        result = self.drive('A4', ['deviation', ('stop', {'frame': 3}), observe(3),
                                   ('stop', {'frame': 3})], budget=4)
        self.assertEqual((result['steps'], result['external_moves'], result['success']), (4, 0, 1))
        self.assertEqual(self.world.actions, [1, 1, 1, 0])
        self.assertEqual(result['stop_reason'], 'external_stop')

    def test_full_control_no_synthetic_stop_at_budget(self):
        result = self.drive('A4', [observe(3), 'uncertain', ('forward', {'count': 2})], budget=5)
        self.assertEqual(self.world.actions, [1]*5)
        self.assertEqual((result['stop_reason'], result['steps'], result['success']), ('budget', 5, 0))
        self.assertEqual(result['external_moves'], 2)

    def test_full_control_text_exit_is_scored_failure(self):
        result = self.drive('A4', [observe(3), 'deviation', 'done', 'still done'])
        self.assertEqual(self.world.actions, [1, 1, 1])
        self.assertEqual(result['policy_failure'], 'missing_handoff')
        self.assertEqual(result['decisions'][0]['terminal'], 'missing_stop')
        self.assertEqual((result['success'], result['spl']), (0, 0.))

    def test_false_alarm_releases_unchanged_proposal(self):
        for arm in ('V', 'A1', 'A2', 'A3', 'A4', 'B1'):
            with self.subTest(arm=arm):
                result = self.drive(arm, ['false_alarm'])
                self.assertEqual((result['takeovers'], result['steps']), (0, 4))
                self.assertEqual(self.opened, [self.world.instruction])
                self.assertEqual(result['decisions'][0]['option'], 'A')
                self.assertEqual(self.world.actions, [1, 1, 1, 0])

    def test_route_only_does_not_review_stop_alarm(self):
        result = self.drive('B2', [])
        self.assertEqual(result['decisions'], [])
        self.assertEqual(self.world.actions, [1, 1, 1, 0])
        batch, = (e for e in self.events if e['kind']=='alarm_batch')
        self.assertEqual(batch['enabled'], [])
        self.assertEqual(batch['windows'], [dict(frame=3, source='stop')])

    def test_delayed_route_alert_polled_at_stop_is_still_route(self):
        rows = [dict(observed_at=20, reason='route'), dict(observed_at=30, reason='stop')]
        for arm, expected in [('B1', [rows[1]]), ('B2', [rows[0]]), ('A1', rows)]:
            monitor = object.__new__(arms.ArmMonitor)
            monitor.trace = SimpleNamespace(frame=30, event=Mock())
            monitor.arm = arm
            with patch.object(arms.ParallelMDW, 'check', return_value=rows):
                self.assertEqual(monitor.check({'actions': ['stop']}), expected)

    def test_no_veto_preserves_review_and_same_thread(self):
        result = self.drive('B3', [observe(3), 'false_alarm', choice(), 'chosen', handoff(3)])
        self.assertEqual(result['takeovers'], 1)
        self.assertEqual(result['decisions'][0]['verdict'], 'forced_false_alarm')
        self.assertEqual(json.loads((self.alarm/'review.json').read_text())['verdict'], 'false_alarm')
        self.assertEqual(len({r['thread'] for r in lines(self.alarm/'turns.jsonl')}), 1)
        self.assertEqual(len(self.opened), 2)

    def test_no_veto_respects_three_intervention_cap(self):
        ask = fixture.ask
        def stop_alarm(trace, job, *a, **kw):
            out = ask(trace, job, *a, **kw)
            return dict(out, answer='C') if job == 'stop' else out
        # The restarted expert immediately proposes STOP again in the same frame.
        with patch.object(fixture, 'ask', stop_alarm):
            result = self.drive('B3', [observe(3), 'false_alarm', choice(), 'chosen', handoff(3)]*3)
        self.assertEqual((result['takeovers'], len(self.opened)), (3, 4))
        self.assertEqual(self.world.actions, [1, 1, 1, 0])
        self.assertEqual(sum(e['kind']=='alarm_batch' for e in self.events), 4)

    def test_prompt_and_tool_isolation(self):
        from routes import Thread
        prompts = json.loads((HERE.parent/'locked.json').read_text())['protocol']['navigation_prompts']
        original = Thread(prompts['base'], None, None).tools
        for arm in arms.ARMS:
            current = arms.prompts_for(arm, prompts)
            self.assertEqual(current['review'], prompts['review'])
            self.assertEqual(current, arms.prompts_for(arm, current))
            tools = {t['function']['name']: t['function'] for t in arms.recovery_tools(arm, original)}
            if arm == 'A4':
                self.assertEqual(set(tools), {'observe', 'turn', 'forward', 'stop'})
            if arm == 'A2':
                self.assertNotIn('forward', tools)
                mode = tools['choose_recovery']['parameters']['properties']['mode']
                self.assertEqual(mode['enum'], ['rewrite'])
        self.assertEqual(original, Thread(prompts['base'], None, None).tools)
        self.assertEqual(arms.prompts_for('V', prompts), prompts)


if __name__ == '__main__':
    unittest.main()
