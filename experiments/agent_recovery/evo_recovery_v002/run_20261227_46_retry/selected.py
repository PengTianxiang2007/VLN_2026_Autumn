"""Only a selected continuation writes an experience. All control aliases are read-only."""
import os
from pathlib import Path
from time import perf_counter
import tempfile
from scripts.evo_workers import utc, save
from scripts.evo_episodes import once, read, record_events
from core.evo_turnback.controller import Turnback, feedback
from core.evo_turnback.arc import threshold
from core.evo_continuation.episode import hash_json


class Selected(Turnback):
    """Copy the scored live actions before a single alternative is executed."""

    def __init__(self, *args, actions):
        super().__init__(*args)
        self.actions_file = actions

    def _execute(self, key, plan, paused, b, stack):
        q = super()._execute(key, plan, paused, b, stack)
        if key == 'live':
            h = q['handback']
            sample = dict(correction=plan, after=q['actions'][h:h+32]) if b is not None else None
            once(self.actions_file, sample)
        else:
            assert self.actions_file.is_file()
        return q


def run_trial(world, expert, judge, bank, k, e, path, gpu, *, controls):
    stamp, started = utc(), perf_counter()
    actions = path / 'actions_only.json'

    def commit(info):
        once(path / 'commit.json', dict(info,pending=read(temp/'lock.json')['pending']))

    with tempfile.TemporaryDirectory(prefix='evo-retry-', dir='/tmp') as name:
        temp = Path(name)
        try:
            row = Selected(temp,world(e),expert,judge,actions=actions).run(bank,controls=controls,commit=commit)
            assert row['alarm'] == (path / 'commit.json').is_file()
            if not row['alarm']:
                once(actions,None)
            assert read(actions) == feedback(row)
            assert list(row['outcomes'])[0] == 'live'
            assert (row['policy'],row['angle']) == (hash_json(bank),threshold(bank))
            assert row['seed'] == 100 and row['t'] == len(row['prefix_actions'])
            if k == 0:
                assert not controls and len(row['outcomes'])==1 and not row['aliases']
            if row['alarm']:
                assert row['checks'][-1]['alarm'] and row['t']==row['checks'][-1]['t']
            for q in row['outcomes'].values():
                assert q['episode_id'] == e and q['steps'] == len(q['actions']) <= 500
                assert 0 <= q['moves'] <= 52 and q['actions'].startswith(row['prefix_actions'])
                assert 'S' not in q['actions'][:-1] and q['success'] in (0,1)
                assert 0 <= q['spl'] <= q['success'] + 1e-6
                if row['alarm']:
                    assert row['t']+q['moves'] == q['handback'] < q['steps']
        finally:
            archive = record_events(temp,path)
    row.update(eid=e,block=k,pid=os.getpid(),gpu=gpu,started=stamp,ended=utc(),
               archive=archive,experiment_seconds=perf_counter()-started)
    save(path/'scored.json',row)
    print('SCORED',k,e,flush=True)
