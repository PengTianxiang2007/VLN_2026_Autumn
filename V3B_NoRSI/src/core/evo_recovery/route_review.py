"""M39. Reuse the original subgoals and show the final approach at STOP."""
from . import simple, structured

VERSION = 'M39'

# The initial structured query defines the exact instruction spans once.
# Subsequent queries can revise the witnesses but cannot segment the task again.
FOLLOWUP_SYSTEM = '\n'.join(
    'Use the fixed original goals. Check the last progress assessment against the images.'
    if line.startswith('On the first review split ') else line
    for line in structured.SYSTEM.splitlines()
)
FOLLOWUP_SCHEMA = structured.obj(**{
    name: field for name, field in structured.SCHEMA['properties'].items() if name != 'cuts'
})


def last_approach(actions, start, end):
    """Find the last turn followed by a forward attempt, ignoring a final look around."""
    for t in range(end - 1, 0, -1):
        if actions[t] == 1 and actions[t - 1] in (2, 3):
            while t > 0 and actions[t - 1] in (2, 3):
                t -= 1
            return t
    return start


def stop_views(actions, start, end):
    """Keep four earlier views and four from the last approach, within the eight-image budget."""
    pivot = last_approach(actions, start, end)
    ids = set(simple.route_views(actions, pivot)[::2])
    ids.update(pivot + round((end - pivot) * i / 3) for i in range(4))
    # A short approach may have fewer than four distinct images.
    for t in reversed(simple.route_views(actions, end)):
        if len(ids) == 8:
            break
        ids.add(t)
    return sorted(ids)
