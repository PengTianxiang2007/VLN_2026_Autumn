"""Learn whether to leave control with the native expert at a feasible alarm."""
from copy import deepcopy
from math import isfinite

CELLS = ('sustained', 'other')
ARMS = ('A', 'V')


def empty():
    return {c: {a: [0, 0] for a in ARMS} for c in CELLS}


def context(raw):
    """Raw scores of the last one to three judged proposals, including the alarm."""
    if not 1 <= len(raw) <= 3 or not all(map(isfinite, raw)) or sum(raw)/len(raw) <= 2.54:
        raise ValueError('Expected a first MOON alarm')
    return 'sustained' if len(raw) == 3 and min(raw) > 2.54 else 'other'


def prefer(cell):
    (a, n), (v, m) = (cell[k] for k in ARMS)
    return 'V' if min(n, m) >= 2 and (v+1)*(n+2) > (a+1)*(m+2) else 'A'


def decision(bank, raw, feasible):
    return prefer(bank[context(raw)]) if feasible else 'A'


def update(bank, events):
    newer = deepcopy(bank)
    for cell, arm, success in events:
        if cell not in CELLS or arm not in ARMS or type(success) is not int or success not in (0, 1):
            raise ValueError('Expected context, one executed decision, and one terminal bit')
        newer[cell][arm][0] += success
        newer[cell][arm][1] += 1
    return newer
