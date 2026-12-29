"""AJ readback-only ablations. All answers go through the original AJ writer."""
import copy
import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
AJ = HERE.with_name('run_20261228_qwen4_junctions_01')
sys.path.insert(0, str(AJ))
spec = importlib.util.spec_from_file_location('baseline_aj', AJ/'experiment.py')
aj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aj)
sys.path.remove(str(AJ))
q, replay, G, I = aj.q, aj.replay, aj.G, aj.I
tag, load, save, digest, utc = aj.tag, aj.load, aj.save, aj.digest, aj.utc
CANDIDATE = load(HERE/'candidate_AJ.json')
# Values are the exact sets visible in the SEGMENT user message, beyond current observations.
KEEP = {'no_spatiotemporal': {'proof'}, 'no_progress': {'last_fact'}, 'neither': set()}
OBSERVATION = {'instruction','start','end','executed'}

def mask(data, variant):
    assert set(data) == OBSERVATION | {'goals','prior'}
    assert set(data['prior']) == {'last_fact','proof'}
    keep = KEEP[variant]
    if 'proof' not in keep:
        del data['goals']
    prior = {k:v for k,v in data.pop('prior').items() if k in keep}
    if prior:
        data['prior'] = prior
    return data

class ReadbackCase(aj.FrameOnlyCase):
    @property
    def variant(self):
        return self.folder.parent.name

    def advance(self):
        # Replay is serial on the worker's control thread. Filter before the
        # input journal is created, including when resuming an incomplete run.
        def prepare(version):
            ordinary = aj.without_fork(version)
            def segment(memory, actions, start, end):
                frames, data = ordinary(memory, actions, start, end)
                return frames, mask(data, self.variant)
            return segment
        with patch.object(replay.interval, 'input_for', prepare):
            return super().advance()

    def request(self):
        kind, data = self.pending['kind'], self.pending['data']
        hidden = kind == 'segment' and 'proof' not in KEEP[self.variant]
        renderer = self
        if hidden:
            # The shared renderer looks up len(goals) before assembling images.
            # Give it a constant placeholder on a private copy, then replace its
            # text and drop the goal-count constraint before sending the request.
            renderer = copy.copy(self)
            renderer.pending = dict(self.pending, data=dict(data, goals=[]))
        messages, schema = replay.Case.request(renderer)
        if kind in ('initial','segment'):
            messages[0]['content'] = CANDIDATE['systems'][kind]
            schema = aj.frame_schema(schema)
            if hidden:
                messages[1]['content'][0]['text'] = json.dumps(data,ensure_ascii=False)
                del schema['properties']['proof']['maxItems']
            assert json.loads(messages[1]['content'][0]['text']) == data
            if kind=='segment':
                keep = KEEP[self.variant]
                assert set(data.get('prior',{})) == keep
                assert set(data) == OBSERVATION | ({'goals'} if not hidden else set()) | ({'prior'} if keep else set())
                assert ('maxItems' in schema['properties']['proof']) == (not hidden)
            else:
                assert set(data) == OBSERVATION | {'words','proposed_stop'}
        elif kind=='stage':
            assert data == 'Navigation instruction: '+self.c['instruction']
        else:
            assert kind=='approach' and set(data)=={'instruction','start','current','executed'}
        return messages, schema

def bind(phase):
    assert phase == 'full1'
    lock = G/'provisional_fixed10.json'
    assert digest(lock)==load(HERE.parents[1]/'current_best.json')['q4_provisional']['sha256']
    assert all(digest(ROOT/k)==v for k,v in load(lock)['sha256'].items())
    assert digest(HERE/'candidate_AJ.json')==digest(AJ/'final/candidate_AJ.json')
    assert digest(HERE/'split.json')==CANDIDATE['split_sha256']
    assert aj.frame_schema(replay.structured.SCHEMA) == CANDIDATE['initial_schema']
    assert aj.frame_schema(replay.interval.followup_schema(3)) == CANDIDATE['segment_schema_example']
    for kind,system in [('initial',replay.structured.SYSTEM),('segment',replay.interval.SEGMENT)]:
        assert aj.edit(system,kind,'AJ') == CANDIDATE['systems'][kind]
    cohort=q.verify()
    rows=[c for arm,c,_ in q.jobs(cohort) if arm=='fixed10']
    assert len(rows)==500 and {tag(c) for c in rows}==set().union(*load(HERE/'split.json').values())
    arms=list(KEEP)
    root=OUT/phase
    def jobs(tasks):
        for c in tasks:
            for v in arms:
                yield 'fixed10',c,root/v/tag(c)
    q.HERE,q.OUT,q.Case,q.jobs=HERE,root,ReadbackCase,jobs
    q.verify=lambda:rows
    replay.CLOCKS={'fixed10':replay.fixed10}
    return arms,rows
