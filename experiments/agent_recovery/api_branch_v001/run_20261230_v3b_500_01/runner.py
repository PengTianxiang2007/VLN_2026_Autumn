"""Queue the four matched API cohorts after all three memory ablations."""
import argparse
import csv
import fcntl
import getpass
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from prepare import ABL, CAP, GROUPS, HERE, OUT, PREV, ROOT, read, sha
sys.path.insert(0,str(ROOT))
from core.evo_recovery.branch_episode import CONNECT_TIMEOUT_S, READ_TIMEOUT_S, REQUEST_ATTEMPTS
from core.evo_recovery.prompt_branch import EXPLICIT
from core.v3b_responses import MODEL, EFFORT, ENDPOINT
from scripts import run_v3b_transfer as transfer, v3b_api_pool
from scripts.evo_workers import freeze, save, utc
from scripts.run_branch_recovery import configuration
from scripts.v3b_pool import workers

ORIGINAL = transfer.SCRIPT
ARMS = ('no_spatiotemporal','no_progress','neither')


def ready(state):
    if (state.get('phase')!='complete' or state.get('total')!=300 or
            state.get('scored')!=300 or set(state.get('groups',{}))!=set(ARMS)):
        return False
    for arm in ARMS:
        g = state['groups'][arm]
        if g['phase']!='complete' or g['total']!=100 or g['scored']!=100 or g['active'] or g['exhausted']:
            return False
        folder = ABL/arm
        ids = (folder/'episodes.txt').read_text().split()
        with (folder/'paired.csv').open() as stream:
            pairs = [(r['episode'],r['seed']) for r in csv.DictReader(stream)]
        if len(ids)!=100 or len(set(ids))!=100 or len(pairs)!=100 or set(pairs)!={(i,'100') for i in ids}:
            return False
    return True


def record(phase, **fields):
    status = dict(phase=phase,utc=utc(),pid=os.getpid(),predecessor=ABL.name,
                  total=500,max_recovery=CAP,**fields)
    save(OUT/'dependency.json',status)
    print(status['utc'],phase,fields,flush=True)


def wait_for_ablations():
    last = None
    while True:
        if any((d/'halt.json').exists() for d in [OUT]+[OUT/g for g in GROUPS]):
            record('cancelled')
            return False
        try:
            state = read(PREV/'status.json')
            if ready(state):
                record('starting',previous_scored=300,previous_finished=state['utc'])
                return True
            key = (state['phase'],state['scored'])
            if key!=last:
                record('waiting_for_ablations',previous_phase=key[0],previous_scored=key[1])
                last = key
        except (OSError,KeyError,json.JSONDecodeError,csv.Error) as exc:
            record('waiting_for_ablations',read_error=type(exc).__name__)
        time.sleep(30)


def register(run,out):
    """Bind the Sealed V3-B protocol to the local harness without invoking a Codex launcher."""
    group = run.name
    expert,benchmark,size = GROUPS[group]
    config = read(run/'candidate.json')
    ids = (run/'episodes.txt').read_text().split()
    ref = read(run/'native.json')
    manifest = HERE/'source_b.json'
    if sha(manifest)!=transfer.SOURCE:
        raise ValueError('V3-B reference manifest changed')
    src = read(manifest)
    p = src['protocol'].copy()
    frozen = next(v for k,v in src['snapshot'].items() if k.endswith('/prompts/b.md'))
    if not (config['prompt']=='b' and sha(HERE/'b.md')==config['prompt_sha256']==frozen
            and config['tier']==p['service_tier']=='default' and p['tools']==EXPLICIT
            and p['threads']==[['review','select','execute']]
            and (p['model'],p['effort'])==(MODEL,EFFORT)
            and (p['seed'],p['supervisor_seed'],p['budget'],p['max_interventions'])==(100,2,500,3)
            and p['max_external_moves_per_takeover'] is None
            and config['recovery_reads']==['spatiotemporal','progress']
            and config['max_recovery']==CAP==15 and config['pairs']==transfer.MAX_PAIRS==4
            and (config['expert'],config['benchmark'],config['n'])==(expert,benchmark,size)
            and (ref['expert'],ref['benchmark'],ref['seed'],ref['budget'])==(expert,benchmark,100,500)
            and list(ref['episodes'])==ids and len(ids)==len(set(ids))==size
            and sha(ROOT/ref['source'])==ref['source_sha256']
            and sha(run/'native.json')==config['reference_sha256']
            and sha(run/'episodes.txt')==config['ids_sha256']
            and sha(run/'codex.csv')==config['codex_sha256']):
        raise ValueError('Unexpected cohort or protocol: '+group)
    for rel,expected in src['snapshot'].items():
        if rel.startswith('core/evo_recovery/') and sha(ROOT/rel)!=expected:
            raise ValueError('V3-B runtime changed: '+rel)
    _,systems,files = configuration()
    files += [ORIGINAL,transfer.shared.SCRIPT,manifest,HERE/'b.md',HERE/'start.sh',
              run/'candidate.json',run/'native.json',run/'episodes.txt',run/'codex.csv',
              ROOT/'scripts/run_branch_recovery.py',ROOT/'scripts/v3b_api_pool.py',
              ROOT/'core/v3b_responses.py', ROOT/'core/recovery_harness.py',
              ROOT/'core/recovery_responses.py',ROOT/'core/rsi_harness.py',
              ROOT/'backbone/streamvln/config/vln_rxr.yaml',
              ROOT/'backbone/streamvln/streamvln/rxr_dataset.py',
              HERE/'efficiency/ledger.py',ABL/'efficiency/collect.py',
              *HERE.glob('*.py'),*(ROOT/'scripts/v3b_pool').glob('*.py')]
    if expert=='asenavln':
        files += [ROOT/'backbone/asenavln'/s for s in ('rsi.py','evaluation.py','vlnverse/adapter.py')]
    del p['launcher'],p['launcher_sha256']
    p.update(ids=ids,expert=expert,benchmark=benchmark,source_b=transfer.SOURCE,
             controller='api_v3b_pool_'+group,backend='ResponsesTools',endpoint=ENDPOINT,network='direct',
             workers='shared native sessions',max_pairs=4,max_recovery=CAP,
             http_timeout=[CONNECT_TIMEOUT_S,READ_TIMEOUT_S],http_attempts=REQUEST_ATTEMPTS,
             recovery_reads=config['recovery_reads'],release='after non-false-alarm verdict',
             resume='same cohort, handbacks first',prerequisite=ABL.name)
    freeze(out,files,p)
    return ids,systems,p['navigation_prompts']


def register_all():
    ids = {}
    for group in GROUPS:
        ids[group],_,_ = register(HERE/group,OUT/group)
        for sub in ('workers','episodes'):
            (OUT/group/sub).mkdir(exist_ok=True)
    if (ids['stream_open100']!=ids['asena_open100'] or ids['stream_rxr150']!=ids['asena_rxr150']
            or sum(map(len,ids.values()))!=500):
        raise ValueError('Unpaired cohorts')
    return ids


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--group',choices=GROUPS)
    parser.add_argument('--worker')
    parser.add_argument('--lane')
    parser.add_argument('--gpu',type=int)
    parser.add_argument('--qwen-gpu',type=int)
    parser.add_argument('--prepare-only',action='store_true')
    args = parser.parse_args()
    if args.root.resolve()!=HERE or args.prepare_only and args.worker:
        parser.error('Invalid run or worker')
    if sha(ORIGINAL)!='28937cae9d0b026cf7a7dcf4b9d3aa52b2f20d15486fae1662d7195aee00f7ce':
        raise RuntimeError('Original dispatcher changed')
    transfer.SCRIPT = HERE/'runner.py'
    transfer.GROUPS = GROUPS
    transfer.register = register
    signal.signal(signal.SIGTERM,transfer.terminate)
    signal.signal(signal.SIGINT,transfer.terminate)
    if args.worker:
        if not args.group or not ready(read(PREV/'status.json')):
            raise RuntimeError('Ablations must be fully scored')
        v3b_api_pool.configure(CAP)
        return workers.worker(args,HERE/args.group,OUT/args.group)
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids = register_all()
        if args.prepare_only:
            print('Registered', {k:len(v) for k,v in ids.items()}, 'API cap',CAP,'No GPU or HTTP requests.')
            return 0
        if (OUT/'status.json').exists() and read(OUT/'status.json')['phase']=='complete':
            return 0
        if not sys.stdin.isatty():
            raise RuntimeError('A private terminal is required')
        secret = getpass.getpass('API key (hidden) > ')
        if not secret.startswith('sk-') or not secret.isascii() or any(s.isspace() for s in secret):
            raise ValueError('Invalid credential format')
        if not wait_for_ablations():
            return 1
        ids = register_all()
        v3b_api_pool.configure(CAP,secret)
        record('dispatched',previous_scored=300)
        with (OUT/'efficiency.log').open('ab') as f:
            proc = subprocess.Popen([sys.executable,'-Bu',str(HERE/'efficiency/ledger.py'),
                                     '--watch',str(os.getpid())],cwd=ROOT,stdin=subprocess.DEVNULL,
                                    stdout=f,stderr=subprocess.STDOUT)
            code = workers.dispatch(args,OUT,ids)
            final = read(OUT/'status.json')
            done = code==0 and final['phase']=='complete' and final['scored']==final['total']==500
            record('complete' if done else 'interrupted',scored=final['scored'],exit_code=code)
            if proc.wait()!=0:
                print('Check efficiency.log for the report error',flush=True)
            return int(not done)


if __name__=='__main__':
    sys.exit(main())
