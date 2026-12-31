"""Local integration through the actual V1 request, Responses tool harness and episode runtime."""
import io
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
import requests

from core.evo_recovery import alarm_review_once as v1, structured
from core.evo_recovery.branch_episode import BranchEpisode, MDWMonitor, SolAgent
from core.evo_recovery.branch_recovery import LiveReview, alarm_snapshot, compose
from core.evo_recovery.mdw_reader import MDWReader
from core.evo_recovery.memory import Trace
from test_evo_recovery import Expert, World, cfg


class RGBWorld(World):
    def image(self):
        return Image.new('RGB', (4, 4), (self.obs, 10, 20))


class Sessions(Expert):
    def __init__(self):
        self.opened = []

    def open(self, instruction, history, trace):
        self.opened.append((instruction, history, trace.frame))
        return super().open(instruction, history, trace)


def reader(trace, job, frames, data, system, **fmt):
    if job == 'initial':
        answer = dict(fact='stopped in wrong room', cuts=[3, 4], verdict='off', evidence=3,
                      forks=[dict(at=1, exits=['door', 'hall'], choice=2, via=3)], proof=[])
    elif job == 'segment':
        answer = dict(fact='walking', verdict='ON_ROUTE', evidence=frames[-1], forks=[], proof=[])
    elif job == 'stop':
        answer = 'B'
    else:
        raise AssertionError(job)
    return dict(frames=frames, data=data, answer=answer)


def observe(*frames):
    return 'observe', dict(frames=list(frames))


def choice(mode='rewrite', reason='visible', anchor=-1):
    return 'choose_recovery', dict(mode=mode, reason=reason, branch='door', fork_frame=anchor)


def handoff(frame, physical=False, **changes):
    return 'handoff', dict(dict(frame=frame, aligned=True, at_fork=physical,
                                 recovery='' if physical else 'Next door.',
                                 resume_goal=1 if physical else 2,
                                 adapted_goal='Next door.' if physical else ''), **changes)


class TestBranchRecovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.world, self.expert = RGBWorld(), Sessions()
        self.calls = []

    def episode(self, steps=(), verdict='deviation', faults=None, **kwargs):
        steps = iter(steps)
        policy = dict(endpoint='https://test.invalid/v1/responses', model='gpt-6.2-sol', effort='high')

        def post(session, url, **options):
            self.assertFalse(session.trust_env)
            self.assertFalse(options['allow_redirects'])
            self.assertEqual(options['timeout'], (600, 1200))
            body = options['json']
            # The live transport appends to the same history list after each response.
            self.calls.append(deepcopy(body))
            if faults and len(self.calls) in faults:
                fault = faults[len(self.calls)]
                if isinstance(fault, Exception):
                    raise fault
                return SimpleNamespace(status_code=fault, headers={})
            if 'tools' not in body:
                self.assertEqual(body['instructions'], v1.SYSTEM)
                out = [dict(type='message', content=[dict(type='output_text', text=verdict)])]
            else:
                self.assertFalse(body['parallel_tool_calls'])
                name, args = next(steps)
                out = [dict(type='function_call', name=name, call_id=str(len(self.calls)),
                            arguments=json.dumps(args))]
            response = dict(status='completed', model=body['model'], reasoning=body['reasoning'],
                            output=out, usage=dict(input_tokens=20, output_tokens=2))
            return SimpleNamespace(status_code=200, json=lambda: response)

        with patch.object(requests.Session, 'post', new=post):
            return BranchEpisode(self.root, self.world, self.expert, reader, SolAgent('dummy', policy),
                                 cfg(**dict(dict(budget=30, max_interventions=3), **kwargs))).run()

    def test_false_alarm_resumes_exact_pending_stop(self):
        result = self.episode(verdict='false_alarm')
        self.assertEqual(self.world.actions, [1, 1, 1, 0])
        self.assertEqual(len(self.expert.opened), 1)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(result['decisions'][0]['discarded'], [])
        self.assertEqual(result['takeovers'], 0)

    @patch('core.recovery_responses.time.sleep')
    def test_network_retries_preserve_v1_and_never_repeat_motion(self, sleep):
        faults = {1: requests.ConnectionError(), 2: 502, 3: requests.ReadTimeout(),
                  4: 503, 5: 504, 9: 429, 10: requests.Timeout(), 11: 502, 12: 503, 13: 504}
        result = self.episode([observe(3), ('turn', dict(direction='right', count=2)),
                               choice(), handoff(5)], faults=faults)
        self.assertTrue(all(x == self.calls[0] for x in self.calls[:6]))
        self.assertTrue(all(x == self.calls[8] for x in self.calls[8:14]))
        self.assertEqual((sleep.call_count, result['external_moves']), (10, 2))
        self.assertEqual(self.world.actions, [1, 1, 1, 3, 3, 1, 0])

    @patch('core.recovery_responses.time.sleep')
    def test_auth_error_stops_without_retry(self, sleep):
        with self.assertRaisesRegex(RuntimeError, 'HTTP 401'):
            self.episode(faults={1: 401})
        self.assertEqual((len(self.calls), sleep.call_count), (1, 0))

    def test_uncertain_enters_recovery_and_preserves_verdict(self):
        result = self.episode([observe(3), choice(), handoff(3)], verdict='uncertain')
        decision = result['decisions'][0]
        self.assertEqual((decision['verdict'], decision['strategy']), ('uncertain', 'rewrite'))
        self.assertEqual((result['takeovers'], len(self.calls)), (1, 4))
        self.assertEqual(self.expert.opened[-1], ('Next door. Stop.', [], 3))
        state = json.loads(self.calls[1]['input'][0]['content'][0]['text'])
        self.assertEqual(state['review_verdict'], 'uncertain')

    def test_long_takeover_uses_only_episode_budget(self):
        steps = [observe(1, 3), choice('takeover', 'hidden', 1)]
        steps.extend(('forward', dict(count=1)) for _ in range(49))
        steps.append(handoff(52, True))
        result = self.episode(steps, budget=54)
        self.assertEqual((result['takeovers'], result['external_moves']), (1, 49))
        self.assertEqual(self.expert.opened[-1], ('Next door. Stop.', [], 52))
        self.assertEqual(self.world.actions[-2:], [1, 0])

    def test_turn_then_rewrite_with_history_and_clean_restart(self):
        result = self.episode([observe(3), ('turn', dict(direction='right', count=2)),
                               observe(1, 4), choice(), handoff(5)])
        self.assertEqual(self.world.actions, [1, 1, 1, 3, 3, 1, 0])
        self.assertEqual(self.expert.opened[-1], ('Next door. Stop.', [], 5))
        self.assertEqual(result['decisions'][0]['strategy'], 'rewrite')
        self.assertEqual((result['takeovers'], result['external_moves']), (1, 2))
        self.assertEqual(len(self.calls), 6)
        self.assertEqual(sum(p['type'] == 'input_image' for p in self.calls[0]['input'][0]['content']), 4)
        first = self.calls[1]
        self.assertEqual([p['type'] for p in first['input'][0]['content']], ['input_text'])
        self.assertEqual({t['name'] for t in first['tools']},
                         {'observe', 'turn', 'choose_recovery', 'forward', 'handoff'})
        self.assertIn('memory', json.loads(first['input'][0]['content'][0]['text']))
        replies = [x for x in self.calls[-1]['input'] if x.get('type') == 'function_call_output']
        self.assertEqual([[p['text'] for p in r['output'][1:] if p['type'] == 'input_text']
                          for r in replies], [['F3 (current)'], ['F4', 'F5 (current)'], ['F1', 'F4'], []])
        self.assertEqual([sum(p['type'] == 'input_image' for p in r['output']) for r in replies],
                         [1, 2, 2, 0])

    def test_m192_observe_and_per_step_motion_feedback(self):
        result = self.episode([
            observe(), ('turn', dict(direction='right', count=10)), observe(),
            choice('takeover', 'hidden', 1), ('forward', dict(count=2)), handoff(15, True)])
        self.assertEqual((result['external_moves'], self.errors()), (12, 0))
        replies = [x['output'] for x in self.calls[-1]['input'] if x.get('type') == 'function_call_output']
        self.assertEqual([sum(p['type'] == 'input_image' for p in parts) for parts in replies],
                         [4, 10, 8, 0, 2])
        self.assertEqual(json.loads(replies[0][0]['text'])['frames'], [0, 1, 2, 3])
        self.assertEqual(json.loads(replies[1][0]['text'])['frames'], list(range(4, 14)))
        self.assertEqual(json.loads(replies[2][0]['text'])['frames'][-2:], [12, 13])
        self.assertEqual([p['text'] for p in replies[4][1:] if p['type'] == 'input_text'],
                         ['F14', 'F15 (current)'])

    def test_only_views_shown_in_recovery_can_authorize_motion_and_return_anchor(self):
        result = self.episode([
            observe(-1), observe(1, 4), observe(True), observe(*range(9)),
            ('turn', dict(direction='right', count=1)), choice(),
            observe(3), choice('takeover', 'hidden', 1), observe(1),
            choice('takeover', 'hidden', 1), ('forward', dict(count=1)), handoff(4, True)])
        self.assertEqual(self.errors(), 7)
        self.assertEqual(result['external_moves'], 1)
        replies = [x for x in self.calls[-1]['input'] if x.get('type') == 'function_call_output']
        self.assertEqual([sum(p['type'] == 'input_image' for p in r['output']) for r in replies],
                         [0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 1])

    def test_physical_backtrack_requires_return_alignment_and_latest_view(self):
        result = self.episode([
            observe(1, 3),
            ('turn', dict(direction='right', count=1)),
            choice('takeover', 'hidden', 1), handoff(4, True),
            ('forward', dict(count=2)), handoff(6, True, at_fork=False),
            ('turn', dict(direction='left', count=1)),
            handoff(6, True), handoff(7, True, aligned=False), handoff(7, True)])
        self.assertEqual(self.world.actions, [1, 1, 1, 3, 1, 1, 2, 1, 0])
        self.assertEqual(self.expert.opened[-1], ('Next door. Stop.', [], 7))
        self.assertEqual(result['decisions'][0]['choice']['fork_frame'], 1)
        self.assertEqual(self.errors(), 4)

    def errors(self):
        rows = (self.root/'alarm-001/recovery/context.jsonl').read_text().splitlines()
        return sum('error' in json.loads(line) for line in rows)

    def test_no_translation_or_double_choice_in_rewrite(self):
        result = self.episode([
            observe(3),
            ('forward', dict(count=1)), choice('rewrite', 'hidden'),
            choice('takeover', 'visible', 1), choice(), choice('takeover', 'hidden', 1),
            ('forward', dict(count=1)), handoff(3, recovery=''), handoff(3, resume_goal=3),
            handoff(3)])
        self.assertEqual(self.errors(), 7)
        self.assertEqual(result['external_moves'], 0)
        self.assertEqual(self.world.actions, [1, 1, 1, 1, 0])

    def test_distant_risky_visible_branch_and_budget_guard(self):
        result = self.episode([
            observe(1, 3),
            choice('takeover', 'distant_ambiguous', 99), choice('takeover', 'distant_ambiguous', 1),
            ('forward', dict(count=3)), ('forward', dict(count=1)), handoff(4, True)], budget=6)
        self.assertEqual(self.errors(), 2)
        self.assertEqual(result['decisions'][0]['strategy'], 'takeover')
        self.assertEqual(result['external_moves'], 1)

    def test_failure_after_motion_cannot_resume_stale_plan(self):
        with self.assertRaises(StopIteration):
            self.episode([observe(3), ('turn', dict(direction='left', count=1))])
        self.assertEqual(self.world.actions, [1, 1, 1, 2])
        self.assertTrue((self.root/'alarm-001/interrupted.json').exists())
        self.assertFalse((self.root/'result.json').exists())

    def test_original_suffix_and_partial_first_goal(self):
        progress = dict(instruction='Enter. Turn left.  Walk to door. Stop beside it.',
                        goals=['Enter.', 'Turn left.', 'Walk to door.', 'Stop beside it.'])
        self.assertEqual(compose(progress, 2, 'Go back.', ''), 'Go back. Turn left.  Walk to door. Stop beside it.')
        self.assertEqual(compose(progress, 2, '', 'Continue straight.'), 'Continue straight. Walk to door. Stop beside it.')

    def test_live_mdw_clock_first_and_later_alarms(self):
        first = dict(fact='off', cuts=[3, 4], verdict='off', evidence=10, forks=[], proof=[])
        second = dict(fact='wrong room', verdict='OFF_ROUTE', evidence=20, forks=[], proof=[])
        records = [first, second, dict(second, evidence=30), 'B']
        output = ''.join(json.dumps(dict(answer=a, prompt_tokens=2, tokens=1))+'\n' for a in records)
        proc = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO(output))
        t = Trace(self.root, 50, thumbnails=False)
        monitor = MDWMonitor(t, World.instruction, MDWReader(proc, {'initial': 'MDW1', 'segment': 'MDW2'}))
        t.observe(Image.new('RGB', (4, 4)))
        for frame in range(1, 41):
            t.observe(Image.new('RGB', (4, 4)), 'expert', 1)
            alarm = monitor.check(dict(actions=['stop' if frame == 40 else 'forward']))
            self.assertEqual(bool(alarm), frame in (20, 30))
            if alarm:
                snap = alarm_snapshot(monitor, False)
                review = LiveReview(snap, t.image)
                self.assertEqual(len(review.frames), 18)
                if frame == 20:
                    self.assertEqual((review.state, review.frames), v1.prepare_input(snap))
                else:
                    self.assertTrue(review.rows[1]['alarm'])
        calls = [json.loads(line) for line in proc.stdin.getvalue().splitlines()]
        self.assertEqual([c['kind'] for c in calls], ['initial', 'segment', 'segment', 'stage'])
        self.assertEqual([c['system'] for c in calls[:2]], ['MDW1', 'MDW2'])
        self.assertNotIn('latest_fork', calls[1]['data']['prior'])
        for call in calls[:3]:
            fields = call['schema']['properties']
            self.assertEqual(fields['evidence'], dict(type='integer', enum=call['frames']))
            self.assertEqual(fields['proof']['items'], dict(type='integer'))
            self.assertEqual(fields['forks']['items']['properties']['choice'], dict(type='integer'))
        self.assertEqual(structured.SCHEMA['properties']['evidence'], dict(type='integer'))
        self.assertIsNone(calls[-1]['schema'])


if __name__ == '__main__':
    unittest.main()
