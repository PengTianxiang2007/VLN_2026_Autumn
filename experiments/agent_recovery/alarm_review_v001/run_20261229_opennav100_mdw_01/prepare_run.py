"""Rebuild each bank from committed calls. Never slice the terminal progress object."""
from collections import Counter
import io
import json
from unittest.mock import patch

from common import HERE, ROOT, RXR, OUT, MDW, GGUF, ARCHIVE, read, save, digest, utc
from core.evo_recovery import simple, route_review_interval as interval
from core.evo_recovery.m192_memory import new_memory, junctions


def fixed10(actions):
    start = 0
    for t in range(len(actions)+1):
        if t < len(actions) and actions[t] == 0:
            yield start, t, True
            return
        if t-start == 10:
            yield start, t, False
            start = t


def prepare_segment(bank, actions, start, end):
    frames, data = interval.review_input(bank, actions, start, end)
    del data['prior']['latest_fork']  # MDW writes forks but does not read them
    return frames, data


def rebuild(task, folder, reference):
    """Replay in chronological order, stopping as soon as the writer raises an alarm."""
    hashes = []
    bank = new_memory(task['instruction'])

    def ask(kind, frames, data):
        path = folder/f'call-{len(hashes):04d}.json'
        rec = read(path)
        if rec['input'] != dict(kind=kind, frames=frames, data=data):
            raise ValueError(f'Input mismatch at {path}')
        hashes.append(digest(path))
        return dict(frames=frames, data=data, answer=rec['answer'])

    def ordinary(frames, data):
        return ask('initial' if 'words' in data else 'segment', frames, data)['answer']

    def stop(memory, actions, start, end):
        return interval.finish(memory, actions, start, end, log=io.StringIO(), whole=None,
                               stage=lambda f, d: ask('stage', f, d),
                               approach=lambda f, d: ask('approach', f, d))

    # The generator yields immediately after writing each window. No later call is read.
    with patch.object(simple, 'checkpoints', fixed10):
        for i, row in enumerate(interval.monitor(bank, task['actions'], ordinary, stop,
                                                 prepare=prepare_segment)):
            assert row == reference['memory']['spatiotemporal'][i], (folder, i)
            if row['alarm']:
                assert row == reference['first']
                break
        else:
            assert reference['first'] is None
    rows = bank['spatiotemporal']
    assert rows == reference['memory']['spatiotemporal'][:len(rows)]
    if len(rows) == reference['checks']:
        assert bank == {k:v for k,v in reference['memory'].items() if k != 'capture'}
    if reference['first'] is None:
        assert len(rows) == reference['checks']
        return None, hashes
    alarm = rows[-1]
    t = alarm['end']
    assert bool(bank['progress'].get('arrival')) == alarm['stop']
    assert bank['progress']['proof'] == alarm['proof']
    assert all(f <= t for r in rows for f in r['views'] + r['proof'] + r.get('approach_views', []))
    assert all(max(f['at'],f['via']) <= t for f in junctions(bank))
    moves = ''.join(r['executed'] for r in rows)
    assert moves == ''.join('SFLR'[a] for a in task['actions'][:t])
    return dict(frame=t, proposed_stop=alarm['stop'], memory=bank), hashes


def main():
    if (OUT/'manifest.json').exists():
        raise SystemExit('Already prepared. Use run.py to continue.')
    frozen = read(RXR.parent/'current_best.json')['q4_provisional']
    assert digest(MDW/'final/candidate_MDW.json') == frozen['variants']['MDW']['forks']['candidate_sha256']
    phases = read(MDW/'final/candidate_MDW.json')['phases']
    path = ARCHIVE/GGUF.name/'inputs.json'
    meta = read(GGUF/'inputs.sha.json')
    assert digest(path) == meta['inputs']
    assert all(digest(ROOT/k) == h for k,h in meta['files'].items())
    tasks = {c['group']+'_'+c['key']:c for c in read(path) if c['group']=='open'}
    assert Counter(t['expert'] for t in tasks.values()) == {'asena':100, 'streamvln':100}
    split = read(MDW/'split.json')
    phase_of = {tag:phase for part,phase in zip(('dev','valid','test'),phases) for tag in split[part]}
    entries, stats = [], Counter()
    for tag, task in tasks.items():
        phase = phase_of[tag]
        folder = ARCHIVE/MDW.name/phase/'MDW'/tag
        ref = read(folder/'result.json')
        assert (ref['sha'],ref['arm'],ref['seed'],ref['memory']['capture']) == (
            task['sha'],'fixed10',2,task['capture'])
        snap, hashes = rebuild(task, folder, ref)
        entry = dict(tag=tag, phase=phase, source=task['sha'], expert=task['expert'],
                     episode=task['key'].split('-')[1], call_hashes=hashes)
        if snap is not None:
            t = snap['frame']
            capture = ROOT/task['capture']
            possible = {p.name for p in capture.iterdir() if p.is_file()}
            assert all(f'{f:04d}.png' in possible for f in range(t+1))
            dest = OUT/'snapshots'/(tag+'.json')
            save(dest, snap)
            entry.update(frame=t, stop=snap['proposed_stop'], capture=task['capture'],
                         snapshot=digest(dest), forks=len(junctions(snap['memory'])))
            stats['frames'] += t+1
            stats['prefix_calls'] += len(hashes)
            stats['stop' if entry['stop'] else 'route'] += 1
            stats['with_later_reviews'] += ref['checks'] > len(snap['memory']['spatiotemporal'])
        entries.append(entry)
    assert len(entries) == 200 and len({r['episode'] for r in entries}) == 100
    manifest = dict(utc=utc(), version='MDW', navigation_seed=100, supervisor_seed=2,
                    source_inputs=meta['inputs'], candidate=digest(MDW/'final/candidate_MDW.json'),
                    stats=stats, entries=entries)
    save(OUT/'manifest.json', manifest)
    print(len(entries), dict(stats), digest(OUT/'manifest.json'))


if __name__ == '__main__':
    main()
