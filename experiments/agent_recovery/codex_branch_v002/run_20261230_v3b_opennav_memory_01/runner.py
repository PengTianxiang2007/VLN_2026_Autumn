"""Register separate StreamVLN cohorts using the frozen V3-B scheduling implementation."""
import argparse
import fcntl
from functools import partial
import os
from pathlib import Path
import signal
import sys

from prepare import HERE, ROOT, ARMS, sha
from after import OUT, read, ready

sys.path.insert(0,str(ROOT))
from core.evo_recovery import prompt_branch
from scripts import run_v3b_transfer as transfer
from scripts.evo_workers import freeze
from scripts.v3b_pool import workers
from scripts.v3b_pool.broker import MAX_CODEX, MAX_PAIRS
from visibility import AblationAgent, AblationEpisode, field_guide, prompts_for

ORIGINAL = transfer.SCRIPT
POOL = ROOT/'scripts/v3b_pool'


def register(out, files, protocol):
    arm = out.name
    settings = read(HERE/arm/'candidate.json')
    if (settings['recovery_reads']!=list(ARMS[arm]) or
            settings['full_sha256']!=sha(HERE/'full_b.csv') or
            protocol['ids']!=read(HERE/'source_b.json')['protocol']['ids']):
        raise ValueError('Changed ablation settings or IDs')
    snapshots = [ORIGINAL,HERE/'full_b.csv',*HERE.glob('*.py'),*POOL.glob('*.py')]
    protocol = dict(protocol,workers='shared native sessions',max_codex=MAX_CODEX,
                    max_pairs=MAX_PAIRS,recovery_reads=list(ARMS[arm]),
                    ablation_stage='review, select, execute',field_guide=field_guide(arm),
                    navigation_prompts=prompts_for(protocol['navigation_prompts'],arm),
                    handoff_index='MDW' if 'progress' in ARMS[arm] else 'static instruction punctuation')
    freeze(out, files+snapshots, protocol)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser()
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--group',choices=ARMS)
    p.add_argument('--worker')
    p.add_argument('--lane')
    p.add_argument('--gpu',type=int)
    p.add_argument('--qwen-gpu',type=int)
    p.add_argument('--prepare-only',action='store_true')
    args = p.parse_args()
    args.root = args.root.resolve()
    if args.root!=HERE or MAX_PAIRS!=transfer.MAX_PAIRS or MAX_CODEX!=10:
        raise ValueError('Unexpected root or pool settings')
    if sha(ORIGINAL)!='28937cae9d0b026cf7a7dcf4b9d3aa52b2f20d15486fae1662d7195aee00f7ce':
        raise ValueError('Transfer code changed')
    if args.prepare_only and (args.worker or args.lane):
        p.error('Cannot prepare and run a worker')
    if not args.prepare_only and not ready():
        raise RuntimeError('The initial 400 tasks must be fully scored')
    transfer.SCRIPT = HERE/'runner.py'
    transfer.GROUPS = {g:('streamvln','opennav100',100) for g in ARMS}
    transfer.freeze = register
    signal.signal(signal.SIGTERM,transfer.terminate)
    signal.signal(signal.SIGINT,transfer.terminate)
    if args.worker:
        if not args.group:
            p.error('Worker requires a group')
        if args.lane:
            # One driver process belongs to only one arm. No global changes in a
            # resident model process or in the other running evaluations.
            protocol = read(OUT/args.group/'launch.json')['protocol']
            if protocol['recovery_reads']!=list(ARMS[args.group]):
                raise RuntimeError('Wrong memory arm')
            prompt_branch.FIELD_GUIDE = protocol['field_guide']
            workers.PooledAgent = partial(AblationAgent,arm=args.group)
            workers.PooledEpisode = AblationEpisode
        return workers.worker(args,HERE/args.group,OUT/args.group)
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/'dispatcher.lock').open('a') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids = {}
        for group in ARMS:
            ids[group],_,_ = transfer.register(HERE/group,OUT/group)
            for sub in ('workers','episodes'):
                (OUT/group/sub).mkdir(exist_ok=True)
        if len(set(tuple(v) for v in ids.values()))!=1:
            raise ValueError('Unpaired cohorts')
        if args.prepare_only:
            print('Frozen three paired 100-episode StreamVLN arms. No GPU or Codex started.')
            return 0
        return workers.dispatch(args,OUT,ids)


if __name__=='__main__':
    sys.exit(main())
