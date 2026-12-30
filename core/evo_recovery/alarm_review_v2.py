"""Extend the locked V1 selection with six chronological context frames at most."""
import re

from .alarm_review_once import prepare_input as prepare_v1
from .m192_memory import junctions

MAX_IMAGES = 24


def prepare_input(snapshot):
    state, original = prepare_v1(snapshot)
    memory = state['memory']
    rows = memory['spatiotemporal']
    t = state['current_frame']
    frames = dict(original)
    limit = min(MAX_IMAGES, len(original) + 6, t + 1)
    available = set(range(t+1)) - frames.keys()

    def take(i, role):
        if i in available and len(frames) < limit:
            available.remove(i)
            frames[i] = f'F{i} ({role})'

    def surround(first, last, role):
        # F[first] and F[last] are the two boundary views of an action span.
        prior = max((i for i in available if i <= first), default=None)
        later = min((i for i in available if i >= last), default=None)
        take(prior, f'before {role}')
        take(later, f'after {role}')

    progress = memory['progress']
    proof = progress['proof']
    # The current frame has already been supplied. Use the latest earlier
    # observation or progress evidence when no final goal proof is available.
    evidence = list(proof) + [row.get('evidence') for row in rows]
    anchor = max((f for f in evidence if f is not None and 0 <= f < t), default=None)

    if state['proposed_stop']:
        for i in sorted(available, reverse=True)[:4]:
            take(i, 'STOP approach')
        if proof and len(proof) == len(progress['goals']):
            anchor = proof[-1]
    else:
        forks = junctions(memory)
        if forks:
            at = forks[-1]['at']
            surround(at-1, at+1, f'junction F{at}')
        moves = ''.join(row['executed'] for row in rows)
        turns = list(re.finditer('[LR]+', moves))
        if turns:
            start, end = turns[-1].span()
            surround(start, end, f'turn F{start}-F{end}')

    if anchor is not None:
        surround(anchor-1, anchor+1, f'evidence F{anchor}')
    while available and len(frames) < limit:
        i = max(available, key=lambda f: (min(abs(f-j) for j in frames), f))
        take(i, 'route sample')
    return state, sorted(frames.items())
