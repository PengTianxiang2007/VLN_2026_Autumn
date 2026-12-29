"""One unexecuted test at the alarm. A single continuation with or without movement."""
from contextlib import ExitStack
from time import perf_counter

from core.evo_continuation.episode import hash_json
from core.evo_continuation.reentry import letters
from core.evo_recovery.memory import save
from core.evo_resume.anchor import select
from core.evo_turnback.controller import Turnback, action
from .policy import choose


def replace_proposal(judge, trace, actions, checks, pending, probe):
    """Replace the last candidate. The old candidate is never treated as a past observation."""
    assert checks[-1]['t'] == trace.frame and checks[-1]['alarm']
    assert probe['generated'] and probe['instruction'] == pending['instruction']
    if probe['actions'] == pending['actions']:
        return 'still', 'identical', None
    if 'stop' in probe['actions']:
        return 'cleared', 'stop', None
    hypothetical = checks[:-1]
    alarm = judge.check(trace, actions, probe, hypothetical, job='counter')
    result = hypothetical[-1]
    assert len(hypothetical) == len(checks) and result['t'] == trace.frame
    assert result['frames'] == checks[-1]['frames'] and result['alarm'] == alarm
    return ('still' if alarm else 'cleared'), 'scored', result


class Reconsider(Turnback):
    """A deployable policy. The training harness can invert a decision for exploration."""

    def run(self, bank, *, flip=False, commit=None):
        self.world.reset()
        self.trace.observe(self.world.image())
        text = self.world.instruction
        with ExitStack() as stack:
            native = self.expert.open(text, [], None)
            stack.callback(native.close)
            pending = self._pause(native)
            start = perf_counter()
            t = self.trace.frame
            common = dict(seed=self.world.seed, budget=500, expert=self.expert.name, instruction=text,
                          t=t, prefix_actions=letters(self.actions), prefix=self.trace.prefix.hexdigest(),
                          checks=self.checks, monitor_seconds=sum(d for _, d in self.trace.calls),
                          prefix_seconds=start-self.trace.start, policy=hash_json(bank),
                          alarm=pending is not None, flip=flip, prefix_calls=self.expert_calls)
            if pending is None:
                q = dict(self.world.score(), actions=letters(self.actions), steps=t, moves=0,
                         handback=None, slots=[], elapsed=0., calls=0, plan='A')
                return dict(common, b=None, rewind='', plan='A', choice='A', context=None, reason=None,
                            outcomes={'live': q}, counter=None, probe_stop_source=None, handback_seconds=None, probe_seconds=0., counter_seconds=0.,
                            decision_seconds=0., expert_calls=self.expert_calls)
            anchor = select(self.trace, self.actions, self.checks)
            b = anchor['frame'] if anchor else None
            whole = letters(anchor['actions']) if anchor else ''
            before = perf_counter()
            session, probe = self._fresh(self.trace, text, stack)
            probe_seconds = perf_counter()-before
            context, reason, counter = replace_proposal(
                self.reader, self.trace, self.actions, self.checks, pending, probe)
            choice = choose(bank, context, bool(whole), flip)
            plan = action(whole, 'arrival' if choice == 'V' else 'clear')
            lock = dict(common, b=b, rewind=whole, plan=plan, choice=choice,
                        pending=pending['actions'], probe=probe['actions'], probe_seconds=probe_seconds,
                        context=context, reason=reason, counter=counter,
                        probe_stop_source=(probe.get('stop_source') if probe['actions'][0] == 'stop' else
                                           'later' if 'stop' in probe['actions'] else None),
                        counter_seconds=sum(d for k, d in self.trace.calls if k == 'counter'))
            save(self.root/'lock.json', lock)
            if commit:
                commit({k: lock[k] for k in ('t','b','prefix','pending','probe','context','reason',
                                              'policy','choice','plan','rewind','flip')})
            decision = perf_counter()-start
            before = self.expert_calls
            with self.expert.isolate(), ExitStack() as branch:
                # A continues an existing session in Turnback._execute. Here the paused
                # session is the probe itself, so D never draws a second first proposal.
                cmd = plan if choice == 'V' else 'A'
                q = self._execute('live', cmd, (session, probe), b, branch)
            elapsed = perf_counter()-start
            q.update(plan=plan, calls=self.expert_calls-before)
            assert self.expert_calls == common['prefix_calls']+1+q['calls']
            return dict(lock, outcomes={'live': q}, handback_seconds=elapsed, decision_seconds=decision, expert_calls=self.expert_calls)
