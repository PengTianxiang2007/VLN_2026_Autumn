"""A frozen block of eight counters. Exploration is sampled outside the deployment policy."""
from hashlib import sha256

CONTEXTS = ('cleared', 'still')
ARMS = ('D', 'V')


def empty():
    return {c: {a: [0, 0] for a in ARMS} for c in CONTEXTS}


def update(bank, events):
    result = {c: {a: list(bank[c][a]) for a in ARMS} for c in CONTEXTS}
    for event in events:
        if set(event) != {'context', 'choice', 'success'} or type(event['success']) is not int or event['success'] not in (0, 1):
            raise ValueError('Expected exactly one binary terminal feedback per selected arm')
        counts = result[event['context']][event['choice']]
        counts[0] += event['success']
        counts[1] += 1
    return result


def greedy(cell):
    d, nd = cell['D']
    v, nv = cell['V']
    if min(nd, nv) >= 2 and (v+1)*(nd+2) > (d+1)*(nv+2):
        return 'V'
    return 'D'


def pooled(bank):
    cell = {a: [sum(bank[c][a][i] for c in CONTEXTS) for i in (0, 1)] for a in ARMS}
    return greedy(cell)


def explore(block, scene, eid):
    """True requests the other arm. No task, scene or route keys persist in the policy."""
    if block not in range(4):
        raise ValueError('Training blocks are 0 through 3')
    raw = sha256(f'evonav-release-v1/{scene}/{eid}'.encode()).digest()
    x = int.from_bytes(raw, 'big')
    return x % 2 == 1 if block == 0 else x % 3 == 0


def choose(bank, context, feasible, flip=False):
    if not feasible:
        return 'D'
    arm = greedy(bank[context])
    return ('V' if arm == 'D' else 'D') if flip else arm


def feedback(row):
    if row['b'] is None:
        return None
    return dict(context=row['context'], choice=row['choice'], success=row['outcomes']['live']['success'])
