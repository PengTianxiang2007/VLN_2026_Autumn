"""Contrast a model review boundary with the actual approach after the last turn."""
from core.evo_recovery import simple
from endpoint_exp import approach

def begin(actions,start,end):
    # Look back over executed actions only. Ignore a final turn without an advance.
    for t in range(end-1,0,-1):
        if actions[t]==1 and actions[t-1] in (2,3):
            while t>0 and actions[t-1] in (2,3):t-=1
            return t
    return start

def last_leg(m,actions,start,end):
    return approach(actions,begin(actions,start,end),end)
