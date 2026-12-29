"""Replay fixed10. The only model-facing change is in prompts.edit."""
import hashlib
import sys
from pathlib import Path
from prompts import VARIANTS, edit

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

def fingerprint(v):
    return hashlib.sha256(VARIANTS[v].encode()).hexdigest()

class ForkCase(replay.Case):
    def request(self):
        messages, schema = super().request()
        messages[0]['content'] = edit(messages[0]['content'], self.pending['kind'], self.folder.parent.name)
        return messages, schema

def bind(phase):
    assert phase == 'full'
    tasks = q.verify()
    lock = G/'provisional_fixed10.json'
    assert digest(lock) == load(HERE.parents[1]/'current_best.json')['q4_provisional']['sha256']
    assert all(digest(ROOT/k)==v for k,v in load(lock)['sha256'].items())
    candidate = load(HERE/'candidate.json')
    assert candidate['variant']=='T' and candidate['text_sha256']==fingerprint('T')
    assert digest(HERE/'split.json') == candidate['split_sha256']
    rows = [c for arm,c,_ in q.jobs(tasks) if arm=='fixed10']
    assert len(rows)==500 and {tag(c) for c in rows}==set(load(HERE/'split.json')['all'])
    root = OUT/phase
    def jobs(cohort):
        for c in cohort:
            yield 'fixed10', c, root/'T'/tag(c)
    q.HERE, q.OUT, q.Case, q.jobs = HERE, root, ForkCase, jobs
    q.verify = lambda: rows
    replay.CLOCKS = {'fixed10': replay.fixed10}
    return ['T'], rows
