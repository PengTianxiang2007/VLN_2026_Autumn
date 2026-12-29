"""Development comparison only: exchange the first adopted D for its simultaneous C."""
import json
from pathlib import Path

from . import m192_control as h4
from .m192_online import LiveMonitor


class Prefix:
    def __init__(self, base, live):
        self.base, self.live = base, live
        self.answers = self.rows()
        self.changed = False

    def rows(self):
        with (self.base/'events.jsonl').open() as f:
            for line in f:
                entry=json.loads(line)
                if entry['kind']=='inference' and entry['job']!='invalid_response':
                    yield entry

    def __call__(self, trace, job, frames, data, system, **fmt):
        if self.changed:
            return self.live(trace,job,frames,data,system,**fmt)
        old=next(self.answers)
        assert old['frame']==trace.frame and old['job']==job
        assert old['frames']==frames and old['data']==data
        for frame in frames:
            assert trace.image(frame).read_bytes()==(self.base/'rgb'/f'{frame:04d}.png').read_bytes()
        row=dict(frames=frames,data=data,answer=old['answer'])
        trace.event('inference', job=job, frame=trace.frame, elapsed=0., cached='matched_H4', **row)
        return row


class DropOneReference(h4.Recovery):
    def choose(self, plan, reviews, target, moves, draft, proposals):
        choice=super().choose(plan,reviews,target,moves,draft,proposals)
        if not self.ask.changed and choice=='D':
            assert proposals['C']['instruction']==proposals['D']['instruction']
            assert proposals['C']['frames']==[self.trace.frame]
            assert len(proposals['D']['frames'])==2
            self.ask.changed=True
            self.ask.answers.close()
            self.trace.event('contrast', frame=self.trace.frame, recorded='D', imposed='C')
            return 'C'
        return choice


class RecoveryEpisode(h4.RecoveryEpisode):
    version='M192-H4-D-to-C'

    def _monitor(self, restored=None):
        assert self.expert.name=='asenavln'
        run=self.trace.root.parents[1]/'h4-dev-asenavln'
        source=run/'source'
        for name in ('m192_control','m192_online','experts','runtime'):
            assert (source/(name+'.py')).read_bytes()==Path(h4.__file__).with_name(name+'.py').read_bytes()
        ask=Prefix(run/self.trace.root.name, self.local)
        self.monitor=LiveMonitor(self.trace,self.world.instruction,ask)
        self.control=DropOneReference(self.monitor,ask,self.expert,self.cfg.max_moves)
