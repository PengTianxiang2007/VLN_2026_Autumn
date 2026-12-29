"""Optional exploration during training. No changes to the frozen policy."""
from collections import Counter
from copy import deepcopy

from core.evo_handback import decide, load_state, validate
from core.evo_turnback.choice import sector


def training_block(bank, block):
    """Call the returned function once per handoff, in the planned order."""
    if type(block) is not int or block < 0 or (block == 0 and bank != load_state('zero')):
        raise ValueError('Start at block 0 with empty counts')
    frozen = deepcopy(validate(bank))
    seen = Counter()

    def choose(*, frame, correction, cutoff=None):
        context, _ = sector(correction)
        index = seen[context] + 1
        explore = index % (2 if block == 0 else 3) == 0
        decision = decide(frozen, frame=frame, correction=correction, cutoff=cutoff, explore=explore)
        seen[context] = index
        return decision

    return choose
