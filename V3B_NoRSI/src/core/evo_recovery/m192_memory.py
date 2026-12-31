"""M192 stores each observed junction in the review that produced it."""
from . import structured


def history(memory):
    """Read either the current timeline or an archived split memory."""
    if 'spatiotemporal' in memory:
        return memory['spatiotemporal']
    return memory['temporal']


def junctions(memory):
    """Latest observation per frame, in order of first appearance."""
    if 'spatiotemporal' not in memory:
        return memory['spatial']
    # Replacing a dict value keeps its position. Revising an older junction
    # must not displace a newer one as the detector's latest_fork.
    by_frame = {fork['at']: fork for row in memory['spatiotemporal'] for fork in row['forks']}
    return list(by_frame.values())


def latest_fork(memory):
    forks = junctions(memory)
    return forks[-1] if forks else None


def fields(memory):
    """Normalize field names for scoring both old and new result files."""
    keys = set(memory)
    if {'temporal', 'spatial'} <= keys and 'spatiotemporal' not in keys:
        return (keys - {'temporal', 'spatial'}) | {'spatiotemporal'}
    return keys


class M192Memory(dict):
    """Expose the frozen detector's two lookup keys without storing them.

    structured.update writes accepted forks into each appended review. Its
    legacy index updates operate on a temporary list and need no persistence.
    Iteration and JSON serialization only see the actual stored fields.
    """
    def __missing__(self, key):
        if 'spatiotemporal' in self:
            if key == 'temporal':
                return self['spatiotemporal']
            if key == 'spatial':
                return junctions(self)
        raise KeyError(key)


def new_memory(instruction):
    progress = structured.new_memory(instruction)['progress']
    return M192Memory(spatiotemporal=[], progress=progress)
