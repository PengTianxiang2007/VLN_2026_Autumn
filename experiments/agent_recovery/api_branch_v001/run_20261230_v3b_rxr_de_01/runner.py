"""Run D/E on the current API V3-B pool, strictly after the four 500-run cohorts."""
import argparse
import csv
import fcntl
from functools import partial
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from prepare import ABL,CAP,GROUPS,HERE,OUT,PREVIOUS,PREV,PRIOR,ROOT,read,sha
sys.path.insert(0,str(ROOT))
from core.v3b_responses import MODEL, EFFORT, ENDPOINT
from scripts import run_v3b_transfer as transfer, v3b_api_pool
from scripts.evo_workers import freeze, save, utc
from scripts.run_branch_recovery import configuration
from scripts.v3b_pool import workers
from handoff import Transfer, accept
import routes
import schedule


def ready(state, root=PREVIOUS):
    if (state.get('phase')!='complete' or state.get('total')!=500 or state.get('scored')!=500
            or set(state.get('groups',{}))!=set(PRIOR)):
        return False
    for group,n in PRIOR.items():
        s=state['groups'][group]
        if (s['phase']!='complete' or s['total']!=n or s['scored']!=n or s['active'] or s['exhausted']):
            return False
        folder=root/group
        if read(folder/'summary.json')['in_progress']:
            return False
        ids=(folder/'episodes.txt').read_text().split()
        if sha(folder/'episodes.txt')!=read(folder/'candidate.json')['ids_sha256']:
            return False
        with (folder/'paired.csv').open() as f:
            pairs=[(r['episode'],r['seed']) for r in csv.DictReader(f)]
        if len(set(ids))!=n or len(ids)!=n or len(pairs)!=n or set(pairs)!={(i,'100') for i in ids}:
            return False
    return True


def record(phase,**data):
    status=dict(phase=phase,utc=utc(),pid=os.getpid(),predecessor=PREVIOUS.name,
                total=600,max_recovery=CAP,**data)
    save(OUT/'dependency.json',status)
    print(status['utc'],phase,data,flush=True)


def wait(resources):
    pending=None
    last=None
    acquired=None
    while True:
        if any((d/'halt.json').exists() for d in [OUT]+[OUT/g for g in GROUPS]):
            record('cancelled')
            return False
        try:
            state=read(PREV/'status.json')
            phase,n=state['phase'],state['scored']
            if n>=475 and phase in ('running','complete'):
                resources.observe(state)
                if pending is None:
                    pending={PREV/g/'episodes'/i/'scored.json' for g in PRIOR
                             for i in (PREVIOUS/g/'episodes.txt').read_text().split()}
                    if len(pending)!=500:
                        raise ValueError('Incomplete predecessor manifest')
                pending={p for p in pending if not p.exists()}
                if not pending:
                    if acquired is None:
                        acquired=time.monotonic()
                    if time.monotonic()-acquired<45:
                        resources.collect()
                    else:
                        resources.close()
            else:
                resources.close()
                pending=acquired=None
            if ready(state) and pending==set():
                pool=read(PREV/'concurrency.json')
                if not (pool['active'] or pool['queued'] or pool['recovery_queue'] or pool['residents']):
                    save(OUT/'prerequisite.json',dict(utc=utc(),pid=state['pid'],scored=n,
                         groups={g:sha(PREVIOUS/g/'paired.csv') for g in PRIOR}))
                    record('starting',previous_scored=n,previous_finished=state['utc'],
                           retained_pairs=list(resources.held))
                    return True
            if (phase,n)!=last:
                record('waiting_for_500',previous_phase=phase,previous_scored=n)
                last=(phase,n)
            time.sleep(.25 if n>=495 and phase=='running' else 2 if n>=475 else 12)
        except (OSError, KeyError, ValueError, csv.Error) as exc:
            resources.close()
            record('waiting_for_500',read_error=type(exc).__name__)
            time.sleep(10)


def register(run,out):
    group=run.name
    expert,bench,n=GROUPS[group]
    prior=group.replace('300','150')
    frozen=read(PREV/prior/'launch.json')
    cfg=read(run/'candidate.json')
    ids=(run/'episodes.txt').read_text().split()
    ref=read(run/'native.json')
    p=frozen['protocol'].copy()
    old_prefix=str(PREVIOUS.relative_to(ROOT))+'/'
    # The exact API transport, prompts, MDW, action tools, scoring and expert code used on F.
    files=[]
    for rel,expected in frozen['snapshot'].items():
        if rel.startswith(old_prefix):
            continue
        if sha(ROOT/rel)!=expected:
            raise ValueError('Changed runtime: '+rel)
        files.append(ROOT/rel)
    for f in ('b.md','source_b.json'):
        if sha(HERE/f)!=frozen['snapshot'][old_prefix+f]:
            raise ValueError('Unexpected V3-B source '+f)
    if not (p['expert']==cfg['expert']==ref['expert']==expert and p['benchmark']==bench==ref['benchmark']=='rxr'
            and list(ref['episodes'])==ids and len(ids)==len(set(ids))==n==cfg['n']
            and sha(run/'episodes.txt')==cfg['ids_sha256'] and sha(run/'native.json')==cfg['reference_sha256']
            and sha(ROOT/ref['source'])==ref['source_sha256'] and cfg['prompt_sha256']==sha(HERE/'b.md')
            and (p['model'],p['effort'],p['service_tier'],p['endpoint'],p['network'])==(MODEL,EFFORT,'default',ENDPOINT,'direct')
            and p['threads']==[['review','select','execute']] and p['seed']==ref['seed']==100
            and p['supervisor_seed']==2 and p['budget']==ref['budget']==500 and p['max_interventions']==3
            and p['max_external_moves_per_takeover'] is None and p['max_recovery']==cfg['max_recovery']==CAP==15
            and cfg['pairs']==p['max_pairs']==transfer.MAX_PAIRS==4
            and p['recovery_reads']==cfg['recovery_reads']==['spatiotemporal','progress']):
        raise ValueError('Unverified cohort or protocol: '+group)
    _,systems,_=configuration()
    files += [*HERE.glob('*.py'),HERE/'start.sh',HERE/'cohort.csv',HERE/'b.md',HERE/'source_b.json',
              HERE/'efficiency/ledger.py',ABL/'efficiency/collect.py',
              run/'candidate.json',run/'native.json',run/'episodes.txt']
    p.update(ids=ids,controller='api_v3b_pool_'+group,prerequisite=PREVIOUS.name,
             route_priority=list(routes.ENDPOINTS))
    freeze(out,files,p)
    return ids,systems,p['navigation_prompts']


def register_all():
    ids={}
    for g in GROUPS:
        ids[g],_,_=register(HERE/g,OUT/g)
        for d in ('workers','episodes'):
            (OUT/g/d).mkdir(exist_ok=True)
    if ids['stream_rxr300']!=ids['asena_rxr300'] or sum(map(len,ids.values()))!=600:
        raise ValueError('Unmatched D/E cohorts')
    return ids


def dispatch(args,resources):
    ids=register_all()
    v3b_api_pool.configure(CAP,routes.credentials())
    transfer.dispatch=partial(schedule.dispatch,resources=resources)
    transfer.launch=resources.launch
    record('dispatched',previous_scored=500)
    with (OUT/'efficiency.log').open('ab') as log:
        ledger=subprocess.Popen([sys.executable,'-Bu',str(HERE/'efficiency/ledger.py'),'--watch',str(os.getpid())],
                                cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        code=workers.dispatch(args,OUT,ids)
        end=read(OUT/'status.json')
        done=code==0 and end['phase']=='complete' and end['scored']==end['total']==600
        record('complete' if done else 'interrupted',scored=end['scored'],exit_code=code)
        if ledger.wait()!=0:
            print('See efficiency.log for the report error',flush=True)
        subprocess.run([sys.executable,'-Bu',str(HERE/'finish.py')],cwd=ROOT,check=True)
        return int(not done)


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--group',choices=GROUPS)
    parser.add_argument('--worker')
    parser.add_argument('--lane')
    parser.add_argument('--gpu',type=int)
    parser.add_argument('--qwen-gpu',type=int)
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    if args.root.resolve()!=HERE or args.prepare_only and args.worker:
        parser.error('Invalid run or worker')
    transfer.SCRIPT=HERE/'runner.py'
    transfer.GROUPS=GROUPS
    transfer.register=register
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,transfer.terminate)
    if args.worker:
        if not args.group or not ready(read(PREV/'status.json')):
            raise RuntimeError('Predecessor not complete')
        accept(args)
        v3b_api_pool.configure(CAP)
        workers.PooledAgent=routes.Agent
        return workers.worker(args,HERE/args.group,OUT/args.group)
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids=register_all()
        if args.prepare_only:
            print('Prepared', {g:len(v) for g,v in ids.items()},'routes', [r[0] for r in routes.credentials()],
                  'recovery cap',CAP,'No GPU or HTTP requests.')
            return 0
        if (OUT/'status.json').is_file() and read(OUT/'status.json')['phase']=='complete':
            return 0
        resources=Transfer()
        try:
            if not wait(resources):
                return 1
            return dispatch(args,resources)
        except BaseException as exc:
            record('interrupted',error=type(exc).__name__)
            raise
        finally:
            resources.close()


if __name__=='__main__':
    sys.exit(main())
