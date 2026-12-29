"""FP8 fixed-motion checkpoints. A proposed STOP takes priority over a due motion check."""
from functools import partial

def fixed(actions, period):
    start=0
    for end in range(len(actions)+1):
        if end<len(actions) and actions[end]==0:
            yield start,end,True
            return
        if end-start==period:
            yield start,end,False
            start=end

CLOCKS={'fixed14':partial(fixed,period=14),'fixed18':partial(fixed,period=18)}
