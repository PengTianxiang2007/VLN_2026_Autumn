"""Learn a handback from the single outcome of the instruction actually sent."""
from core.evo_bridge.memory import WORD, locate


def readout(instruction, answer):
    word, residual = locate(instruction, answer)
    n = len(WORD.findall(instruction))
    group = None if not word else ('large' if word * 2 >= n else 'small')
    return dict(group=group, word=word, words=n, suffix=residual)


def empty():
    # Rows are [observations, successes], separately for each feasible command.
    return {g: {op: [0, 0] for op in ('full', 'cut')} for g in ('small', 'large')}


def update(before, feedback):
    after = empty()
    for g, cell in after.items():
        for op in cell:
            n, s = before[g][op]
            assert 0 <= s <= n
            cell[op] = [n, s]
    for g, op, success in feedback:
        assert success in (0, 1)
        assert (g is not None and g in after) or (g is None and op == 'full')
        if g is None:
            continue
        counts = after[g][op]
        counts[0] += 1
        counts[1] += success
    return after


def choose(counts, group):
    if group is None:
        return 'full'
    if group == 'pooled':
        cell = {op: [sum(r[op][i] for r in counts.values()) for i in (0, 1)]
                for op in ('full', 'cut')}
    else:
        cell = counts[group]
    (n0, s0), (n1, s1) = cell['full'], cell['cut']
    if min(n0, n1) >= 2 and (s1 + 1) * (n0 + 2) > (s0 + 1) * (n1 + 2):
        return 'cut'
    return 'full'


def select(counts, group, block='eval', rank=None):
    """The current trial cannot update its own choice."""
    assert block in ('first', 'second', 'eval')
    if block != 'eval':
        assert type(rank) is int and rank >= 0
    if group is None:
        return 'full'
    if block == 'first':
        return ('full', 'cut')[rank % 2]
    op = choose(counts, group)
    if block == 'second' and rank % 3 == 2:
        return 'cut' if op == 'full' else 'full'
    return op
