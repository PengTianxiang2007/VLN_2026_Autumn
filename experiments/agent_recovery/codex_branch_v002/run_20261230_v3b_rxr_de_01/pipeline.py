"""Bind the two 300-episode cohorts to the same V3-B dispatcher and worker."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0,str(ROOT))
from scripts import run_v3b_transfer as transfer
from scripts.evo_workers import digest, freeze

BASE = transfer.SCRIPT
EXPECTED = '28937cae9d0b026cf7a7dcf4b9d3aa52b2f20d15486fae1662d7195aee00f7ce'
COHORTS = {'stream_rxr300': ('streamvln','rxr',300), 'asena_rxr300': ('asenavln','rxr',300)}


def freeze_de(out, files, protocol):
    freeze(out,files+[BASE,HERE/'after.py',HERE/'cohort.csv',HERE/'report.py',HERE/'finish.py'],protocol)


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--group',choices=COHORTS)
    parser.add_argument('--worker')
    parser.add_argument('--gpu',type=int)
    parser.add_argument('--qwen-gpu',type=int)
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    args.root=args.root.resolve()
    if args.root!=HERE or digest(BASE)!=EXPECTED:
        raise ValueError('Experiment path or original V3-B dispatcher differs')
    # This binding lives only in the new interpreter. Keep running source files untouched.
    transfer.GROUPS=COHORTS
    transfer.SCRIPT=Path(__file__).resolve()
    transfer.freeze=freeze_de
    signal.signal(signal.SIGTERM,transfer.terminate)
    signal.signal(signal.SIGINT,transfer.terminate)
    if args.worker and args.prepare_only:
        parser.error('Preparation cannot run a worker')
    if not args.prepare_only:
        from after import ready
        if not ready():
            raise RuntimeError('The previous 400 tasks have not finished')
    if args.worker:
        return transfer.run_worker(args,HERE/args.group,OUT/args.group)
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/'dispatcher.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids={}
        for group in COHORTS:
            ids[group],_,_=transfer.register(HERE/group,OUT/group)
            for directory in ('workers','episodes'):
                (OUT/group/directory).mkdir(exist_ok=True)
        if ids['stream_rxr300']!=ids['asena_rxr300']:
            raise ValueError('Paired IDs differ')
        if args.prepare_only:
            print('Prepared 300 paired IDs for each expert. No GPU or model was started.')
            return 0
        return transfer.dispatch(args,OUT,ids)


if __name__=='__main__':
    sys.exit(main())
