"""Single-execution harness. The only update channel is terminal.json."""
from pathlib import Path
import os
import tempfile
import time

from core.evo_continuation.episode import hash_json
from core.evo_handoff.stream import sample_before
from core.evo_reconsider.agent import Reconsider
from core.evo_reconsider.policy import choose, feedback
from core.evo_recovery import ACTIONS
from scripts.evo_episodes import once, read, record_events
from scripts.evo_workers import save, utc


def verify(s, bank, dest):
    assert list(s['outcomes']) == ['live'] and s['policy'] == hash_json(bank)
    v = s['outcomes']['live']
    t, b = s['t'], s['b']
    seq = v['actions']
    assert s['seed'] == 100 and t == len(s['prefix_actions'])
    assert v['episode_id'] == s['eid'] and len(seq) == v['steps'] <= 500
    assert 'S' not in seq[:-1] and seq.startswith(s['prefix_actions'])
    assert v['success'] in (0, 1) and 0. <= v['spl'] <= v['success']+1e-6
    assert s['alarm'] == (dest/'commit.json').is_file()
    for i, row in enumerate(s['checks']):
        raw = [r['score'] for r in s['checks'][max(i-2,0):i+1]]
        assert row['risk'] == sum(raw)/len(raw)
        assert row['alarm'] == (row['risk'] > 2.54) == (s['alarm'] and i == len(s['checks'])-1)
        assert max(row['frames']) == row['t'] <= t
    if not s['alarm']:
        assert s['choice'] == v['plan'] == 'A' and b is None and v['moves'] == 0
        return
    c = read(dest/'commit.json')
    assert all(c[k] == s[k] for k in c)
    assert s['choice'] == choose(bank, s['context'], b is not None, s['flip'])
    assert s['checks'][-1]['t'] == t and 'stop' not in s['pending']
    assert s['checks'][-1]['proposal'] == [ACTIONS.index(a) for a in s['pending']]
    if s['reason'] == 'scored':
        assert s['probe'] != s['pending'] and 'stop' not in s['probe']
        d = s['counter']
        assert d['frames'] == s['checks'][-1]['frames'] and d['t'] == t
        assert d['proposal'] == [ACTIONS.index(a) for a in s['probe']]
        nums = [r['score'] for r in s['checks'][-3:-1]] + [d['score']]
        assert d['risk'] == sum(nums)/len(nums)
        assert d['alarm'] == (d['risk'] > 2.54) == (s['context'] == 'still')
    else:
        assert s['counter'] is None
        assert (s['reason'] == 'stop') == ('stop' in s['probe']) == (s['context'] == 'cleared')
        assert (s['reason'] == 'identical') == (s['probe'] == s['pending']) == (s['context'] == 'still')
    h = v['handback']
    assert t + v['moves'] == h < len(seq) and 0 <= v['moves'] <= 52
    assert s['plan'] == v['plan']
    if s['choice'] == 'V':
        assert b is not None and seq[t:h] == s['rewind'].rstrip('LR') == s['plan']
        assert v['slots'] == sample_before(b)
        assert set(v['slots']) <= set(next(r for r in s['checks'] if r['t'] == b)['frames'])
    else:
        assert s['plan'] == 'D' and s['choice'] == 'D' and h == t and not v['slots']
        assert v['initial'] == s['probe'] and v['start_hash'] == s['prefix']


def run_one(world, expert, judge, bank, block, eid, folder, gpu, *, flip=False, train=False):
    started = utc()
    start = time.perf_counter()
    assert train or not flip
    with tempfile.TemporaryDirectory(prefix='evonav-restart-', dir='/tmp') as name:
        temp = Path(name)
        try:
            s = Reconsider(temp, world(eid), expert, judge).run(
                bank, flip=flip, commit=lambda v: once(folder/'commit.json', v))
            s.update(eid=eid, block=block, pid=os.getpid(), gpu=gpu, started=started)
            verify(s, bank, folder)
        finally:
            archive = record_events(temp, folder)
    if train:
        once(folder/'terminal.json', feedback(s))
    s.update(archive=archive, ended=utc(), experiment_seconds=time.perf_counter()-start)
    save(folder/'scored.json', s)
    print('SCORED', block, eid, flush=True)
