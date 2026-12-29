"""Repeat OpenNav inference from RGB and compare to the pre-freeze cached panel."""
import csv
import queue
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cohorts import GUARD, OUT, ROOT, now, once, read, sha
import evaluate_profiles
from final_replay import task
from inputs import base, examples
from integrity import affected
from meter import describe, labels, save_csv
from stability import paired, totals
from vote_pass import process

WORK = OUT / 'development'
PHASES = ['json_pass', 'binary', 'stage']


def run(phase, cases, panel):
    dst = WORK / phase
    dst.mkdir(parents=True, exist_ok=True)
    guard = read(GUARD / 'locked.json')
    assert panel['guard'] == sha(GUARD / 'locked.json')
    for name, digest in guard['sources'].items():
        assert sha(ROOT / name) == digest, name
    config = dict(guard, features=['repeat'], settings=guard['settings'][:1])
    for prior in PHASES[:PHASES.index(phase)]:
        assert all((WORK / prior / (k+'.json')).is_file() for k in cases)
        assert not affected(WORK / prior)
    clients = read(OUT / 'ports.json')
    assert clients and set(clients) <= set('12346')
    assert all(url.startswith('http://127.0.0.1:') for url in clients.values())
    todo = queue.Queue()
    for k in sorted(cases, key=lambda k: -len(cases[k]['actions'])):
        if not (dst / (k+'.json')).is_file():
            todo.put(k)
    print(now(), phase, 'start', todo.qsize(), sorted(clients), flush=True)

    def worker(slot, url):
        while True:
            try:
                k = todo.get_nowait()
            except queue.Empty:
                return
            c = cases[k]
            assert set(c) == {'key', 'instruction', 'capture', 'actions'}
            try:
                if phase == 'json_pass':
                    task(c, slot, url, base.image, dst, config)
                else:
                    text = read(WORK / 'json_pass' / (k+'.json'))
                    assert text['key'] == k
                    process(k, c, text, dst, phase, slot, url, panel['features'])
                print(now(), phase, 'done', k, slot, flush=True)
            except Exception as exc:
                print(now(), phase, 'error', k, slot, repr(exc), flush=True)

    with ThreadPoolExecutor(3*len(clients)) as pool:
        jobs = [pool.submit(worker, *pair) for _ in range(3) for pair in clients.items()]
        for job in jobs:
            job.result()
    missing = [k for k in cases if not (dst / (k+'.json')).is_file()]
    assert not missing, missing
    flagged = affected(dst)
    assert not flagged, flagged
    print(now(), phase, 'finished', len(cases), flush=True)


def predict(cases, panel):
    # Use exactly the E monitor and its same-prefix assertions in this process.
    evaluate_profiles.OUT = WORK
    target = WORK / 'predictions'
    target.mkdir(exist_ok=True)
    hashes = {}
    for k, c in cases.items():
        parts = [read(WORK / phase / (k+'.json')) for phase in PHASES]
        assert all(r['key'] == k for r in parts)
        text, binary, stage = parts
        assert text['extra']['repeat'] == binary['extra']['repeat']
        bundle = dict(key=k, windows=text['windows'], phases=PHASES,
                      extra={**binary['extra'], **stage['extra']},
                      elapsed=sum(r['elapsed'] for r in parts))
        expert = k.split('-')[0]
        options = {v:pair[expert] for v, pair in panel['policies'].items()}
        result = evaluate_profiles.predict(c, bundle, options)
        dest = target / (k+'.json')
        if dest.exists():
            assert read(dest) == result
        else:
            once(dest, result)
        hashes[k] = sha(dest)
    once(HERE / 'predictions.json', dict(when=now(), files=hashes,
         policy=sha(HERE.parent / 'frozen.json'), script=sha(Path(__file__))))
    print(now(), 'sealed', len(hashes), flush=True)


def score(cases, panel):
    seal = read(HERE / 'predictions.json')
    assert seal['policy'] == sha(HERE.parent / 'frozen.json')
    reference = labels('dev')
    assert set(cases) == set(reference) == set(seal['files'])
    strict, broad = [], []
    for k, c in cases.items():
        src = WORK / 'predictions' / (k+'.json')
        assert sha(src) == seal['files'][k]
        r = read(src)
        truth = reference[k]
        assert r['key'] == k and truth['seed'] == '100'
        info = dict(group='dev_repeat', key=k, scene=truth['scene'],
                    episode=truth['episode_id'], expert=truth['backbone'],
                    success=int(truth['success']), spl=float(truth['spl']))
        h = r['windows']
        for v, decision in r['decisions'].items():
            assert set(decision['alarms']) <= set(decision['watch'])
            for key, output in [('alarms', strict), ('watch', broad)]:
                flags = [j in decision[key] for j in range(len(h))]
                entry = describe(info, h, flags)
                remaining = ([a for a in c['actions'][entry['first']:] if a]
                             if entry['alarm'] else [])
                output.append(dict(version=v, **entry, remaining_actions=len(remaining),
                    remaining_forward=remaining.count(1), **{f:decision[f] for f in
                    ('requests','until_first','extra','service_s','to_first_s','billed_tokens')}))
    with (HERE.parent / 'screened_cases.csv').open() as f:
        old = [dict(row, success=int(row['success']), alarm=int(row['alarm']),
                    early=int(row['early'])) for row in csv.DictReader(f) if row['group']=='dev']
    assert len(old) == len(strict) == 200 * len(panel['policies'])
    metrics, wide, changes = [], [], []
    for version in panel['policies']:
        for expert in ('asena', 'streamvln', 'combined'):
            def subset(table):
                return [r for r in table if r['version']==version
                        and (expert=='combined' or r['expert']==expert)]
            meta = dict(version=version, expert=expert)
            before, after = subset(old), subset(strict)
            baseline = {r['key']:r for r in before}
            assert all(baseline[r['key']]['success']==r['success'] for r in after)
            current = evaluate_profiles.metrics(after)
            metrics.append(dict(**meta, **current))
            wide.append(dict(**meta, **totals(subset(broad))))
            agreement = sum(baseline[r['key']]['alarm']==r['alarm'] for r in after)
            same_first = sum(baseline[r['key']]['first']==str(r['first']) for r in after)
            changes.append(dict(**meta, n=len(after), agreed=agreement, same_first=same_first,
                                **paired(before, after)))
            if expert == 'combined':
                print(version, current['hit'], current['alert'], 'agreement', agreement)
    for name, rows in [('metrics', metrics), ('wide_metrics', wide), ('cases', strict),
                       ('wide_cases', broad), ('old_vs_fresh', changes)]:
        save_csv(HERE / (name+'.csv'), rows)


if __name__ == '__main__':
    panel = evaluate_profiles.verify()
    cases = examples('dev')[0]
    assert len(cases) == 200 and set(panel['features']) == {
        'repeat', 'destination', 'global', 'stage_stop', 'trail'}
    for phase in sys.argv[1:]:
        if phase in PHASES:
            run(phase, cases, panel)
        else:
            {'predict':predict, 'score':score}[phase](cases, panel)
