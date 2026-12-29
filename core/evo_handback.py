"""Hand control to a resident StreamVLN after an arbitrary external physical correction.

The selector uses only executed movements and a frozen table. Neither a simulator
nor task labels are required to decide what to send to the expert.
"""
import argparse
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, asdict
from hashlib import sha256
import json
from pathlib import Path

from core.evo_handoff.stream import WithHistory, sample_before
from core.evo_turnback import choice


ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'experiments/agent_recovery/evo_recovery_v002/reproductions/interface_G4.json'


def validate(bank):
    if not isinstance(bank, dict) or set(bank) != set(choice.empty()):
        raise ValueError('Expected two contexts: straight and turned')
    for cell in bank.values():
        if not isinstance(cell, dict) or set(cell) != {choice.COLD, choice.WARM}:
            raise ValueError('Expected original and history in both contexts')
        for pair in cell.values():
            if (not isinstance(pair, list) or len(pair) != 2 or
                    not all(type(v) is int for v in pair) or not 0 <= pair[0] <= pair[1]):
                raise ValueError('Expected [successes, trials] for each decision')
    return bank


def load_state(path=None):
    if path == 'zero':
        return choice.empty()
    data = (DEFAULT if path is None else Path(path)).read_bytes()
    if path is None:
        info = json.loads(DEFAULT.with_suffix('.source.json').read_bytes())
        if (info['source'] != 'run_20261226_42_interface_train' or
                info['sha256'] != sha256(data).hexdigest() or info['state'] != DEFAULT.name):
            raise ValueError('Inconsistent interface release')
    return validate(json.loads(data))


@dataclass(frozen=True)
class Decision:
    frame: int
    sector: str
    angle: int
    arm: str
    slots: tuple

    def feedback(self, success):
        if type(success) is not int or success not in (0, 1):
            raise ValueError('Provide a single terminal success bit')
        return self.sector, self.arm, success

    @contextmanager
    def resume(self, expert, instruction, observation, rgb_at):
        """Yield a new session and its first unexecuted proposal. Close it on exit."""
        if expert.name != 'streamvln':
            raise ValueError('This interface was evaluated on StreamVLN')
        session = None
        try:
            with expert.isolate():
                if self.arm == choice.WARM:
                    frames = [(i, rgb_at(i)) for i in self.slots]
                    session = WithHistory(expert, instruction, self.frame, frames)
                else:
                    session = expert.open(instruction, [], None)
                plan = session.propose(observation, self.frame)
                if not plan['generated'] or plan['frames'] != [*self.slots, self.frame]:
                    raise RuntimeError('Unexpected history or queue in first generation')
            yield session, plan
        finally:
            if session is not None:
                session.close()


def decide(bank, *, frame, correction, cutoff=None, explore=False):
    """F advances 0.25 m. L and R turn by 15 degrees. The cutoff is exclusive."""
    validate(bank)
    if not isinstance(correction, str) or set(correction) - set('FLR') or 'F' not in correction:
        raise ValueError('Pass executed correction actions as FLR text with at least one F')
    if type(frame) is not int or frame < len(correction):
        raise ValueError('frame is the absolute count of all actions through handoff')
    if cutoff is None:
        cutoff = frame
    if type(cutoff) is not int or not 0 < cutoff <= frame:
        raise ValueError('Image history must end at or before handoff')
    context, angle = choice.sector(correction)
    arm = choice.prefer(bank[context])
    if explore:
        arm = choice.COLD if arm == choice.WARM else choice.WARM
    slots = tuple(sample_before(cutoff)) if arm == choice.WARM else ()
    return Decision(frame, context, angle, arm, slots)


def next_block(bank, experiences):
    """Make a separate new table from (Decision, terminal bit) pairs."""
    updated = deepcopy(validate(bank))
    choice.update(updated, (d.feedback(success) for d, success in experiences))
    return updated


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--state', help='Default: sealed interface G4. Supply zero for an empty bank.')
    p.add_argument('--frame', type=int, required=True)
    p.add_argument('--correction', required=True)
    p.add_argument('--cutoff', type=int)
    args = p.parse_args()
    decision = decide(load_state(args.state), frame=args.frame, correction=args.correction, cutoff=args.cutoff)
    print(json.dumps(asdict(decision)))
