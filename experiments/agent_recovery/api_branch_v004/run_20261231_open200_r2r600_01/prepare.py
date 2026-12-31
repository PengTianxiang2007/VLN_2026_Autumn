"""Register the v004 OpenNav-100 and R2R-300 pairs without running inference."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0, str(ROOT))
from core.paths import CHECKPOINTS, model_python, resource_root
from core.seeding import SEED_SCHEME
from core.evo_recovery.mdw_reader import QWEN_PYTHON
from scripts.evo_workers import digest, freeze, save, utc
from scripts.run_branch_recovery import configuration

GROUPS = {'stream_open100': ('streamvln', 'opennav100', 100),
          'asena_open100': ('asenavln', 'opennav100', 100),
          'stream_r2r300': ('streamvln', 'r2r', 300),
          'asena_r2r300': ('asenavln', 'r2r', 300)}
CAP = 15
OPEN = HERE.parents[1]/'api_branch_v001/run_20261230_v3b_500_01'
R2R = HERE.parents[1]/'api_branch_v003/run_20261230_v3b_r2r300_01'
PREV = ROOT/'outputs'/R2R.relative_to(ROOT/'experiments')/'native'
LOCK = HERE.parent/'locked.json'
LOCK_SHA256 = 'ae67c1d479852f3ce461ea85d39717c65e60419a3834f385360185db846eca3b'


def read(path):
    return json.loads(path.read_bytes())


def verify(condition, context):
    if not condition:
        raise ValueError(f'Preflight failed: {context}')


def pin(path, data):
    if path.exists():
        verify(path.read_bytes() == data, f'pinned input changed: {path}')
    else:
        with path.open('xb') as stream:
            stream.write(data)


def signature(text):
    return hashlib.sha256(text.encode()).hexdigest()


def check_resources():
    models = resource_root()/'models'
    qwen = ROOT.parents[2]/'resources/models/Qwen4-35B-A3B-UD-Q4_K_M'
    for exe in (model_python('asenavln'), model_python('streamvln'), QWEN_PYTHON,
                QWEN_PYTHON.with_name('llama-server')):
        verify(os.access(exe, os.X_OK), exe)
    files = [models/'siglip-so400m-patch14-384/model.safetensors', qwen/'mmproj-BF16.gguf']
    files += [qwen/'UD-Q4_K_M'/f'{qwen.name}-{part:05d}-of-00002.gguf' for part in (1, 2)]
    for expert in ('streamvln', 'asenavln'):
        model = models/CHECKPOINTS[expert]
        shards = set(read(model/'model.safetensors.index.json')['weight_map'].values())
        verify(shards, model)
        files.extend(model/name for name in shards)
    for path in files:
        verify(path.is_file() and path.stat().st_size > 0, path)


def load_cohorts():
    data = resource_root()/'assets/StreamVLN'
    sources = {'opennav100': data/'opennav100/rand100.json.gz',
               'r2r': data/'r2r/val_unseen/val_unseen.json.gz'}
    original = read(R2R/'cohort.json')
    verify((digest(sources['r2r']), digest(sources['opennav100'])) ==
           (original['source'], original['excluded']), 'dataset fingerprints')
    cohorts = {}
    for bench, src in sources.items():
        with gzip.open(src) as f:
            episodes = json.load(f)['episodes']
        by_id = {str(e['episode_id']): e for e in episodes}
        names = [g for g, (_, b, _) in GROUPS.items() if b == bench]
        prev = OPEN if bench == 'opennav100' else R2R
        ids = (prev/names[0]/'episodes.txt').read_text().split()
        verify(ids == (prev/names[1]/'episodes.txt').read_text().split(), f'{bench} pairing')
        verify(len(ids) == len(set(ids)) == GROUPS[names[0]][2], f'{bench} count')
        if bench == 'opennav100':
            verify(set(ids) == set(by_id) and len(episodes) == len(ids), 'full OpenNav-100')
        scenes = {by_id[i]['scene_id'] for i in ids}
        for name in names:
            for scene in scenes:
                p = ROOT/'backbone'/GROUPS[name][0]/'data/scene_datasets'/scene
                verify(p.is_file() and p.with_suffix('.navmesh').is_file(), p)
        rows = {}
        for i in ids:
            e = by_id[i]
            rows[i] = dict(episode=i, trajectory=str(e['trajectory_id']), scene=Path(e['scene_id']).stem,
                           instruction=signature(e['instruction']['instruction_text']), seed='100',
                           subset='R2R' if bench == 'r2r' else 'OpenNav-100')
        cohorts[bench] = rows
    with (R2R/'cohort.csv').open() as f:
        verify(list(csv.DictReader(f)) == list(cohorts['r2r'].values()), 'R2R cohort order and identity')
    for key in ('trajectory', 'instruction'):
        verify(not set(r[key] for r in cohorts['opennav100'].values()).intersection(
            r[key] for r in cohorts['r2r'].values()), f'OpenNav/R2R overlap in {key}')
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=['episode','trajectory','scene','instruction','seed','subset'],
                            lineterminator='\n')
    writer.writeheader()
    for rows in cohorts.values():
        writer.writerows(rows.values())
    pin(HERE/'cohort.csv', buf.getvalue().encode())
    return cohorts


def reference(group, rows, previous):
    expert, bench, _ = GROUPS[group]
    src = (OPEN if bench == 'opennav100' else R2R)/group/'native.json'
    ref = read(src)
    ids = list(rows)
    verify((ref['expert'], ref['benchmark'], ref['seed'], ref['budget'], list(ref['episodes'])) ==
           (expert, bench, 100, 500, ids), src)
    source = dict(source=str(src.relative_to(ROOT)), source_sha256=digest(src))
    if bench == 'opennav100':
        for p in (src, src.with_name('episodes.txt')):
            verify(digest(p) == previous['sha256'][str(p.relative_to(ROOT))], p)
        original = ROOT/ref['source']
        verify(digest(original) == ref['source_sha256'], original)
        baseline = read(original)
        verify((baseline['expert'], baseline['budget'], baseline['seed']) == (expert, 500, 100), original)
        if expert == 'streamvln':
            source['stream_prompt_rng'] = 'historical_pre_episode_rng'
    else:
        launch = PREV/group/'launch.json'
        p = read(launch)['protocol']
        verify((p['mode'], p['expert'], p['benchmark'], p['ids'], p['seed'], p['budget'],
                p['max_interventions'], p['stream_prompt_rng']) ==
               ('native', expert, bench, ids, 100, 500, 0, SEED_SCHEME), launch)
        source.update(launch=str(launch.relative_to(ROOT)), launch_sha256=digest(launch),
                      stream_prompt_rng=SEED_SCHEME)
    for eid, row in rows.items():
        b = ref['episodes'][eid]
        identity = (row['scene'], row['instruction'], b['success'], b['spl'])
        verify((b['scene'], b['instruction']) == identity[:2] and b['success'] in (0, 1)
               and 0 <= b['spl'] <= 1, (group, eid))
        if bench == 'r2r':
            r = read(PREV/group/'episodes'/eid/'scored.json')['result']
            verify((r['episode_id'], r['expert'], r['seed'], r['budget'], r['mode'], r['takeovers']) ==
                   (eid, expert, 100, 500, 'native', 0) and not r['decisions']
                   and (r['scene'], signature(r['instruction']), r['success'], r['spl']) == identity, (group,eid))
        else:
            b0 = baseline['episodes'][eid]
            verify((b0['scene'], b0['instruction'], b0['success'], b0['spl']) == identity, (group,eid))
    return dict(ref, **source, episodes={i:dict(ref['episodes'][i],subset=rows[i]['subset']) for i in ids})


def prepare(freeze_runs=True):
    os.umask(0o077)
    verify(digest(LOCK) == LOCK_SHA256, LOCK)
    lock = read(LOCK)
    verify(lock['version'] == 'api_branch_v004' and not lock['rsi'], 'v004')
    files = [LOCK]
    for name, value in lock['sha256'].items():
        verify(digest(ROOT/name) == value, name)
        files.append(ROOT/name)
    protocol = lock['protocol']
    verify(protocol['stream_prompt_rng'] == SEED_SCHEME and protocol['max_recovery'] == CAP,
           'prompt RNG or API concurrency')
    verify(digest(HERE/'routes.py') == digest(R2R/'routes.py'), 'route implementation')
    previous = ROOT/lock['previous']['lock']
    verify(digest(previous) == lock['previous']['lock_sha256'], previous)
    _, _, deps = configuration()
    check_resources()
    cohorts = load_cohorts()
    files += [*deps, HERE/'cohort.csv', *HERE.rglob('*.py'), *HERE.rglob('*.sh')]
    ids, protocols = {}, {}
    for g, (expert, bench, _) in GROUPS.items():
        ids[g] = list(cohorts[bench])
        folder = HERE/g
        folder.mkdir(exist_ok=True)
        pin(folder/'episodes.txt', ''.join(i+'\n' for i in ids[g]).encode())
        native = reference(g, cohorts[bench], read(previous))
        pin(folder/'native.json', (json.dumps(native, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode())
        protocols[g] = dict(protocol, ids=ids[g], expert=expert, benchmark=bench, mode='recovery',
                            controller='api_v3b_v004_'+g, version=lock['version'], rsi=False,
                            reference=str((folder/'native.json').relative_to(ROOT)),
                            reference_sha256=digest(folder/'native.json'),
                            route_priority=lock['route_priority'], lock_sha256=LOCK_SHA256)
    if freeze_runs:
        for g in GROUPS:
            out = OUT/g
            for child in ('workers', 'episodes'):
                (out/child).mkdir(parents=True, exist_ok=True)
            freeze(out, [*files, HERE/g/'native.json', HERE/g/'episodes.txt'], protocols[g])
    return ids


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true', help='Verify and pin inputs without creating a launch.')
    args = cli.parse_args()
    print({g: len(ids) for g, ids in prepare(freeze_runs=not args.check).items()})
