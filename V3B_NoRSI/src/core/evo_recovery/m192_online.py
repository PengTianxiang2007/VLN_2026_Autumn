"""Causal adapter for the locked M192 prompts, checkpoint clock and memory writers."""
import io

from . import ACTIONS, simple, structured, route_review_interval as interval, route_review_stop
from .m192_memory import history, new_memory
from .memory import save


class LiveMonitor:
    """Read a prefix once, synchronously, before committing the pending action."""
    def __init__(self, trace, instruction, ask, *, checkpoints=None):
        self.trace, self.ask = trace, ask
        self.checkpoints = checkpoints or simple.checkpoints
        self.memory = new_memory(instruction)
        self.memory.update(capture='rgb', handoffs=[])
        self.actions = []
        self.origin = 0

    def _stop(self, start, end):
        def stage(ids, data):
            return self.ask(self.trace, 'stop', ids, data, interval.STAGE,
                            labels={32:'A', 33:'B', 34:'C', 35:'D'})

        def approach(ids, data):
            return self.ask(self.trace, 'approach', ids, data, route_review_stop.SYSTEM,
                            schema=route_review_stop.SCHEMA)

        # The trace already logs each constituent request.
        return interval.finish(self.memory, self.actions, start, end, log=io.StringIO(),
                               whole=None, stage=stage, approach=approach)

    def _review(self, start, end, stop):
        m, a = self.memory, self.actions
        if not history(m):
            ids, data = structured.review_input(m, a, start, end, stop)
            answer = self.ask(self.trace, 'initial', ids, data, structured.SYSTEM,
                              schema=structured.SCHEMA)['answer']
            row = structured.update(m, ids, data, answer, a)
            if stop:
                m['progress']['arrival'] = dict(frame=end, verdict=row['verdict'], views=ids)
            return row
        if stop:
            return self._stop(start, end)
        ids, data = interval.review_input(m, a, start, end)
        answer = self.ask(self.trace, 'segment', ids, data, interval.SEGMENT,
                          schema=interval.followup_schema(len(data['goals'])),
                          fixed_spacing=interval.FIXED_SPACING)['answer']
        verdict = {'ON_ROUTE':'ok', 'OFF_ROUTE':'off'}[answer['verdict']]
        return structured.update(m, ids, dict(data, proposed_stop=False), dict(answer, verdict=verdict), a)

    def check(self, plan, *, force=False):
        if force:
            raise ValueError('M192 only reviews native checkpoints')
        return self._advance(plan['actions'][0] == 'stop', external=False)

    def moved(self, action):
        if self.trace.rows[-1]['executed'] != action:
            raise RuntimeError('Physical action was not executed')
        self._advance(False, external=True)
        return history(self.memory)[-1]

    def _due(self, stop):
        t = self.trace.frame
        for row in self.trace.rows[len(self.actions)+1:]:
            self.actions.append(ACTIONS.index(row['executed']))
        if len(self.actions) != t or 0 in self.actions:
            raise RuntimeError('Cannot supervise after a committed STOP')
        # Reuse the exact M192 schedule. The new clock origin only matters if a
        # proposed STOP was withdrawn. It does not reset evidence or time.
        tail = self.actions[self.origin:]
        return stop or any(e == len(tail) for _,e,_ in self.checkpoints(tail))

    def _advance(self, stop, external):
        if not self._due(stop):
            return []
        t = self.trace.frame
        timeline = history(self.memory)
        start = timeline[-1]['end'] if timeline else 0
        row = self._review(start, t, stop)
        if stop:
            self.origin = t
        row.update(observed_at=t, decided_at=t, during_recovery=external)
        self.trace.event('review', **row)
        # The active controller owns external steps. Never nest interventions.
        return [row] if row['alarm'] and not external else []

    def boundary(self, frame, kind):
        self.memory['handoffs'].append(dict(frame=frame, kind=kind))

    def close(self):
        # Never infer arrival or mark progress just because the action budget ended.
        rows = self.trace.rows
        timeline = history(self.memory)
        start = timeline[-1]['end'] if timeline else 0
        end = len(rows)-1-int(rows[-1]['executed']=='stop')
        if end > start:
            self.memory['unreviewed'] = dict(start=start, end=end,
                executed=''.join(r['executed'][0].upper() for r in rows[start+1:end+1]))
        save(self.trace.root/'memory.json', self.memory)
