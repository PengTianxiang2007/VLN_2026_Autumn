"""R2R retry accounting with temporary files and no worker processes."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

RUN = (Path(__file__).resolve().parents[1] / 'experiments/agent_recovery/api_branch_v003'
       / 'run_20261230_v3b_r2r300_01')
with patch.object(sys, 'path', [str(RUN), *sys.path]), patch.dict(sys.modules):
    for name in ('prepare', 'handoff', 'routes', 'runner', 'watch', 'report', 'collect', 'efficiency'):
        sys.modules.pop(name, None)
    import runner, watch, report
    from efficiency import ledger


class R2RRetry(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.out = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.multiple(runner, HERE=self.out, OUT=self.out, PAIRS=[]))
        stack.enter_context(patch.object(runner.shared, 'BASE', None))
        (self.out/'cohort.csv').write_text('episode\n1\n2\n')
        self.scores = runner.Scores(['1', '2'])
        self.native, self.recovery = runner.GROUPS
        self.scores.refs[self.recovery] = {'1': {}, '2': {}}
        for g in runner.GROUPS:
            (self.out/'native'/g/'episodes').mkdir(parents=True)
            (self.out/g/'episodes').mkdir(parents=True)
            runner.save(self.out/g/'native.json', dict(budget=500, episodes=self.scores.refs[g]))

    def failures(self, root, eid, count):
        for n in range(1, count+1):
            attempt = root/'episodes'/eid/f'attempt-{n}'
            attempt.mkdir(parents=True)
            runner.save(attempt/'failure.json', dict(retryable=True))

    def test_sixth_attempt_stays_eligible_until_it_fails(self):
        for root in [self.out/'native'/self.native, self.out/self.recovery]:
            self.failures(root, '1', 6)
            self.failures(root, '2', 5)
            (root/'episodes/2/attempt-6').mkdir()
            row = self.scores.summary(root.name, [])
            self.assertEqual((row['remaining'], row['exhausted']), (1, ['1']))
            self.assertEqual(row['phase'], 'native' if root.name == self.native else 'recovery')

    def test_unscored_exhausted_ids_stop_dispatch_and_watch(self):
        for root in [self.out/'native'/self.native, self.out/self.recovery]:
            for eid in self.scores.ids:
                self.failures(root, eid, 6)
        (self.out/'returned.json').touch()
        with patch.object(runner, 'Scores', return_value=self.scores), \
                patch.multiple(watch, OUT=self.out, CTL=self.out, rxr=lambda: True), \
                patch.object(runner.subprocess, 'Popen', side_effect=AssertionError('unexpected restart')):
            runner.dispatch(self.scores.ids, None, None)
            watch.run()
        for name in ['status.json', 'watch.json']:
            state = runner.read(self.out/name)
            self.assertEqual((state['phase'], state['reason'], state['scored']),
                             ('interrupted', 'attempts_exhausted', 0))
            for group in state['groups'].values():
                self.assertEqual(group['exhausted'], ['1', '2'])
        self.assertFalse((self.out/'done').exists())

    def test_reports_preserve_unknown_segments_and_recover_older_timestamps(self):
        group = self.recovery
        run = self.out/group
        runner.save(self.out/'status.json', dict(phase='running', scored=1, total=2,
                    groups={group:dict(total=2, active={})}))
        base = dict(success=1, spl=0.5)
        runner.save(run/'native.json', dict(episodes={i:dict(base, subset='R2R') for i in ('1','2')}))
        runner.save(run/'summary.json', dict(baseline=base, recovery=base, rescued=0, harmed=0,
                    in_progress=[dict(episode='2', start=140)], technical_interruptions=[]))
        (run/'paired.csv').write_text(
            'episode,seed,elapsed_s,success,spl,steps,alarms,strategies,takeovers,moves_each,moves,'
            'first_takeover_to_score_s,sol_full_success,sol_full_spl,sol_full_moves,sol_full_s\n'
            '1,100,5,1,0.5,10,0,,0,,0,,NA,NA,NA,NA\n')
        one = run/'episodes/1'
        self.failures(run, '1', 2)
        self.failures(run, '2', 1)
        (run/'episodes/2/attempt-2').mkdir()
        runner.save(one/'scored.json', dict(finished=130))
        for n in (1,2):
            attempt = one/f'attempt-{n}'
            runner.save(attempt/'start.json', dict(start=100 if n==1 else 115))
            (attempt/'events.jsonl').write_text(json.dumps(dict(kind='takeover', seconds=3))+'\n')
        alarm = one/'attempt-1/alarm-001'
        alarm.mkdir()
        (alarm/'turns.jsonl').write_text(json.dumps(dict(stage='review', status='failed',
                                        at='1970-01-01T00:01:50Z'))+'\n')
        with patch.multiple(report, HERE=self.out, RAW=self.out), patch.object(report.time, 'time', return_value=150):
            done, live = report.snapshot()
        self.assertEqual((done['含中断总历时秒数'],done['此前中断分段秒数']), (30, '10.0 NA'))
        self.assertEqual((live['含中断总历时秒数'],live['此前中断分段秒数']), ('NA', 'NA'))
        for n, expected in [(1,(10,7)), (2,(None,None))]:
            attempt = one/f'attempt-{n}'
            tables = ledger.c.parse_attempt(group,attempt,{},runner.read(attempt/'failure.json'),{},150)
            row = tables['episodes'][0]
            self.assertEqual((row['elapsed_seconds'],row['first_takeover_to_end_s']), expected)
