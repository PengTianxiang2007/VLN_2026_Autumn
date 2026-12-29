"""Save only the displayed frame of each junction, without feeding it back."""
import sys
from pathlib import Path
from prompts import edit, frame_schema
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
G = HERE.with_name('run_20261227_qwen4_gguf_01')
I = HERE.with_name('run_20261227_qwen4_q4input_01')
sys.path.insert(0, str(G))
import settings as q
from settings import replay, save, load, digest, utc

def tag(c):
    return c['group'] + '_' + c['key']

from core.evo_recovery import m192_memory

original_input_for = replay.interval.input_for
original_update = replay.structured.update


def without_fork(version):
    prepare = original_input_for(version)
    def make_input(memory, actions, start, end):
        frames, data = prepare(memory, actions, start, end)
        del data['prior']['latest_fork']
        return frames, data
    return make_input


class FrameOnlyMemory(m192_memory.M192Memory):
    def __missing__(self, key):
        if key == 'spatial':
            return []
        return super().__missing__(key)


def new_memory(instruction):
    return FrameOnlyMemory(m192_memory.new_memory(instruction))


def update(memory, frames, data, answer, executed):
    # Preserve the shared progress, evidence and alarm rules. Only the
    # original exit/choice parser is bypassed, without changing the transcript.
    row = original_update(memory, frames, data, dict(answer, forks=[]), executed)
    for item in answer['forks']:
        assert set(item) == {'at'}
        if item['at'] not in frames:
            row['errors'].append('invalid_fork')
        else:
            row['forks'].append(item)
    return row


class FrameOnlyCase(replay.Case):
    def advance(self):
        # The Q4 worker serializes memory updates on its control thread.
        with patch.object(replay, 'new_memory', new_memory), patch.object(replay.structured, 'update', update):
            return super().advance()

    def request(self):
        messages, schema = super().request()
        kind = self.pending['kind']
        if kind == 'segment':
            assert set(self.pending['data']['prior']) == {'last_fact','proof'}
        if kind in ('initial', 'segment'):
            messages[0]['content'] = edit(messages[0]['content'], kind)
            schema = frame_schema(schema)
        return messages, schema


def bind(phase):
    assert phase == 'full'
    tasks = q.verify()
    lock = G/'provisional_fixed10.json'
    assert digest(lock) == load(HERE.parents[1]/'current_best.json')['q4_provisional']['sha256']
    assert all(digest(ROOT/k)==v for k,v in load(lock)['sha256'].items())
    candidate = load(HERE/'candidate.json')
    assert candidate['variant']=='fork_frames'
    for kind, system in [('initial',replay.structured.SYSTEM),('segment',replay.interval.SEGMENT)]:
        assert edit(system,kind)==candidate['systems'][kind]
    assert frame_schema(replay.structured.SCHEMA)==candidate['initial_schema']
    assert frame_schema(replay.interval.followup_schema(3))==candidate['segment_schema_example']
    assert digest(HERE/'split.json') == candidate['split_sha256']
    rows = [c for arm,c,_ in q.jobs(tasks) if arm=='fixed10']
    assert len(rows)==500 and {tag(c) for c in rows}==set(load(HERE/'split.json')['all'])
    root = OUT/phase
    def jobs(cohort):
        for c in cohort:
            yield 'fixed10', c, root/'fork_frames'/tag(c)
    q.HERE, q.OUT, q.Case, q.jobs = HERE, root, FrameOnlyCase, jobs
    q.verify = lambda: rows
    replay.CLOCKS = {'fixed10': replay.fixed10}
    replay.interval.input_for = without_fork
    return ['fork_frames'], rows
