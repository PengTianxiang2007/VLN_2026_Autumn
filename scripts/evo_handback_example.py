"""Reproduce a complete controlled handoff with a resident expert and the public interface."""
from argparse import ArgumentParser, SUPPRESS
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evo_handback import DEFAULT, decide, load_state
from core.evo_handoff.stream import sample_before
from core.evo_recovery import ACTIONS

# Recorded physical prefix of R2R-CE 1136. No future moves or answers are supplied.
EID = '1136'
PREFIX = 'LLLLLLFFFFRRF'
RETURN = 'RRRRRRRRRRFFFFFFFFRFL'
VIEWS = {'aligned': 'LLLRRR', 'side': 'LLLLLL'}
CUTOFF = len(PREFIX + RETURN)


def handoff(bank, suffix):
    return decide(bank, frame=CUTOFF + len(suffix), correction=RETURN + suffix, cutoff=CUTOFF)


def replay(world, expert, bank, suffix):
    started = perf_counter()
    world.reset()
    frames = {}
    # This scripted correction has a known cutoff. The choice still waits for execution.
    requested = set(sample_before(CUTOFF))
    executed = []
    source = PREFIX + RETURN + suffix
    # During the correction only the action timeline and observed RGB are accessible.
    for step, command in enumerate(source):
        if step == len(PREFIX):
            interruption = perf_counter()
        if step in requested:
            frames[step] = world.image()
        world.step('SFLR'.index(command))
        executed.append(command)
        if world.done:
            raise RuntimeError('Task ended before the logged handoff')
    decision = decide(bank, frame=len(executed), correction=''.join(executed[len(PREFIX):]), cutoff=CUTOFF)
    assert frames.keys() == requested and len(frames) <= 8
    assert decision == handoff(bank, suffix)
    elapsed = len(executed)
    now = sha256(world.image().tobytes()).hexdigest()
    depth = sha256(world.obs['depth'].tobytes()).hexdigest()
    hashes = [sha256(frames[t].tobytes()).hexdigest() for t in decision.slots]
    calls = 0
    with decision.resume(expert, world.instruction, world.obs, frames.__getitem__) as (session, proposal):
        frames.clear()
        initial = list(proposal['actions'])
        while not world.done:
            calls += int(proposal['generated'])
            action = ACTIONS.index(proposal['actions'][0])
            world.step(action)
            executed.append('SFLR'[action])
            if not world.done:
                proposal = session.propose(world.obs, len(executed))
    score = world.score()
    now_s = perf_counter()
    assert elapsed < len(executed) <= 500 and score['episode_id'] == EID
    return dict(score, seed=100, decision=asdict(decision), initial=initial, released_at=elapsed,
                image=now, depth=depth, slots=hashes, retained=sorted(requested),
                actions=''.join(executed), takeovers=1,
                moves=elapsed-len(PREFIX), total_steps=len(executed), calls=calls,
                from_takeover=now_s-interruption, seconds=now_s-started)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('--gpu', type=int, help='physical GPU number, omit for a CPU preview')
    p.add_argument('--name', help='new run name under outputs/.../reproductions')
    p.add_argument('--state', choices=['zero'], help='use cold-start counts instead of the frozen release')
    p.add_argument('--worker', action='store_true', help=SUPPRESS)
    p.set_defaults(expert='streamvln')
    args = p.parse_args()
    if (args.gpu is None) != (args.name is None) or (args.name and not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', args.name)):
        p.error('For a rollout supply both --gpu and --name. Names use letters, digits, _ or -.')
    bank = load_state(args.state)
    if args.gpu is None:
        for label,suffix in VIEWS.items():
            print(label, json.dumps(asdict(handoff(bank, suffix))))
        return
    from scripts.evo_workers import enter, freeze, resident, save, utc
    enter(Path(__file__).resolve(), args)
    out = ROOT / 'outputs/agent_recovery/evo_recovery_v002/reproductions' / args.name
    out.mkdir(exist_ok=False, parents=True)
    files = [Path(__file__).resolve(),ROOT/'core/evo_handback.py',ROOT/'core/evo_turnback/choice.py',
             ROOT/'core/evo_handoff/stream.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    if not args.state:
        files += [DEFAULT, DEFAULT.with_suffix('.source.json')]
    freeze(out, files, dict(eid=EID, seed=100, expert=args.expert, state=bank, budget=500, views=VIEWS,
                            prefix=PREFIX, correction=RETURN, type='controlled handoff example'))
    save(out/'commit.json', dict(utc=utc(), plan={v:asdict(handoff(bank,s)) for v,s in VIEWS.items()}))
    with resident(args, [EID], out, benchmark='r2r') as (make, expert, progress):
        for view,suffix in VIEWS.items():
            progress('running', episode=EID, view=view)
            score = replay(make(EID), expert, bank, suffix)
            save(out/(view+'.json'),score)
            print(view,score['decision'],score['initial'],score['success'],score['spl'],flush=True)
    print('Recorded handoffs',out)


if __name__ == '__main__':
    main()
