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
        # For the suffix test, move only the fork paragraph to follow the displayed frames.
        v = self.folder.parent.name
        if v in ('O','P','Q') and self.pending['kind'] in ('initial','segment'):
            text = VARIANTS[v]
            assert messages[0]['content'].count(text)==1
            messages[0]['content'] = messages[0]['content'].replace(text+'\n','')
            messages[1]['content'].append(dict(type='text',text=text))
        if '@@' in VARIANTS[v] and self.pending['kind'] in ('initial','segment'):
            # Both portions belong to forks. Only the second goes after the frames.
            system,reminder = VARIANTS[v].split('@@')
            assert messages[0]['content'].count(VARIANTS[v]) == 1
            messages[0]['content'] = messages[0]['content'].replace(VARIANTS[v],system.rstrip())
            messages[1]['content'].append(dict(type='text', text=reminder))
        return messages, schema

def bind(phase):
    tasks = q.verify()
    lock = G/'provisional_fixed10.json'
    assert digest(lock) == load(HERE.parents[1]/'current_best.json')['q4_provisional']['sha256']
    assert all(digest(ROOT/k)==v for k,v in load(lock)['sha256'].items())
    split = load(HERE/'split.json')
    if phase.startswith('screen'):
        from screen import Screen, panel as diagnostic
        arms=list({'screen1':'LMNOPQ', 'screen2':'RSTU', 'screen3':'VWXYZ', 'screen4':['AK','AL','AM']}[phase])
        panel='dev'
    elif phase.startswith('dev'):
        arms = {'dev': ['A', 'B'], 'dev2': ['C', 'D'], 'dev3': ['E', 'F'], 'dev4': ['G', 'H'], 'dev5': ['I', 'J', 'K'], 'dev6': ['T', 'AA', 'AB', 'AC'], 'dev7': ['AD', 'AE', 'AF', 'AG'], 'dev8': ['AH', 'AI', 'AJ']}[phase]
        panel = 'dev'
    else:
        candidate = load(HERE/'candidate.json')
        arms = [candidate['variant']]
        assert fingerprint(arms[0]) == candidate['text_sha256']
        assert digest(HERE/'split.json') == candidate['split_sha256']
        for kind, original in [('initial', replay.structured.SYSTEM), ('segment', replay.interval.SEGMENT)]:
            assert edit(original, kind, arms[0]) == candidate['systems'][kind]
        panel = {'validation': 'validation', 'full': 'rest'}[phase]
    include = set(split[panel])
    rows = [c for arm,c,_ in q.jobs(tasks) if arm=='fixed10' and tag(c) in include]
    assert len(rows) == len(include)
    root = OUT/phase
    def jobs(cohort):
        for c in cohort:
            for v in arms:
                yield 'fixed10', c, root/v/tag(c)
    q.HERE, q.OUT, q.Case, q.jobs = HERE, root, ForkCase, jobs
    if phase.startswith('screen'):
        rows=diagnostic(rows)
        q.Case=Screen
    q.verify = lambda: rows
    replay.CLOCKS = {'fixed10': replay.fixed10}
    # User confirmed the concurrent workload. Reuse the original single-slot
    # backend (34,995 MiB measured) on the four verified shared devices.
    if sys.argv[0].endswith('inherited-launch.py'):
        import schedule as gpu
        default, choose = gpu.eligible, gpu.pick
        known = {card['uuid'] for i,card in gpu.probe().items() if i in (4,5,6,7)}
        def eligible(card):
            return default(card) or (card['uuid'] in known and card['healthy'] and
                    not card['pids'] and card['free']>=35750 and card['busy']<75)
        def pick(cards,taken,excluded):
            # Confirm the first lower-margin server can infer before adding replicas.
            if taken and not any(root.glob('worker-*/resident.json')) and any(
                    cards[i]['free'] < 36500 for i in cards if i not in taken and eligible(cards[i])):
                return None
            return choose(cards,taken,excluded)
        gpu.eligible, gpu.pick = eligible, pick
        if phase in ('dev7','dev8','screen4'):
            import paired_gpu
            paired_gpu.install(gpu)
    return arms, rows
