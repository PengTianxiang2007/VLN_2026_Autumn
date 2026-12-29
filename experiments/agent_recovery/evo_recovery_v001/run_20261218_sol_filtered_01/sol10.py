"""Revisit the first proposed release once with views of the approach, before any state change."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

spec = spec_from_file_location('release_parent', Path(__file__).with_name('sol02.py'))
v2 = module_from_spec(spec)
spec.loader.exec_module(v2)
base, MODEL, EFFORT = v2.base, v2.MODEL, v2.EFFORT

ending = 'Use handoff once, then end the turn immediately.'
assert base.PROMPT.count(ending) == 1
base.PROMPT = base.PROMPT.replace(ending,
    'Call handoff. End immediately when it returns done=true. If done=false, '
    'resolve the question it returns and submit handoff again.')


class ReleaseReview(base.Alarm):
    reviewed = False

    def dispatch(self, name, a):
        if (name == 'handoff' and a.get('choice') == 'A' and not self.reviewed
                and not self.ep.decisions and self.final is None and not self.moves
                and a.get('frame') == self.start and self.start in self.seen
                and a.get('evidence') in self.seen):
            m = self.ep.monitor.memory
            frames = [self.start, m['temporal'][-1]['start']]
            frames.extend(m['progress']['proof'][-1:])
            for fork in m['spatial'][-1:]:
                frames.append(fork['at'])
            # Retain both ends of the most recent run of turns, with their actual views.
            j = self.start
            while j > 0 and self.t.rows[j]['executed'] not in ('left','right'):
                j -= 1
            if j:
                frames.append(j)
                while j > 0 and self.t.rows[j]['executed'] in ('left','right'):
                    j -= 1
                frames.append(j)
            images = self.images(sorted(set(frames)))
            self.reviewed = True
            return dict(done=False, frame=self.start, pending=self.plan['actions'],
                question='Before releasing the original plan, test the strongest alternative: '
                'could this be the wrong exit or a similar stop landmark approached from the wrong side? '
                'Trace the preceding requirement through these views. What positive evidence connects it '
                'to the pending action? Mere proximity or a possible future turn is weak evidence. '
                'If the route is supported, resubmit A with that evidence. Otherwise use the tools to '
                'recover the last reliable approach or resolve the ambiguity, then hand back. '
                'A remains available until you move.'), images
        return super().dispatch(name,a)


base.Alarm = ReleaseReview


class SolEpisode(base.SolEpisode):
    version = 'M192-Codex-gpt-6.2-sol-high-review-first-release'
