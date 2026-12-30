"""Pool entry point. The original dispatcher still owns the ID ledger and scoring."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import sys

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[2]
sys.path.insert(0, str(ROOT))
from scripts import run_v3b_transfer as transfer
from scripts.evo_workers import digest, freeze
from scripts.v3b_pool import workers
from scripts.v3b_pool.broker import MAX_CODEX, MAX_PAIRS

ORIGINAL = transfer.SCRIPT
TRANSFER = 'run_20261230_v3b_transfer_01'
MIGRATION = 'run_20261230_v3b_transfer_02'
DE = 'run_20261230_v3b_rxr_de_02'
FOLDER = ROOT/'experiments/agent_recovery/codex_branch_v002'
COHORTS = {'stream_rxr300':('streamvln','rxr',300),'asena_rxr300':('asenavln','rxr',300)}


def output(run):
    return ROOT/'outputs'/run.relative_to(ROOT/'experiments')


def register_pool(out, files, protocol):
    prior = out.parent.name==TRANSFER
    original_files = [ORIGINAL if f==SCRIPT else f for f in files]
    if prior:
        if not (out/'launch.json').exists():
            raise ValueError('Expected an existing transfer launch')
        freeze(out, original_files, protocol)  # verify only
        target = output(FOLDER/MIGRATION)/out.name
        extra = [FOLDER/MIGRATION/p for p in ('drain.py','start.sh')]
    else:
        target = out
        extra = [FOLDER/DE/p for p in ('after.py','report.py','finish.py','cohort.csv')]
    files = original_files + list(SCRIPT.parent.glob('*.py')) + extra
    schedule = dict(workers='shared native sessions', max_codex=MAX_CODEX, max_pairs=MAX_PAIRS,
                    release='after non-false-alarm verdict', resume='same cohort, handbacks first')
    freeze(target, files, dict(protocol, **schedule))


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--group')
    p.add_argument('--worker')
    p.add_argument('--lane')
    p.add_argument('--gpu',type=int)
    p.add_argument('--qwen-gpu',type=int)
    p.add_argument('--prepare-only',action='store_true')
    args = p.parse_args()
    args.root = args.root.resolve()
    run, dest = args.root, output(args.root)
    if run not in (FOLDER/TRANSFER,FOLDER/DE) or transfer.MAX_PAIRS!=MAX_PAIRS:
        p.error('Unregistered V3-B run')
    if digest(ORIGINAL)!='28937cae9d0b026cf7a7dcf4b9d3aa52b2f20d15486fae1662d7195aee00f7ce':
        raise ValueError('Original dispatcher changed')
    if run.name==DE:
        transfer.GROUPS = COHORTS
        if not args.prepare_only:
            sys.path.insert(0,str(run))
            from after import ready
            if not ready():
                raise RuntimeError('The previous 400 tasks have not finished')
    transfer.SCRIPT = SCRIPT
    transfer.freeze = register_pool
    signal.signal(signal.SIGTERM, transfer.terminate)
    signal.signal(signal.SIGINT, transfer.terminate)
    if args.worker:
        if args.prepare_only or args.group not in transfer.GROUPS:
            p.error('Invalid worker')
        return workers.worker(args,run/args.group,dest/args.group)
    dest.mkdir(exist_ok=True,parents=True)
    lock = 'registration.lock' if args.prepare_only else 'dispatcher.lock'
    with (dest/lock).open('a') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids = {}
        for group in transfer.GROUPS:
            ids[group],_,_ = transfer.register(run/group,dest/group)
            for sub in ('workers','episodes'):
                (dest/group/sub).mkdir(exist_ok=True)
        a,b = [ids[g] for g in ids if 'rxr' in g]
        if a!=b:
            raise RuntimeError('Expert cohorts do not match')
        if args.prepare_only:
            print('Verified V3-B, supervision, paired IDs and pool configuration:',run.name,flush=True)
            return 0
        return workers.dispatch(args,dest,ids)


if __name__=='__main__':
    sys.exit(main())
