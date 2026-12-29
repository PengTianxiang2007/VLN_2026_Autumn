"""Inspect the approach to a proposed stop. No future actions or navigation labels."""
import concurrent.futures as cf
import itertools
import sys
import time
from threading import Lock

from cohorts import HERE, OUT, ROOT, SAMPLE, now, read, sha
from inputs import examples, base, transfer
from engine import Reader
from probe import approach
from trail import pivot


QUESTION = """The walker has proposed STOP. Estimate how much walking is actually
left, even if the final turn or the exact wording is imperfect. Read the original
instruction to identify the intended destination. The optional caption log can
be wrong. Use the images, the sequence of turns and the approach to verify the
last landmark instance. Each F command attempts 0.25 m. L or R is a 15-degree
turn. F may be blocked. The final image is current. A nearby spot requiring at
most about 12 unobstructed forward steps to reach the intended spot is close
enough, even if the goal is behind the camera or across an adjacent threshold.
An earlier mistake may have been corrected. A future move mentioned in the
instruction might already have occurred between images. Do not infer a long
detour just from missing views. Briefly identify a visible anchor and the
remaining movement, if any, in under 20 words each. Then classify the current
place as at_goal, close, short_by_more_than_3m, wrong_branch or uncertain.
Use wrong_branch only for evidence of a wrong room, floor, overshoot or exit
requiring more than 3 metres to correct."""

SCHEMA = dict(anchor={'type': 'string'}, remaining={'type': 'string'},
              location={'type': 'string', 'enum': [
                  'at_goal', 'close', 'short_by_more_than_3m', 'wrong_branch', 'uncertain']})


def packet(instruction, actions, history):
    """Anchor the last 12 attempted forward steps. Also sample turns and earlier context."""
    t = len(actions)
    assert history[-1]['stop'] and history[-1]['end'] == t and 0 not in actions
    chosen = set(approach(actions, t, (4, 12, 24))) | {0, t}
    pool = set(pivot(actions, t)) - chosen
    while len(chosen) < 8 and pool:
        fid = max(pool, key=lambda j: (min(abs(j-k) for k in chosen), j))
        chosen.add(fid)
        pool.remove(fid)
    ids = sorted(chosen)
    commands = []
    for left, right in zip(ids, ids[1:]):
        turns = ['_FLR'[act] + str(len(list(run)))
                 for act, run in itertools.groupby(actions[left:right])]
        commands.append([left, right, ' '.join(turns)])
    # Use descriptions of the traversed places, excluding prior hypotheses.
    prior = history[:-1]
    indexes = sorted({round(j * (len(prior)-1)/7) for j in range(8)}) if prior else []
    captions = [[prior[j]['end'], prior[j]['read']['observed'][:210]] for j in indexes]
    return ids, dict(instruction=instruction, caption_log=captions, between_images=commands)


def verify_stop(reader, history):
    if not history[-1]['stop']:
        return {}
    t = reader.end
    ids, data = packet(reader.case['instruction'], reader.case['actions'][:t], history)
    value = reader.ask('route_debt', QUESTION, data, ids, SCHEMA)
    return dict(t=t, **value)


def inputs(group):
    if group in ('dev', 'a', 'b'):
        cases, image, source = examples(group)
        return image, ((c, source / (k+'.json')) for k,c in cases.items())
    assert group in ('validation', 'paired')
    if group == 'paired':
        from evaluate_profiles import verify
        assert 'debt' in verify()['features']
    seal = read(HERE / (group + '_sealed.json'))
    assert sha(SAMPLE) == seal['plan']
    def cases():
        for k, digest in seal['front'].items():
            p = OUT / 'rgb' / (k+'.json')
            assert sha(p) == digest
            yield read(p), OUT/'json_pass'/(k+'.json')
    return base.image, cases()


def batch(group):
    clients = read(OUT/'ports.json')
    folder = OUT/'debt'/group
    folder.mkdir(exist_ok=True, parents=True)
    source = folder/'route_debt.py'
    if not source.exists():
        source.write_bytes((HERE/source.name).read_bytes())
    assert sha(source) == sha(HERE/source.name)
    image, stream = inputs(group)
    ordinary = base.image
    mutex = Lock()
    def worker(slot, url):
        while True:
            with mutex:
                item = next(stream, None)
            if item is None:
                return
            case, path = item
            key = case['key']
            dest = folder/(key+'.json')
            if dest.exists():
                continue
            log = folder/(key+'.jsonl')
            if log.exists():
                log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
            record = read(path)
            assert record['key'] == key
            h = record['windows']
            r = Reader(slot, url, case, log)
            r.http = transfer.LongAnswer(r.http)
            r.end = h[-1]['end']
            start = time.monotonic()
            answer = verify_stop(r, h)
            base.write(dest, dict(key=key, slot=slot, evidence=answer, elapsed=time.monotonic()-start))
            print(now(), group, 'ok', key, slot, flush=True)
    try:
        # Older validations store images in RGB archives. Restrict this reader
        # override to an isolated process and restore it before the next batch.
        base.image = image
        with cf.ThreadPoolExecutor(len(clients)) as pool:
            jobs = [pool.submit(worker, *item) for item in clients.items()]
            for job in cf.as_completed(jobs):
                job.result()
    finally:
        base.image = ordinary
    print(now(), group, 'finished', flush=True)


if __name__ == '__main__':
    for name in sys.argv[1:]:
        batch(name)
