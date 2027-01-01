"""Freeze matched RxR D/E runs before either recovery or native evaluation starts."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0, str(ROOT))

import cohort

EXT = HERE.parent/'run_20261231_expand_01'
EXT_OUT = ROOT/'outputs'/EXT.relative_to(ROOT/'experiments')
# Load this run's prepare/reporting/service first, then the shared dispatcher and GPU helpers.
sys.path.extend([str(EXT), str(EXT/'continuation')])
from experiments.agent_recovery.api_branch_v004.run_20261231_open200_r2r600_01 import prepare as previous
from core.seeding import SEED_SCHEME
from scripts.evo_workers import digest, freeze, save, utc
from scripts.run_branch_recovery import configuration

PRIOR, PREV = previous.HERE, previous.OUT
LOCK, LOCK_SHA256, CAP = previous.LOCK, previous.LOCK_SHA256, previous.CAP
read, verify, pin = previous.read, previous.verify, previous.pin
STAGES = [('rxr600', ('stream_rxr300', 'asena_rxr300')),
          ('native600', ('stream_native300', 'asena_native300'))]
GROUPS = {g: ('streamvln' if g.startswith('stream_') else 'asenavln', 'rxr', 300)
          for _, groups in STAGES for g in groups}
EXPECTED = {'stream_open100': 100, 'asena_open100': 100, 'stream_r2r300': 300, 'asena_r2r300': 300}


def predecessor():
    """The predecessor writes done only after validating both full stages."""
    state = read(PREV/'status.json')
    if not (PREV/'done').is_file():
        return state, False
    verify(state['phase'] == 'complete' and state['scored'] == state['total'] == 800
           and state['finished_stages'] == ['open200', 'r2r600'], 'predecessor completion')
    for stage, total in [('open200', 200), ('r2r600', 600)]:
        audit = read(PREV/(stage+'_audit.json'))
        verify(audit['stage'] == stage and audit['passed'] is True and audit['scored'] == total, stage)
    for group, count in EXPECTED.items():
        info = state['groups'][group]
        verify(info['total'] == info['scored'] == count and not info['exhausted']
               and not info['in_progress'], group)
    return state, True


def prepare(freeze_runs=True):
    os.umask(0o077)
    verify(digest(LOCK) == LOCK_SHA256, LOCK)
    lock = read(LOCK)
    proto = lock['protocol']
    verify((lock['version'], lock['rsi'], proto['seed'], proto['supervisor_seed'], proto['budget'],
            proto['max_interventions'], proto['max_recovery'], proto['stream_prompt_rng']) ==
           ('api_branch_v004', False, 100, 2, 500, 3, CAP, SEED_SCHEME), 'fixed protocol')
    for name, sha in lock['sha256'].items():
        verify(digest(ROOT/name) == sha, name)
    previous.check_resources()
    _, _, deps = configuration()
    rows = cohort.build()
    ids = [r['episode'] for r in rows]
    files = [LOCK, *(ROOT/k for k in lock['sha256']), *deps, *HERE.glob('*.py'),
             HERE/'start.sh', HERE/'cohort.csv', HERE/'cohort.json', PRIOR/'cohort.csv',
             PRIOR/'prepare.py', PRIOR/'reporting.py', cohort.PRIOR/'cohort.csv',
             *(cohort.PRIOR/g/'episodes.txt' for g in STAGES[0][1]),
             *EXT.glob('*.py'), *EXT.glob('continuation/*.py'), EXT/'continuation/start.sh',
             ROOT/'backbone/streamvln/config/vln_rxr.yaml']
    inputs = {}
    for g, count in EXPECTED.items():
        launch = PREV/g/'launch.json'
        snap = read(launch)
        p = snap['protocol']
        verify(p['lock_sha256'] == LOCK_SHA256 and p['version'] == lock['version']
               and len(p['ids']) == count and p['mode'] == 'recovery', g)
        for f in (PRIOR/'cohort.csv', PRIOR/'prepare.py', PRIOR/'routes.py', PRIOR/g/'episodes.txt'):
            verify(snap['snapshot'][str(f.relative_to(ROOT))] == digest(f), f)
        inputs[g] = digest(launch)
    verify(digest(EXT/'routes.py') == digest(PRIOR/'routes.py'), 'API transport')
    for g, (expert, bench, n) in GROUPS.items():
        folder = HERE/g
        folder.mkdir(exist_ok=True)
        pin(folder/'episodes.txt', ''.join(i+'\n' for i in ids).encode())
        verify(len(ids) == n, g)
        protocol = dict(proto, ids=ids, expert=expert, benchmark=bench, mode='recovery',
                        controller='api_v3b_v004_'+g, version=lock['version'], rsi=False,
                        route_priority=lock['route_priority'], lock_sha256=LOCK_SHA256,
                        prerequisite=PRIOR.name, prerequisite_sha256=inputs,
                        cohort=read(HERE/'cohort.json'), reference=g.replace('_rxr', '_native'),
                        stage_order=[s for s,_ in STAGES], baseline_source='fresh_matched_run')
        if '_native' in g:
            protocol.update(mode='native', controller='native_rxr', max_interventions=0,
                            navigation_prompts={}, max_recovery=0, threads=[], network='none',
                            supervisor_seed=None, monitor=None, reference=None, tools=[])
        if freeze_runs:
            for child in ('workers', 'episodes'):
                (OUT/g/child).mkdir(parents=True, exist_ok=True)
            freeze(OUT/g, [*files, folder/'episodes.txt'], protocol)
    return {g: ids for g in GROUPS}
