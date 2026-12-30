"""Run registered, independently frozen V3 prompt candidates on OpenNav-100 subsets."""
import argparse
import fcntl
from functools import partial
import os
from pathlib import Path
import re
import signal
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.evo_recovery.codex_branch import EFFORT, LAUNCHER, MODEL, server
from core.evo_recovery.prompt_branch import EXPLICIT, PromptAgent, PromptEpisode
from core.evo_recovery.service import terminate
from scripts import run_codex_branch as native
from scripts import run_parallel_branch as shared
from scripts.evo_workers import digest, freeze

SCRIPT = Path(__file__).resolve()


def register(run, out, ids, config):
    systems, files = native.validated_inputs(ids, subset=True)
    source = run.parent/'prompts'/(config['prompt'] + '.md')
    pieces = re.split(r'^# (base|review|select|execute)\s*$', source.read_text(), flags=re.M)
    if pieces[1::2] != ['base', 'review', 'select', 'execute'] or not all(s.strip() for s in pieces[2::2]):
        raise ValueError('Expected base and three prompt sections')
    prompts = dict(zip(pieces[1::2], (s.strip() for s in pieces[2::2])))
    if config['tier'] not in ('default', 'priority') or not 1 <= config['pairs'] <= 4:
        raise ValueError('Unexpected worker configuration')
    if config['prompt_sha256'] != digest(source):
        raise ValueError('Registered prompt changed')
    files.extend([SCRIPT, native.SCRIPT, shared.SCRIPT, shared.BASE, source, run.parent/'start.sh',
                  run/'episodes.txt', run/'candidate.json', ROOT/'tests/test_prompt_branch.py'])
    freeze(out, files, dict(ids=ids, benchmark='opennav100', expert='streamvln', workers=config['pairs'],
                            seed=100, supervisor_seed=2, budget=500, max_interventions=3,
                            max_external_moves_per_takeover=None, monitor='MDW fixed10 async, STOP barrier',
                            controller='codex_branch_'+run.name, base='branch_recovery_v003',
                            threads=native.STAGES['v3'], stage1='text + explicit observe',
                            navigation_prompts=prompts, tools=EXPLICIT, launcher=str(LAUNCHER),
                            launcher_sha256=digest(LAUNCHER), model=MODEL, effort=EFFORT,
                            service_tier=config['tier'], network='dove-proxy',
                            technical_attempts=shared.EPISODE_ATTEMPTS, stalled_worker_exits=shared.MAX_STALLED_EXITS))
    return systems, prompts


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    parser.add_argument('--gpu', type=int, help=argparse.SUPPRESS)
    parser.add_argument('--qwen-gpu', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, terminate)
    run = args.run.resolve()
    out = ROOT/'outputs'/run.relative_to(ROOT/'experiments')
    ids = (run/'episodes.txt').read_text().split()
    config = shared.read(run/'candidate.json')
    args.expert, args.pairs = 'streamvln', config['pairs']
    if args.worker:
        systems, prompts = register(run, out, ids, config)
        return native.worker(args, run, out, ids, systems, episode_type=PromptEpisode,
                             open_server=partial(server, tier=config['tier'], base=prompts['base'], specs=EXPLICIT),
                             make_agent=lambda api, _: PromptAgent(api, prompts))
    out.mkdir(parents=True, exist_ok=True)
    with (out/'dispatcher.lock').open('a') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        register(run, out, ids, config)
        for name in ('workers', 'episodes'):
            (out/name).mkdir(exist_ok=True)
        if shared.report(run, out, ids)['scored'] == len(ids):
            return 0
        return shared.dispatch(args, run, out, ids, run.name, script=SCRIPT, poll_s=5)


if __name__ == '__main__':
    sys.exit(main())
