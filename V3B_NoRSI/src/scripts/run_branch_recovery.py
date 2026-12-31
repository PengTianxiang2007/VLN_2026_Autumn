"""V1 + single-loop recovery on OpenNav-100. Use --check for a local configuration check."""
import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.evo_recovery import alarm_review_once as v1
from core.evo_recovery.branch_episode import BranchEpisode, SolAgent
from core.evo_recovery.mdw_reader import BACKEND, QWEN_PYTHON, resident_mdw
from scripts.evo_workers import digest, enter, freeze, resident
from core.paths import CHECKPOINTS, resource_root

V1_INDEX = ROOT/'experiments/agent_recovery/current_best.json'
MDW_INDEX = ROOT/'experiments/deviation_progress/current_best.json'
SELECTION = ROOT/'experiments/agent_recovery'/BranchEpisode.version/'manifest.json'
SCORING = SELECTION.with_name('scoring_v2.json')


def scoring_sources():
    """Pin the evaluation revision separately from the historical controller."""
    revision = json.loads(SCORING.read_text())
    if revision['base_sha256'] != digest(SELECTION):
        raise ValueError('Scoring revision does not match the frozen recovery manifest')
    return revision['sha256']


def configuration():
    pointer = json.loads(V1_INDEX.read_text())['alarm_review']
    lock = ROOT/pointer['lock']
    if (pointer['version'], pointer['stage'], pointer['status']) != ('V1', 1, 'fixed'):
        raise ValueError('Expected the fixed V1 stage 1 policy')
    if digest(lock) != pointer['lock_sha256']:
        raise ValueError('V1 lock changed')
    policy = json.loads(lock.read_text())['policy']
    if (policy['system'], policy['max_images'], policy['network'], policy['tools']) != (
            v1.SYSTEM, v1.MAX_IMAGES, 'direct', []):
        raise ValueError('Unexpected V1 policy')
    for name, expected in policy['sources'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Changed V1 source: ' + name)
    mdw = json.loads(MDW_INDEX.read_text())['q4_provisional']['variants']['MDW']['forks']
    candidate = ROOT/mdw['candidate']
    if digest(candidate) != mdw['candidate_sha256']:
        raise ValueError('MDW candidate changed')
    design = json.loads(candidate.read_text())
    if design['variant'] != 'MDW' or design['read']:
        raise ValueError('Expected the full MDW fork writer')
    selected = json.loads(SELECTION.read_text())
    if selected['version'] != BranchEpisode.version or selected['stage1']['lock_sha256'] != pointer['lock_sha256']:
        raise ValueError('Recovery version or V1 lock mismatch')
    files = [V1_INDEX, lock, MDW_INDEX, candidate, SELECTION, SCORING]
    sources = {**selected['sha256'], **scoring_sources()}
    for name, expected in sources.items():
        if digest(ROOT/name) != expected:
            raise ValueError('Changed recovery source: ' + name)
        files.append(ROOT/name)
    return policy, design['systems'], files


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--expert', choices=['asenavln', 'streamvln'], default='streamvln')
    p.add_argument('--ids', nargs='+', default=[])
    p.add_argument('--gpu', type=int)
    p.add_argument('--qwen-gpu', type=int)
    p.add_argument('--output', type=Path)
    p.add_argument('--budget', type=int, default=500)
    p.add_argument('--max-interventions', type=int, default=3)
    p.add_argument('--check', action='store_true')
    p.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = p.parse_args()
    if not args.check:
        if not args.output or not args.ids or args.gpu is None or args.qwen_gpu is None:
            p.error('Supply --ids, --gpu, --qwen-gpu and a fresh --output')
        if args.gpu == args.qwen_gpu or min(args.gpu, args.qwen_gpu) < 0:
            p.error('Use two distinct GPU indices')
        if len(set(args.ids)) != len(args.ids) or not all(i.isdecimal() for i in args.ids):
            p.error('Use distinct numeric episode IDs')
        if min(args.budget, args.max_interventions) < 1:
            p.error('Invalid episode or recovery budget')
        if not args.worker:
            # enter() changes cwd to the selected backbone before re-executing this script.
            sys.argv.extend(['--output', str(args.output.absolute())])
    args.mode, args.seed = 'online', 100
    return args


def main():
    os.umask(0o077)
    args = parse()
    policy, systems, files = configuration()
    # Use the existing local installation when no environment was explicitly selected.
    if not resource_root().is_dir() and (ROOT.parents[2]/'resources').is_dir():
        os.environ.setdefault('VLN_RESOURCE_ROOT', str(ROOT.parents[2]/'resources'))
    required = [BACKEND, QWEN_PYTHON, QWEN_PYTHON.with_name('llama-server'),
                resource_root()/'models'/CHECKPOINTS[args.expert],
                resource_root()/'assets/StreamVLN/opennav100/rand100.json.gz']
    if args.expert == 'asenavln':
        required.append(resource_root()/'software/asena/upstream/asena_vln')
    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)
    if args.check:
        print(BranchEpisode.version, 'and MDW verified locally.', policy['model'], policy['effort'],
              'direct. V1 up to', policy['max_images'], 'images. Recovery starts text-only. No inference.')
        return
    enter(Path(__file__).resolve(), args)
    key = os.environ.pop('RECOVERY_API_KEY', '') or getpass('Codebot key (hidden): ').strip()
    if not key:
        raise ValueError('Missing Codebot credential')
    agent = SolAgent(key, policy)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    files.extend([Path(__file__).resolve(), BACKEND, ROOT/'core/recovery_harness.py',
                  ROOT/'core/rsi_harness.py', ROOT/'core/recovery_responses.py',
                  ROOT/'backbone/asenavln/rsi.py', ROOT/'backbone/asenavln/vlnverse/adapter.py'])
    freeze(out, files, dict(vars(args), output=str(out), version=BranchEpisode.version,
                            benchmark='opennav100', monitor='MDW fixed10', supervisor_seed=2,
                            review='V1', model=policy['model'], effort=policy['effort'], network='direct'))
    with resident(args, args.ids, out, seed=args.seed, budget=args.budget) as (world, expert, update):
        with resident_mdw(args.qwen_gpu, out, systems) as reader:
            for eid in args.ids:
                update('running', episode=eid)
                row = BranchEpisode(out/('episode-'+eid), world(eid), expert, reader, agent, args).run()
                print(json.dumps({k: row[k] for k in ('episode_id', 'success', 'spl', 'steps',
                                                       'takeovers', 'external_moves', 'seconds')}), flush=True)


if __name__ == '__main__':
    main()
