"""Resident worker. One start and two retries per initial failure, per benchmark."""
from contextlib import ExitStack
import argparse
import os
import time

from retry import (HERE, ROOT, OUT, STAGES, POLICIES, fixed, controls, folder, allocation,
                   state, finish, source_files, signature, validate_prior, empty, read, once, hash_json)
from scripts.evo_workers import enter, freeze, resident, claim, utc, save
from scripts.evo_train_env import drop_metrics, segment_only
from selected import run_trial
from core.evo_resume.judge import FrozenJudge


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--gpu', type=int, required=True)
    parser.add_argument('--stage', choices=STAGES, required=True)
    parser.add_argument('--seal', required=True)
    parser.add_argument('--worker', action='store_true')
    parser.set_defaults(expert='streamvln')
    args = parser.parse_args()
    enter(HERE / 'run_retry.py', args)
    validate_prior()
    assert args.seal == signature()
    stage = args.stage
    dest = OUT / stage
    ids = [q['eid'] for q in fixed.rows(stage)]
    benchmark = 'opennav100' if stage == 'open' else 'r2r'
    files, code = source_files()
    protocol = dict(expert=args.expert, stage=stage, benchmark=benchmark, seed=100, budget=500,
                    episodes=ids, manifest=fixed.MANIFEST, policies={k:list(v) for k,v in POLICIES.items()},
                    initial=empty(), seal=args.seal, starts=3, retry_mask='F0', monitor=code,
                    judge='MOON Judge 1500', tau=2.54, window=3, external_limit=52)
    freeze(dest, files, protocol)
    once(state(dest, 0), empty())
    if (dest / 'complete.json').is_file():
        return
    with ExitStack() as stack:
        with segment_only():
            world, expert, progress = stack.enter_context(resident(args, ids, dest, benchmark=benchmark))
        drop_metrics(expert)
        import torch
        progress('loading_judge')
        log = dest / f'judge-{args.gpu}-{os.getpid()}.log'
        with FrozenJudge(log) as judge:
            print('RESIDENT', judge.info, flush=True)
            for k in range(3):
                subset = allocation(dest, k, ids)
                bank = read(state(dest, k))
                extra = controls(dest, k)
                for e in subset:
                    path = folder(dest, k, e)
                    if (path / 'scored.json').is_file():
                        continue
                    with claim(path) as ok:
                        if not ok:
                            continue
                        progress('running', block=stage, round=k, eid=e, judge=judge.info, policy=hash_json(bank))
                        if len(list(path.glob('failure-*.json'))) >= 2:
                            raise RuntimeError(f'Inspect repeated technical failure at {path}')
                        start = time.perf_counter()
                        try:
                            run_trial(world, expert, judge, bank, k, e, path, args.gpu, controls=extra)
                        except Exception as ex:
                            save(path / f'failure-{os.getpid()}-{time.time_ns()}.json',
                                 dict(utc=utc(), seconds=time.perf_counter()-start, error=repr(ex)[:900]))
                            raise
                    torch.cuda.empty_cache()
                if not finish(dest, k, subset):
                    # Another worker is finishing the remaining cases and continues with the next round.
                    break
                print('COMMITTED', stage, k, flush=True)
            print('JUDGE_PEAK_MIB', judge.peak, flush=True)


if __name__ == '__main__':
    main()
